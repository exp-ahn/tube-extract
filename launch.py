#!/usr/bin/env python3
"""Double-click launcher with project lock, dynamic port and browser reuse."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import time
import urllib.request
import webbrowser

from tube_extract.server import App, Server
from tube_extract import environment
from tube_extract.private_files import open_private, private_directory, write_private_json

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true", help="검증용: 브라우저 자동 열기 생략")
    args = parser.parse_args()
    if environment.is_translated():
        print("Rosetta Python을 감지했습니다. 기본 아키텍처로 실행하는 Start.command를 사용해 주세요.")
        return 1
    runtime = ROOT / ".runtime"
    private_directory(runtime)
    state_file = runtime / "server.json"
    with open_private(runtime / "server.lock") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            try:
                with open_private(state_file) as handle:
                    state = json.load(handle)
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                response = opener.open(f"http://127.0.0.1:{int(state['port'])}/health", timeout=3)
                if json.load(response).get("app") != "tube-extract":
                    raise ValueError("다른 서비스")
                if not args.no_browser:
                    webbrowser.open(f"http://127.0.0.1:{state['port']}/#token={state['token']}")
                print("이미 실행 중인 Tube Extract를 열었습니다.")
                return 0
            except Exception:
                print("앱이 시작 중입니다. 잠시 후 런처를 다시 열어 주세요.")
                return 1
        app = App()
        try:
            server = Server(("127.0.0.1", 0), app)
        except OSError as error:
            print(f"로컬 서버를 열 수 없습니다: {error}")
            print("이 실행 환경이 로컬 포트 사용을 제한할 수 있습니다. Finder에서 Start.command를 직접 열어 주세요.")
            return 1
        port = server.server_port
        write_private_json(state_file, {"port": port, "token": app.token, "pid": os.getpid()})
        print(f"Tube Extract가 Mac 안에서 실행 중입니다: http://127.0.0.1:{port}", flush=True)
        print("종료하려면 앱 상단의 ‘앱 종료’ 또는 이 창에서 Ctrl+C를 누르세요.", flush=True)
        if not args.no_browser:
            webbrowser.open(f"http://127.0.0.1:{port}/#token={app.token}")
        try:
            server.serve_forever(poll_interval=0.2)
        except KeyboardInterrupt:
            print("\nTube Extract를 종료합니다.")
        finally:
            app.stop()
            for _ in range(30):
                if not any(job.state == "running" for job in app.jobs.jobs.values()):
                    break
                time.sleep(0.2)
            server.server_close()
            state_file.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
