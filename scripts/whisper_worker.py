#!/usr/bin/env python3
"""Optional worker, executed only with .venv-stt/bin/python."""

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tube_extract.media import tidy_cues
from tube_extract.whisper_models import MODEL_ORDER, SPECS, cached_snapshot, size_label


def emit(**data):
    print("__STT__" + json.dumps(data), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--model", choices=MODEL_ORDER, required=True)
    parser.add_argument("--language", choices=["auto", "ko", "en"], default="auto")
    parser.add_argument("--backend", choices=["mlx", "faster"], required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    args = parser.parse_args()
    from huggingface_hub import snapshot_download
    # Complete download first so progress/ETA only measure actual inference.
    spec = SPECS[args.backend][args.model]
    cached = cached_snapshot(args.backend, args.model, Path(os.environ["HF_HUB_CACHE"]) if os.environ.get("HF_HUB_CACHE") else None)
    print(f"Whisper {args.model}: 모델 {size_label(spec.download_bytes)} · " + ("다운로드된 모델 재사용" if cached else "최초 또는 미완료 모델 다운로드"), flush=True)
    model_path = str(cached) if cached else snapshot_download(spec.repo)
    if args.backend == "mlx":
        import mlx_whisper
    else:
        from faster_whisper import WhisperModel
        model = WhisperModel(model_path, device="cpu", compute_type="int8")
    duration = float(subprocess.check_output([args.ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", args.audio], text=True).strip())
    chunk_seconds = 120
    total = max(1, math.ceil(duration / chunk_seconds))
    work = Path(args.work)
    language = None if args.language == "auto" else args.language
    cues = []
    emit(phase="ready", total=total)
    for index in range(total):
        offset = index * chunk_seconds
        chunk = work / "chunk.wav"
        subprocess.run([args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", str(offset), "-i", args.audio,
                        "-t", str(min(chunk_seconds, duration - offset)), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(chunk)], check=True)
        if args.backend == "mlx":
            result = mlx_whisper.transcribe(str(chunk), path_or_hf_repo=model_path, language=language, task="transcribe",
                                           verbose=None, condition_on_previous_text=False, hallucination_silence_threshold=2.0,
                                           word_timestamps=True)
            segments = result.get("segments", [])
        else:
            stream, _ = model.transcribe(str(chunk), language=language, task="transcribe", vad_filter=True,
                                         condition_on_previous_text=False)
            segments = [{"start": s.start, "end": s.end, "text": s.text} for s in stream]
        for segment in segments:
            cues.append({"start": offset + segment["start"], "end": min(duration, offset + segment["end"]), "text": segment["text"]})
        emit(phase="chunk", done=index + 1, total=total)
    (work / "transcript.json").write_text(json.dumps(tidy_cues(cues), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
