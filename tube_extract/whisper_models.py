"""Shared download sizes, repositories and offline model cache inspection."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
import struct
import zipfile

MODEL_ORDER = ("small", "turbo", "medium")
CACHE_ROOT = Path(__file__).resolve().parent.parent / ".cache" / "models"
PACKAGE_NOTICE = (
    "Whisper는 모델을 받기 전에도 실행 패키지와 설치 캐시로 약 1.7GB를 사용할 수 있습니다. "
    "Apple Silicon 실측 참고: 실행 환경 약 1.4GB + 설치 캐시 약 0.3GB이며 환경에 따라 달라집니다. "
    "모델 용량은 별도입니다. 당장 받아쓰기를 사용할 계획이 없다면 나중에 설치하는 것을 권장합니다. "
    "YouTube 자막 추출과 MP3 저장은 Whisper 없이 사용할 수 있습니다."
)


@dataclass(frozen=True)
class ModelSpec:
    repo: str
    download_bytes: int
    weight_file: str
    required_files: tuple[str, ...] = ("config.json",)


SPECS = {
    "mlx": {
        "small": ModelSpec("mlx-community/whisper-small-mlx", 481_307_592, "weights.npz"),
        "medium": ModelSpec("mlx-community/whisper-medium-mlx", 1_520_000_000, "weights.npz"),
        "turbo": ModelSpec("mlx-community/whisper-large-v3-turbo", 1_610_000_000, "weights.safetensors"),
    },
    "faster": {
        "small": ModelSpec("Systran/faster-whisper-small", 486_000_000, "model.bin", ("config.json", "tokenizer.json", "vocabulary.txt")),
        "medium": ModelSpec("Systran/faster-whisper-medium", 1_530_000_000, "model.bin", ("config.json", "tokenizer.json", "vocabulary.txt")),
        "turbo": ModelSpec("dropbox-dash/faster-whisper-large-v3-turbo", 1_620_000_000, "model.bin", ("config.json", "tokenizer.json", "vocabulary.json")),
    },
}
MEMORY_LABELS = {"small": "약 2GB 이상", "medium": "약 5GB 이상", "turbo": "약 6GB 이상"}
TIME_FACTORS = {"small": 1, "medium": 2, "turbo": 1.4}


def size_label(value: int) -> str:
    return f"약 {value / 1_000_000_000:.2f}GB" if value >= 1_000_000_000 else f"약 {round(value / 1_000_000)}MB"


def weight_ready(path: Path) -> bool:
    """Lightweight structural check; no ML imports, full-file hash or inference."""
    try:
        if not path.is_file() or path.stat().st_size == 0 or path.resolve().name.endswith(".incomplete"):
            return False
        if path.suffix == ".npz":
            with zipfile.ZipFile(path) as archive:
                members = archive.infolist()
                return bool(members) and all(item.filename.endswith(".npy") and item.file_size > 0 for item in members)
        if path.suffix == ".safetensors":
            with path.open("rb") as handle:
                header_size = struct.unpack("<Q", handle.read(8))[0]
                if not 2 <= header_size <= 16 * 1024 * 1024:
                    return False
                header = json.loads(handle.read(header_size))
            tensors = [value for key, value in header.items() if key != "__metadata__"]
            end = max(value["data_offsets"][1] for value in tensors)
            return end > 0 and path.stat().st_size == 8 + header_size + end
        # CTranslate2 installs model.bin via HF's atomic blob downloads.
        return path.stat().st_size >= 1_000_000
    except (OSError, ValueError, KeyError, TypeError, AttributeError, struct.error, zipfile.BadZipFile):
        return False


def snapshot_ready(snapshot: Path, spec: ModelSpec) -> bool:
    try:
        for name in spec.required_files:
            if not (snapshot / name).is_file() or (snapshot / name).stat().st_size == 0:
                return False
        config = json.loads((snapshot / "config.json").read_text(encoding="utf-8"))
        return isinstance(config, dict) and bool(config) and weight_ready(snapshot / spec.weight_file)
    except (OSError, ValueError):
        return False


def cached_snapshot(backend: str, model: str, cache_root: Path | None = None) -> Path | None:
    spec = SPECS[backend][model]
    directory = (cache_root or CACHE_ROOT) / ("models--" + spec.repo.replace("/", "--"))
    snapshots = directory / "snapshots"
    try:
        preferred = (directory / "refs" / "main").read_text().strip()
    except OSError:
        preferred = ""
    candidates = [snapshots / preferred] if re.fullmatch(r"[0-9a-f]{7,64}", preferred) else []
    try:
        candidates.extend(sorted(path for path in snapshots.iterdir() if path.is_dir()))
    except OSError:
        pass
    return next((path for path in candidates if snapshot_ready(path, spec)), None)


def model_info(backend: str, model: str, cache_root: Path | None = None) -> dict:
    spec = SPECS[backend][model]
    directory = (cache_root or CACHE_ROOT) / ("models--" + spec.repo.replace("/", "--"))
    downloaded = cached_snapshot(backend, model, cache_root) is not None
    state = "downloaded" if downloaded else "partial" if directory.exists() else "missing"
    return {"id": model, "repo": spec.repo, "download_bytes": spec.download_bytes,
            "size_label": size_label(spec.download_bytes), "state": state, "downloaded": downloaded,
            "status_label": {"downloaded": "다운로드 완료", "partial": "다운로드 미완료", "missing": "미다운로드"}[state],
            "memory_label": MEMORY_LABELS[model], "time_factor": TIME_FACTORS[model]}


def model_catalog(backend: str) -> dict:
    return {model: model_info(backend, model) for model in MODEL_ORDER}
