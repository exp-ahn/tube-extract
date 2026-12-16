#!/usr/bin/env python3
"""Install optional STT packages inside this project only."""

import fcntl
import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tube_extract import environment
from tube_extract.private_files import open_private, private_directory
from tube_extract.whisper_models import PACKAGE_NOTICE


def whisper_ready():
    """Check CPU, Python and engine presence without initializing the GPU."""
    return not (ROOT / ".venv-stt").is_symlink() and not environment.is_translated() and environment.stt_available()


def report_ready():
    print("Whisper가 이미 설치되어 있습니다. CPU·Python 호환성과 패키지를 확인해 설치 질문과 재설치를 건너뜁니다.", flush=True)


def main():
    if not (3, 10) <= sys.version_info[:2] <= (3, 13):
        print("Whisper는 Python 3.10~3.13 환경을 사용해 주세요. 권장: brew install python@3.12", flush=True)
        return 1
    if environment.is_translated():
        print("Rosetta Python에서는 설치하지 않습니다. Install-Whisper.command를 사용해 주세요.", flush=True)
        return 1
    private_directory(ROOT / ".runtime")
    with open_private(ROOT / ".runtime" / "whisper-install.lock") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Whisper 설치가 이미 진행 중입니다.", flush=True)
            return 1
        virtualenv = ROOT / ".venv-stt"
        if virtualenv.is_symlink():
            raise ValueError("Whisper 가상환경에는 심볼릭 링크를 사용할 수 없습니다.")
        if whisper_ready():
            report_ready()
            return 0
        print(PACKAGE_NOTICE, flush=True)
        if virtualenv.exists() and not environment.python_compatible(virtualenv / "bin" / "python"):
            backup = ROOT / f".venv-stt-backup-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
            virtualenv.rename(backup)
            print("기존 가상환경이 다른 CPU/Python 환경이거나 실행할 수 없습니다. 백업 후 새로 만듭니다.", flush=True)
        print("프로젝트 안에 Whisper 가상환경을 준비합니다.", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(virtualenv)], check=True)
        python = virtualenv / "bin" / "python"
        package_file = "requirements-whisper-mlx.txt" if platform.system() == "Darwin" and platform.machine() == "arm64" else "requirements-whisper-cpu.txt"
        subprocess.run([str(python), "-m", "pip", "install", "--disable-pip-version-check", "--cache-dir", str(ROOT / ".cache" / "pip"),
                        "--only-binary=:all:", "--retries", "1", "--timeout", "30", "-r", str(ROOT / package_file)], check=True)
        package = "mlx_whisper" if environment.backend() == "mlx" else "faster_whisper"
        subprocess.run([str(python), "-c", f"import {package}"], check=True, timeout=90)
        (virtualenv / ".tube-environment.json").write_text(json.dumps({"machine": platform.machine(), "python": sys.version.split()[0]}), encoding="utf-8")
        print("Whisper 패키지 준비 완료. 선택한 모델은 첫 받아쓰기 때 내려받습니다.", flush=True)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Whisper 실행 패키지 선택 설치")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--info", action="store_true", help="용량과 추후 설치 권장 안내만 출력")
    options.add_argument("--check", action="store_true", help="설치 없이 Whisper 호환성과 패키지 존재 확인")
    args = parser.parse_args()
    if args.info:
        print(PACKAGE_NOTICE)
        raise SystemExit(0)
    if args.check:
        if whisper_ready():
            report_ready()
            raise SystemExit(0)
        print("Whisper 실행 환경이 없거나 CPU·Python·패키지가 맞지 않아 선택 설치가 필요합니다.")
        raise SystemExit(1)
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        print(f"설치하지 못했습니다: {type(error).__name__}. 인터넷·Python 3.12·CPU/OS용 wheel 제공 여부를 확인해 주세요. 호환 wheel이 없으면 소스 빌드하지 않습니다. 기본 추출은 계속 사용할 수 있습니다.", flush=True)
        raise SystemExit(1)
