"""Inspect tools without importing large optional STT packages."""

from pathlib import Path
import json
import os
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
STT_PYTHON = ROOT / ".venv-stt" / "bin" / "python"


def executable(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    # Finder and direct Python execution can start with a minimal PATH.
    prefix = Path("/opt/homebrew" if platform.machine() == "arm64" else "/usr/local")
    prefixes = [prefix]
    custom = os.environ.get("HOMEBREW_PREFIX")
    if custom and Path(custom).is_absolute():
        prefixes.append(Path(custom))
    for directory in [*(item / "bin" for item in prefixes), Path.home() / ".local" / "bin"]:
        candidate = directory / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def is_translated() -> bool:
    if platform.system() != "Darwin":
        return False
    try:
        result = subprocess.run(["/usr/sbin/sysctl", "-in", "sysctl.proc_translated"], capture_output=True, text=True, timeout=3)
        return result.returncode == 0 and result.stdout.strip() == "1"
    except (OSError, subprocess.TimeoutExpired):
        return False


def version(name: str, flag: str = "--version") -> str | None:
    path = executable(name)
    if not path:
        return None
    try:
        result = subprocess.run([path, flag], capture_output=True, text=True, timeout=8)
        return result.stdout.splitlines()[0][:180] if result.returncode == 0 and result.stdout else "설치됨 (버전 확인 불가)"
    except (OSError, subprocess.TimeoutExpired):
        return "설치됨 (버전 확인 시간 초과)"


def backend() -> str:
    return "mlx" if platform.system() == "Darwin" and platform.machine() == "arm64" else "faster"


def python_compatible(path: Path, package: str | None = None) -> bool:
    if not path.is_file():
        return False
    try:
        code = "import platform,sys,json,importlib.util; print(json.dumps({'machine':platform.machine(),'version':list(sys.version_info[:2]),'package':not sys.argv[1] or importlib.util.find_spec(sys.argv[1]) is not None}))"
        result = subprocess.run([str(path), "-c", code, package or ""], capture_output=True, text=True, timeout=8)
        info = json.loads(result.stdout) if result.returncode == 0 else {}
        return info.get("machine") == platform.machine() and (3, 10) <= tuple(info.get("version", (0, 0))) <= (3, 13) and bool(info.get("package"))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False


def stt_available() -> bool:
    package = "mlx_whisper" if backend() == "mlx" else "faster_whisper"
    return python_compatible(STT_PYTHON, package)


def model_cache(model: str) -> bool:
    if backend() == "mlx":
        repo = {"small": "mlx-community/whisper-small-mlx", "medium": "mlx-community/whisper-medium-mlx", "turbo": "mlx-community/whisper-large-v3-turbo"}[model]
    else:
        repo = f"Systran/faster-whisper-{model}" if model != "turbo" else "dropbox-dash/faster-whisper-large-v3-turbo"
    directory = ROOT / ".cache" / "models" / ("models--" + repo.replace("/", "--")) / "snapshots"
    return directory.exists() and any(directory.glob("*/*"))


def inspect() -> dict:
    tools = {name: {"path": executable(name), "version": version(name, "-version" if name in {"ffmpeg", "ffprobe"} else "--version")} for name in ("yt-dlp", "ffmpeg", "ffprobe", "deno")}
    missing = [name for name in ("yt-dlp", "ffmpeg", "ffprobe") if not tools[name]["path"]]
    return {"python": platform.python_version(), "python_path": sys.executable,
            "machine": platform.machine(), "system": platform.system(), "macos": platform.mac_ver()[0], "translated": is_translated(), "tools": tools,
            "missing": missing, "brew": executable("brew"), "stt_backend": backend(),
            "stt_ready": stt_available(), "models": {name: model_cache(name) for name in ("small", "medium", "turbo")},
            "default_output": str(ROOT / "exports"),
            "install_command": "./Setup.command",
            "stt_install_command": "./Setup.command --with-whisper"}
