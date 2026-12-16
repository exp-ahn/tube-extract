#!/usr/bin/env python3
"""Optional worker, executed only with .venv-stt/bin/python."""

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tube_extract.media import tidy_cues

MLX_MODELS = {"small": "mlx-community/whisper-small-mlx", "medium": "mlx-community/whisper-medium-mlx",
              "turbo": "mlx-community/whisper-large-v3-turbo"}
CPU_MODELS = {"small": "Systran/faster-whisper-small", "medium": "Systran/faster-whisper-medium",
              "turbo": "dropbox-dash/faster-whisper-large-v3-turbo"}


def emit(**data):
    print("__STT__" + json.dumps(data), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--model", choices=MLX_MODELS, required=True)
    parser.add_argument("--language", choices=["auto", "ko", "en"], default="auto")
    parser.add_argument("--backend", choices=["mlx", "faster"], required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    args = parser.parse_args()
    from huggingface_hub import snapshot_download
    # Complete download first so progress/ETA only measure actual inference.
    model_path = snapshot_download((MLX_MODELS if args.backend == "mlx" else CPU_MODELS)[args.model])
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
