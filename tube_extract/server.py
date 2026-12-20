"""Loopback-only standard library HTTP API; no third-party server dependency."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import hashlib
import hmac
import mimetypes
from pathlib import Path
import platform
import re
import secrets
import shutil
import subprocess
import threading
import time
from urllib.parse import parse_qs, quote, urlsplit

from . import environment
from .extractor import Extractor, install_whisper
from .jobs import JobManager
from .media import normalize_url


class App:
    def __init__(self, token=None):
        self.token = token or secrets.token_urlsafe(32)
        self.jobs = JobManager()
        self.extractor = Extractor()

    def download_url(self, job_id, index):
        expires = int(time.time()) + 900
        value = f"{job_id}:{index}:{expires}".encode()
        signature = hmac.new(self.token.encode(), value, hashlib.sha256).hexdigest()
        return f"/api/jobs/{job_id}/files/{index}?expires={expires}&signature={signature}"

    def valid_download(self, job_id, index, query):
        try:
            expires = int(query.get("expires", [""])[0])
            signature = query.get("signature", [""])[0]
            if not int(time.time()) <= expires <= int(time.time()) + 900:
                return False
            expected = hmac.new(self.token.encode(), f"{job_id}:{int(index)}:{expires}".encode(), hashlib.sha256).hexdigest()
            return hmac.compare_digest(signature, expected)
        except (ValueError, TypeError):
            return False

    def stop(self):
        with self.jobs.lock:
            for job in self.jobs.jobs.values():
                if job.state == "running":
                    job.cancelled.set()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    server_version = "TubeExtract/1"

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, *args):
        pass  # Tokens, signed URLs and video titles must not enter access logs.

    def headers_common(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' https://i.ytimg.com; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.headers_common()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def check_access(self, path):
        port = self.server.server_port
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.headers.get("Host") not in allowed:
            self.send_json({"error": "로컬 주소로 접속해 주세요."}, 403)
            return False
        origin = self.headers.get("Origin")
        if origin and origin not in {f"http://{host}" for host in allowed}:
            self.send_json({"error": "외부 페이지에서는 요청할 수 없습니다."}, 403)
            return False
        if path.startswith("/api/"):
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            download = re.fullmatch(r"/api/jobs/([a-f0-9]{32})/files/(\d+)", path)
            ticket = download and self.server.app.valid_download(download[1], download[2], parse_qs(urlsplit(self.path).query))
            if not ticket and not secrets.compare_digest(token.encode(), self.server.app.token.encode()):
                self.send_json({"error": "실행 런처로 앱을 다시 열어 주세요. 연결 키가 없거나 만료되었습니다."}, 401)
                return False
        return True

    def do_GET(self):
        self.dispatch("GET")

    def do_POST(self):
        self.dispatch("POST")

    def dispatch(self, method):
        try:
            path = urlsplit(self.path).path
            if not self.check_access(path):
                return
            if method == "GET":
                return self.get(path)
            size = int(self.headers.get("Content-Length", "0"))
            if size < 0 or size > 16384:
                return self.send_json({"error": "요청이 너무 큽니다."}, 413)
            if self.headers.get_content_type() != "application/json":
                return self.send_json({"error": "JSON 요청만 지원합니다."}, 415)
            request = json.loads(self.rfile.read(size) or b"{}")
            if not isinstance(request, dict):
                raise ValueError("올바른 요청을 보내 주세요.")
            self.post(path, request)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
        except (ValueError, TypeError, KeyError) as error:
            self.send_json({"error": str(error)}, 400)
        except OSError as error:
            self.send_json({"error": f"파일 또는 도구 접근에 실패했습니다: {error}"}, 400)
        except Exception:
            self.send_json({"error": "요청을 처리하지 못했습니다. 앱을 다시 실행해 주세요."}, 500)

    def get(self, path):
        app = self.server.app
        if path == "/health":
            return self.send_json({"app": "tube-extract", "version": 1})
        if path == "/api/environment":
            return self.send_json(environment.inspect())
        if path == "/api/jobs":
            with app.jobs.lock:
                active = next((j.id for j in app.jobs.jobs.values() if j.state == "running"), None)
            return self.send_json({"active": active})
        match = re.fullmatch(r"/api/jobs/([a-f0-9]{32})(?:/files/(\d+))?", path)
        if match:
            job = app.jobs.jobs.get(match[1])
            if not job:
                return self.send_json({"error": "작업 기록이 만료되었습니다. 저장 폴더에서 파일을 확인해 주세요."}, 404)
            if match[2] is None:
                snapshot = job.snapshot()
                for file in snapshot["files"]:
                    file["download_url"] = app.download_url(job.id, file["index"])
                return self.send_json(snapshot)
            index = int(match[2])
            if index >= len(job.files) or job.files[index].is_symlink() or not job.files[index].is_file():
                return self.send_json({"error": "파일을 찾을 수 없습니다."}, 404)
            return self.send_file(job.files[index], attachment=True)
        static = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css", "/icon.svg": "icon.svg"}
        if path in static:
            return self.send_file(environment.ROOT / "static" / static[path])
        return self.send_json({"error": "페이지를 찾을 수 없습니다."}, 404)

    def send_file(self, path: Path, attachment=False):
        with path.open("rb") as handle:
            self.send_response(200)
            self.headers_common()
            content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            if path.suffix in {".html", ".css", ".js", ".txt", ".srt"}:
                content_type += "; charset=utf-8"
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(path.stat().st_size))
            if attachment:
                self.send_header("Content-Disposition", f"attachment; filename=download{path.suffix}; filename*=UTF-8''{quote(path.name)}")
            self.end_headers()
            shutil.copyfileobj(handle, self.wfile, length=262144)

    def post(self, path, request):
        app = self.server.app
        if path == "/api/preview":
            url = normalize_url(request.get("url", ""))
            job = app.jobs.start("preview", lambda job: app.extractor.preview(job, url))
            return self.send_json({"id": job.id}, 202)
        if path == "/api/extract":
            app.extractor.validate(request)
            job = app.jobs.start("extract", lambda job: app.extractor.extract(job, request))
            return self.send_json({"id": job.id}, 202)
        if path == "/api/whisper/install":
            job = app.jobs.start("install", install_whisper)
            return self.send_json({"id": job.id}, 202)
        match = re.fullmatch(r"/api/jobs/([a-f0-9]{32})/(cancel|open)", path)
        if match:
            job = app.jobs.jobs.get(match[1])
            if not job:
                return self.send_json({"error": "작업을 찾을 수 없습니다."}, 404)
            if match[2] == "cancel":
                job.cancelled.set()
            elif job.output_dir and job.output_dir.is_dir():
                subprocess.Popen(["/usr/bin/open", str(job.output_dir)])
            else:
                raise ValueError("아직 저장된 폴더가 없습니다.")
            return self.send_json({"ok": True})
        if path == "/api/folder":
            if platform.system() != "Darwin":
                raise ValueError("폴더 경로를 직접 입력해 주세요.")
            result = subprocess.run(["/usr/bin/osascript", "-e", 'POSIX path of (choose folder with prompt "추출한 파일을 저장할 폴더를 선택하세요")'], capture_output=True, text=True, timeout=120)
            if result.returncode:
                return self.send_json({"cancelled": True})
            return self.send_json({"path": result.stdout.strip()})
        if path == "/api/shutdown":
            app.stop()
            self.send_json({"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        self.send_json({"error": "요청 경로를 찾을 수 없습니다."}, 404)
