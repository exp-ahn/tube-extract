"""Pure URL, filename and subtitle transformations (no network access)."""

import html
import json
import re
import unicodedata
from urllib.parse import parse_qs, urlparse


def normalize_url(value: str) -> str:
    value = value.strip()
    if len(value) > 2048:
        raise ValueError("링크가 너무 깁니다. YouTube 영상 하나의 링크를 입력해 주세요.")
    if not re.match(r"https?://", value, re.I):
        value = "https://" + value
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password:
        raise ValueError("올바른 YouTube 링크를 입력해 주세요.")
    host = (parsed.hostname or "").lower()
    if parsed.port not in {None, 80, 443}:
        raise ValueError("YouTube 기본 주소의 영상 링크를 입력해 주세요.")
    parts = parsed.path.strip("/").split("/")
    if host in {"youtu.be", "www.youtu.be"}:
        video_id = parts[0]
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com", "www.youtube-nocookie.com"}:
        if parts[0] == "watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        elif parts[0] in {"shorts", "embed", "live", "v"} and len(parts) > 1:
            video_id = parts[1]
        else:
            video_id = ""
    else:
        raise ValueError("YouTube 영상 링크만 사용할 수 있습니다. youtube.com 또는 youtu.be 링크를 넣어 주세요.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("영상 ID를 찾지 못했습니다. 채널·재생목록 대신 영상 하나의 링크를 넣어 주세요.")
    return f"https://www.youtube.com/watch?v={video_id}"


def safe_filename(title: str, limit: int = 150) -> str:
    text = unicodedata.normalize("NFC", title)
    text = re.sub(r'[\x00-\x1f\x7f/:\\<>"|?*]', " ", text)
    text = re.sub(r"\s+", " ", text).strip(" .")
    while len(text.encode("utf-8")) > limit:
        text = text[:-1]
    return text.strip(" .") or "YouTube 영상"


def clean_text(value: str) -> str:
    value = re.sub(r"<[^>]*>", "", value)
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def tidy_cues(cues: list[dict]) -> list[dict]:
    """Remove repeats/rolling caption overlap without deleting distant repetition."""
    result = []
    for cue in cues:
        start, end = max(0.0, float(cue["start"])), float(cue["end"])
        text = clean_text(str(cue["text"]))
        if not text or end <= start:
            continue
        if result and start < result[-1]["end"]:
            previous = result[-1]
            if text == previous["text"]:
                previous["end"] = max(previous["end"], end)
                continue
            if text.startswith(previous["text"]) and start <= previous["end"]:
                previous["text"] = text
                previous["end"] = max(previous["end"], end)
                continue
            # Auto captions often repeat the preceding line with new words.
            words, old = text.split(), previous["text"].split()
            for size in range(min(len(old), len(words)), 0, -1):
                if old[-size:] == words[:size]:
                    text = " ".join(words[size:])
                    break
            if not text:
                continue
        if result and result[-1]["end"] > start:
            result[-1]["end"] = max(result[-1]["start"] + 0.001, start)
        result.append({"start": start, "end": end, "text": text})
    return result


def parse_json3(content: str) -> list[dict]:
    events = json.loads(content).get("events", [])
    cues = []
    for event in events:
        if not event.get("segs"):
            continue
        start = event.get("tStartMs", 0) / 1000
        text = "".join(segment.get("utf8", "") for segment in event["segs"])
        cues.append({"start": start, "end": start + event.get("dDurationMs", 0) / 1000, "text": text})
    return tidy_cues(cues)


def parse_srt(content: str) -> list[dict]:
    pattern = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)[^\n]*\n(.*?)(?=\n\s*\n|\Z)", re.S)
    cues = []
    for match in pattern.finditer(content.replace("\r\n", "\n")):
        values = match.groups()
        def seconds(offset):
            h, m, s, ms = values[offset:offset + 4]
            return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")[:3]) / 1000
        cues.append({"start": seconds(0), "end": seconds(4), "text": values[8]})
    return tidy_cues(cues)


def timestamp(seconds: float) -> str:
    total = max(0, round(seconds * 1000))
    hours, total = divmod(total, 3_600_000)
    minutes, total = divmod(total, 60_000)
    secs, ms = divmod(total, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def render_srt(cues: list[dict]) -> str:
    return "\n\n".join(f"{i}\n{timestamp(c['start'])} --> {timestamp(c['end'])}\n{c['text']}" for i, c in enumerate(cues, 1)) + "\n"


def render_txt(cues: list[dict]) -> str:
    paragraphs, current = [], ""
    previous_end = 0.0
    for cue in cues:
        if current and (cue["start"] - previous_end > 2.5 or len(current) > 360):
            paragraphs.append(current)
            current = ""
        current = (current + " " + cue["text"]).strip()
        if re.search(r'[.!?。！？]["”\u2019\')\]]?$', current) and len(current) >= 90:
            paragraphs.append(current)
            current = ""
        previous_end = cue["end"]
    if current:
        paragraphs.append(current)
    return "\n\n".join(paragraphs) + "\n"


def subtitle_tracks(info: dict) -> list[dict]:
    tracks = []
    for source, key in (("manual", "subtitles"), ("auto", "automatic_captions")):
        for code, formats in (info.get(key) or {}).items():
            if code == "live_chat" or not formats:
                continue
            translated = any(parse_qs(urlparse(item.get("url", "")).query).get("tlang") for item in formats)
            tracks.append({"id": f"{source}:{code}", "code": code,
                           "name": formats[0].get("name") or code,
                           "source": source, "translated": translated})
    return sorted(tracks, key=lambda t: (0 if t["code"].startswith("ko") else 1 if t["code"].startswith("en") else 2, t["translated"], t["source"] != "manual", t["code"]))


def select_track(tracks: list[dict], preference: str) -> dict | None:
    if preference == "preferred":
        return tracks[0] if tracks else None
    return next((track for track in tracks if track["id"] == preference), None)
