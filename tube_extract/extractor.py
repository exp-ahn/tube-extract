"""Orchestrate installed yt-dlp, ffmpeg and the optional Whisper worker."""

import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import threading
import time
import uuid
import zipfile

from . import environment
from .jobs import Job, run_process
from .media import normalize_url, parse_json3, parse_srt, render_srt, render_txt, safe_filename, select_track, subtitle_tracks
from .whisper_models import PACKAGE_NOTICE, model_info

ROOT = environment.ROOT


class Extractor:
    def __init__(self):
        self.metadata = {}
        self.lock = threading.Lock()
        (ROOT / ".cache" / "work").mkdir(parents=True, exist_ok=True)

    def command(self):
        tool = environment.executable("yt-dlp")
        if not tool:
            raise RuntimeError("yt-dlp가 없습니다. brew install yt-dlp ffmpeg deno 로 설치해 주세요.")
        return [tool, "--ignore-config", "--no-playlist", "--no-colors", "--no-cache-dir",
                "--socket-timeout", "25", "--retries", "2", "--extractor-retries", "2"]

    def preview(self, job: Job, url: str):
        url = normalize_url(url)
        job.update("metadata", "영상 제목과 사용 가능한 자막을 확인하고 있습니다.")
        output = run_process(job, self.command() + ["--skip-download", "--dump-single-json", "--", url], timeout=180)
        try:
            info = next(json.loads(line) for line in reversed(output.splitlines()) if line.startswith("{"))
        except (StopIteration, json.JSONDecodeError) as error:
            raise RuntimeError("영상 정보를 읽지 못했습니다. yt-dlp 업데이트 후 다시 시도해 주세요.") from error
        if info.get("is_live") or info.get("live_status") in {"is_upcoming", "is_live"}:
            raise ValueError("진행 중이거나 예정된 라이브는 지원하지 않습니다. 종료 후 다시 시도해 주세요.")
        key = uuid.uuid4().hex
        metadata = {"id": key, "video_id": url.split("v=")[-1], "url": url,
                    "title": info.get("title") or "YouTube 영상", "channel": info.get("channel") or info.get("uploader") or "YouTube",
                    "duration": info.get("duration") or 0,
                    "thumbnail": f"https://i.ytimg.com/vi/{url.split('v=')[-1]}/hqdefault.jpg",
                    "tracks": subtitle_tracks(info), "created": time.time()}
        with self.lock:
            self.metadata[key] = metadata
            while len(self.metadata) > 24:
                del self.metadata[next(iter(self.metadata))]
        return metadata

    def get_metadata(self, key):
        with self.lock:
            metadata = self.metadata.get(key)
        if not metadata or time.time() - metadata["created"] > 7200:
            raise ValueError("영상 정보가 만료되었습니다. 링크의 ‘영상 확인’을 다시 눌러 주세요.")
        return metadata

    def validate(self, request):
        meta = self.get_metadata(request.get("metadata_id"))
        formats = request.get("formats")
        if not isinstance(formats, list) or not formats or not all(item in {"txt", "srt", "mp3"} for item in formats):
            raise ValueError("TXT, SRT, MP3 중 하나 이상을 선택해 주세요.")
        mode = request.get("stt", "off")
        if mode not in {"off", "always", "fallback"}:
            raise ValueError("올바른 Whisper 옵션을 선택해 주세요.")
        model = request.get("model", "small")
        language = request.get("speech_language", "auto")
        if model not in {"small", "medium", "turbo"} or language not in {"auto", "ko", "en"}:
            raise ValueError("지원하는 모델과 음성 언어를 선택해 주세요.")
        text_needed = bool(set(formats) & {"txt", "srt"})
        preference = request.get("language", "preferred")
        track = select_track(meta["tracks"], preference)
        if preference != "preferred" and not track:
            raise ValueError("사용할 자막 언어를 다시 선택해 주세요.")
        needs_stt = text_needed and (mode == "always" or (mode == "fallback" and not track))
        if text_needed and not track and mode == "off":
            raise ValueError("유튜브 자막이 없는 영상입니다. MP3 추출 또는 로컬 Whisper 받아쓰기를 선택해 보세요.")
        if needs_stt and not environment.stt_available():
            raise ValueError("Whisper가 아직 설치되지 않았습니다. 아래 ‘Whisper 준비’ 버튼 또는 Install-Whisper.command로 설치해 주세요.")
        if ("mp3" in formats or needs_stt) and not environment.executable("ffmpeg"):
            raise ValueError("ffmpeg가 없습니다. brew install ffmpeg 로 설치해 주세요.")
        if needs_stt and not environment.executable("ffprobe"):
            raise ValueError("Whisper에는 ffprobe도 필요합니다. brew reinstall ffmpeg 로 복구해 주세요.")
        output = request.get("output_dir") or str(ROOT / "exports")
        if not isinstance(output, str) or len(output) > 4096:
            raise ValueError("올바른 저장 폴더를 선택해 주세요.")
        folder = Path(output).expanduser()
        if not folder.is_absolute():
            raise ValueError("저장 폴더는 / 로 시작하는 전체 경로를 입력해 주세요.")
        return meta, set(formats), track, mode, needs_stt, model, language, folder

    def extract(self, job: Job, request: dict):
        meta, formats, track, mode, needs_stt, model, language, output = self.validate(request)
        output.mkdir(parents=True, exist_ok=True)
        base = f"{safe_filename(meta['title'])} [{meta['video_id']}]"
        destination = output / f"{base} - {time.strftime('%Y%m%d-%H%M%S')}-{job.id[:6]}"
        destination.mkdir(mode=0o700)
        job.output_dir = destination
        source_description = "음성만 추출"
        with tempfile.TemporaryDirectory(dir=ROOT / ".cache" / "work") as temp:
            work = Path(temp)
            cues = None
            if formats & {"txt", "srt"} and not needs_stt:
                source_description = f"YouTube {'자동' if track['source'] == 'auto' else '수동'} 자막 · {track['code']}"
                job.update("subtitles", f"{source_description}을 내려받고 있습니다.")
                try:
                    cues = self.download_subtitles(job, meta, track, work)
                except Exception:
                    job.check()
                    if mode != "fallback":
                        raise
                    if not environment.stt_available():
                        raise RuntimeError("자막 다운로드에 실패했습니다. Whisper를 먼저 준비한 뒤 다시 시도하거나, MP3로 추출해 주세요.")
                    if not environment.executable("ffmpeg") or not environment.executable("ffprobe"):
                        raise RuntimeError("Whisper fallback에 ffmpeg와 ffprobe가 필요합니다. brew install ffmpeg 로 설치해 주세요.")
                    needs_stt = True
                    job.log("자막 다운로드 실패 → 로컬 Whisper로 전환합니다.")
            if "mp3" in formats or needs_stt:
                audio = self.download_audio(job, meta["url"], work)
                if "mp3" in formats:
                    job.update("audio", "MP3로 변환하고 있습니다.")
                    target = destination / f"{base}.mp3"
                    partial = work / "output.mp3"
                    run_process(job, [environment.executable("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-i", str(audio), "-vn", "-codec:a", "libmp3lame", "-q:a", "2", str(partial)], timeout=7200)
                    shutil.copyfile(partial, target)
                    job.add_file(target)
                if needs_stt:
                    source_description = f"로컬 Whisper · {environment.backend()} · {model}"
                    cues = self.transcribe(job, audio, meta["duration"], model, language, work)
            if formats & {"txt", "srt"}:
                if not cues:
                    raise RuntimeError("읽을 수 있는 자막이나 음성을 찾지 못했습니다. 다른 언어·모델 또는 MP3 추출을 선택해 보세요.")
                job.update("saving", "자막의 중복을 정리하고 파일로 저장하고 있습니다.")
                suffix = "whisper" if needs_stt else safe_filename(track["code"], 32)
                for extension, renderer in (("srt", render_srt), ("txt", render_txt)):
                    if extension in formats:
                        target = destination / f"{base}.{suffix}.{extension}"
                        target.write_text(renderer(cues), encoding="utf-8")
                        job.add_file(target)
            job.check()
            if len(job.files) > 1:
                archive = destination / f"{base}.zip"
                with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
                    for path in job.files:
                        bundle.write(path, path.name)
                job.add_file(archive)
        return {"title": meta["title"], "source": source_description}

    def download_subtitles(self, job, meta, track, work):
        flag = "--write-auto-subs" if track["source"] == "auto" else "--write-subs"
        run_process(job, self.command() + ["--skip-download", flag, "--sub-langs", "^" + re.escape(track["code"]) + "$",
                    "--sub-format", "json3/srt/vtt/best", "-o", str(work / "captions.%(ext)s"), "--", meta["url"]], timeout=600)
        files = list(work.glob("captions.*"))
        if not files:
            raise RuntimeError("선택한 자막을 다운로드하지 못했습니다. 다른 언어나 Whisper 받아쓰기를 시도해 주세요.")
        subtitle = next((path for path in files if path.suffix == ".json3"), files[0])
        if subtitle.suffix == ".json3":
            cues = parse_json3(subtitle.read_text(encoding="utf-8"))
        else:
            if subtitle.suffix != ".srt":
                if not environment.executable("ffmpeg"):
                    raise RuntimeError("이 자막의 SRT 변환에 ffmpeg가 필요합니다. brew install ffmpeg 로 설치해 주세요.")
                target = work / "converted.srt"
                run_process(job, [environment.executable("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-i", str(subtitle), str(target)], timeout=120)
                subtitle = target
            cues = parse_srt(subtitle.read_text(encoding="utf-8-sig"))
        if not cues:
            raise RuntimeError("자막 내용이 비어 있습니다. 다른 언어 또는 Whisper를 선택해 주세요.")
        return cues

    def download_audio(self, job, url, work):
        job.update("download", "오디오를 내려받고 있습니다.")
        def progress(line):
            if line.startswith("__PROGRESS__"):
                match = re.search(r"([\d.]+)%", line)
                parts = line.split("|", 1)
                job.update("download", "오디오를 내려받고 있습니다.", float(match[1]) if match else None,
                           f"다운로드 남은 시간 {parts[1]}" if len(parts) > 1 and "NA" not in parts[1] else None)
        run_process(job, self.command() + ["-f", "bestaudio/best", "--newline", "--progress", "--progress-delta", "0.5",
                    "--progress-template", "download:__PROGRESS__%(progress._percent_str)s|%(progress._eta_str)s",
                    "-o", str(work / "audio.%(ext)s"), "--", url], timeout=14400, on_line=progress)
        files = [path for path in work.glob("audio.*") if path.suffix not in {".part", ".ytdl"}]
        if not files:
            raise RuntimeError("오디오 파일을 찾지 못했습니다. yt-dlp를 업데이트한 뒤 다시 시도해 주세요.")
        return max(files, key=lambda path: path.stat().st_size)

    def transcribe(self, job, audio, duration, model, language, work):
        info = model_info(environment.backend(), model)
        if info["downloaded"]:
            message = f"{model} 모델 준비 · 다운로드 완료된 모델({info['size_label']})을 사용합니다."
        elif info["state"] == "partial":
            message = f"{model} 모델 다운로드를 확인·재개합니다. 전체 모델 용량 {info['size_label']}, 기존 캐시에 따라 추가 다운로드량이 달라집니다."
        else:
            message = f"{model} 모델을 처음 내려받습니다. 추가 다운로드 {info['size_label']} · 실행 패키지와 별도이며 수 분 이상 걸릴 수 있습니다."
        job.update("stt_model", message)
        started = time.monotonic()
        def progress(line):
            nonlocal started
            if not line.startswith("__STT__"):
                return
            data = json.loads(line[len("__STT__"):])
            if data["phase"] == "ready":
                started = time.monotonic()
                job.update("stt", "Mac에서 음성을 받아쓰고 있습니다. 첫 구간을 처리한 뒤 남은 시간을 추정합니다.")
            elif data["phase"] == "chunk":
                done, total = data["done"], data["total"]
                elapsed = time.monotonic() - started
                remaining = max(0, elapsed / done * (total - done))
                job.update("stt", f"Mac에서 음성을 받아쓰고 있습니다. {done}/{total} 구간", done / total * 100,
                           f"약 {math.ceil(remaining / 60)}분 남음 · 실제 처리 속도 기준 추정")
        env = os.environ.copy()
        env.update({"HF_HOME": str(ROOT / ".cache" / "huggingface"), "HF_HUB_CACHE": str(ROOT / ".cache" / "models"),
                    "PYTHONUNBUFFERED": "1", "TOKENIZERS_PARALLELISM": "false", "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"})
        run_process(job, [str(environment.STT_PYTHON), str(ROOT / "scripts" / "whisper_worker.py"),
                    "--audio", str(audio), "--model", model, "--language", language, "--backend", environment.backend(),
                    "--work", str(work), "--ffmpeg", environment.executable("ffmpeg"), "--ffprobe", environment.executable("ffprobe")], timeout=86400, on_line=progress, env=env)
        return json.loads((work / "transcript.json").read_text(encoding="utf-8"))


def install_whisper(job):
    job.update("install", "Whisper 실행 패키지 설치 중 · 패키지와 설치 캐시 참고 용량 약 1.7GB, 모델은 별도입니다.")
    job.log(PACKAGE_NOTICE)
    run_process(job, [sys.executable, str(ROOT / "scripts" / "setup_whisper.py")], timeout=3600)
    if not environment.stt_available():
        raise RuntimeError("Whisper 설치 상태를 확인할 수 없습니다. 상세 기록을 확인해 주세요.")
    return {"source": "Whisper 설치 완료. 모델은 첫 받아쓰기 때 내려받습니다."}
