"""One local background job with cancellable subprocesses and bounded history."""

from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
import queue
import signal
import subprocess
import threading
import time
import uuid


class Cancelled(Exception):
    pass


@dataclass
class Job:
    kind: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    state: str = "running"
    stage: str = "queued"
    message: str = "작업을 준비하고 있습니다."
    progress: float | None = None
    eta: str | None = None
    error: str | None = None
    result: dict | None = None
    files: list = field(default_factory=list)
    output_dir: Path | None = None
    created: float = field(default_factory=time.time)
    logs: deque = field(default_factory=lambda: deque(maxlen=100))
    cancelled: threading.Event = field(default_factory=threading.Event)
    lock: threading.RLock = field(default_factory=threading.RLock)

    def update(self, stage=None, message=None, progress=None, eta=None):
        self.check()
        with self.lock:
            if stage:
                self.stage = stage
            if message:
                self.message = message
            self.progress, self.eta = progress, eta

    def log(self, text):
        with self.lock:
            self.logs.append(str(text)[-1200:])

    def check(self):
        if self.cancelled.is_set():
            raise Cancelled()

    def add_file(self, path: Path):
        with self.lock:
            self.files.append(path)

    def snapshot(self):
        with self.lock:
            return {"id": self.id, "kind": self.kind, "state": self.state, "stage": self.stage,
                    "message": self.message, "progress": self.progress, "eta": self.eta,
                    "error": self.error, "result": self.result,
                    "files": [{"name": path.name, "size": path.stat().st_size, "index": index} for index, path in enumerate(self.files) if path.exists()],
                    "output_dir": str(self.output_dir) if self.output_dir else None,
                    "elapsed": round(time.time() - self.created), "logs": list(self.logs)}


def friendly_error(error: str) -> str:
    lower = error.lower()
    if any(value in lower for value in ("sign in", "bot", "cookies", "confirm your age", "private video", "members-only")):
        return "YouTube에서 로그인·연령 확인 또는 봇 확인을 요구했습니다. 브라우저에서 공개 영상을 확인하고 yt-dlp를 업데이트해 주세요. 이 앱은 브라우저 쿠키를 자동으로 읽지 않습니다."
    if any(value in lower for value in ("429", "too many requests")):
        return "YouTube가 요청을 일시 제한했습니다. 잠시 기다린 뒤 다시 시도해 주세요."
    if any(value in lower for value in ("403", "forbidden", "javascript", "challenge")):
        return "YouTube 접근 또는 서명 처리에 실패했습니다. brew upgrade yt-dlp deno 를 실행한 뒤 다시 시도해 주세요."
    if any(value in lower for value in ("nodename", "name resolution", "network is unreachable", "connection", "timed out", "urlopen")):
        return "인터넷 연결 또는 외부 서버 연결에 실패했습니다. 연결 상태를 확인한 뒤 다시 시도해 주세요."
    if any(value in lower for value in ("no space left", "disk full")):
        return "저장 공간이 부족합니다. Mac의 여유 공간을 확보하거나 저장 폴더를 바꿔 주세요."
    if "permission denied" in lower or "operation not permitted" in lower:
        return "폴더 접근 권한이 없습니다. 쓰기 가능한 폴더를 선택하고 macOS 파일 접근 권한을 확인해 주세요."
    return error[-1500:] or "작업에 실패했습니다. 상세 기록을 확인해 주세요."


def run_process(job: Job, command: list[str], timeout: int = 300, on_line=None, env=None) -> str:
    """Read output on a daemon reader so cancellation/timeouts work during silence."""
    job.check()
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding="utf-8", errors="replace", bufsize=1,
                               start_new_session=True, env=env)
    lines = queue.Queue()
    output = deque(maxlen=10000)
    def reader():
        try:
            for line in process.stdout:
                lines.put(line.rstrip())
        finally:
            lines.put(None)
    threading.Thread(target=reader, daemon=True).start()
    started = time.monotonic()
    try:
        while True:
            job.check()
            if time.monotonic() - started > timeout:
                raise RuntimeError("처리 시간이 제한을 초과했습니다. 네트워크 상태를 확인하거나 더 짧은 영상으로 시도해 주세요.")
            try:
                line = lines.get(timeout=0.2)
            except queue.Empty:
                continue
            if line is None:
                break
            output.append(line)
            if on_line:
                on_line(line)
            if not line.startswith(("{", "__PROGRESS__", "__STT__")) and line:
                job.log(line)
        code = process.wait(timeout=5)
        if code:
            raise RuntimeError(friendly_error("\n".join(output)[-5000:]))
        return "\n".join(output)
    finally:
        if process.poll() is None:
            try:
                import os
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=3)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
        process.stdout.close()


class JobManager:
    def __init__(self):
        self.lock = threading.Lock()
        self.jobs = {}

    def start(self, kind, action):
        with self.lock:
            if any(job.state == "running" for job in self.jobs.values()):
                raise ValueError("진행 중인 작업을 완료하거나 취소한 뒤 다시 시도해 주세요.")
            while len(self.jobs) >= 40:
                del self.jobs[next(iter(self.jobs))]
            job = Job(kind=kind)
            self.jobs[job.id] = job
        def work():
            try:
                result = action(job)
                job.check()
                with job.lock:
                    job.result, job.state = result, "done"
                    job.stage, job.message, job.progress = "done", "완료되었습니다.", 100
                    job.eta = None
            except Cancelled:
                with job.lock:
                    job.state, job.stage, job.message = "cancelled", "cancelled", "작업을 취소했습니다. 이미 저장된 파일은 유지됩니다."
            except Exception as error:
                with job.lock:
                    job.state, job.stage = "error", "error"
                    job.error = friendly_error(str(error))
                    job.message = "작업을 완료하지 못했습니다. 아래 안내를 확인해 주세요."
                    job.log(str(error))
        threading.Thread(target=work, daemon=True).start()
        return job
