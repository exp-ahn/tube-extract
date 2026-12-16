"""Owner-only runtime files, with symlink and unsafe file type rejection."""

import json
import os
from pathlib import Path
import stat
import tempfile


def private_directory(path: Path):
    if path.is_symlink():
        raise ValueError("런타임 폴더에는 심볼릭 링크를 사용할 수 없습니다.")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise ValueError("런타임 폴더의 소유자와 종류를 확인해 주세요.")
    path.chmod(0o700)


def open_private(path: Path):
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NONBLOCK", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise ValueError("런타임 파일의 소유자와 종류를 확인해 주세요.")
        os.fchmod(descriptor, 0o600)
        return os.fdopen(descriptor, "r+")
    except BaseException:
        os.close(descriptor)
        raise


def write_private_json(path: Path, value):
    # Replace rather than truncate an existing destination (including a symlink).
    descriptor, name = tempfile.mkstemp(prefix=".state-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w") as handle:
            json.dump(value, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
