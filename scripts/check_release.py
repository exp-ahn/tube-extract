#!/usr/bin/env python3
"""Inspect Git upload candidates without displaying matched secret values."""

import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
PRIVATE_DIRS = {".runtime", ".cache", "exports", "node_modules", "__pycache__", ".venv"}
PRIVATE_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".cookies", ".har", ".mp3", ".m4a", ".wav", ".webm", ".mp4", ".zip", ".pyc"}
PATTERNS = {
    "개인 홈 경로": re.compile("/" + "Users" + r"/[^\s/'\"<>$]+"),
    "개인 키": re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----"),
    "GitHub 토큰": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b"),
    "AWS 접근 키": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "서비스 API 키": re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{32,}\b"),
    "자격 증명 포함 URL": re.compile(r"https?://[^\s/@:]+:[^\s/@]+@"),
}


def inspect_file(relative: str, content: str | None):
    path = Path(relative)
    problems = []
    if (any(part in PRIVATE_DIRS or part.startswith('.venv-stt') for part in path.parts)
            or path.suffix.lower() in PRIVATE_SUFFIXES
            or path.name.startswith('.env') and not path.name.endswith('.example')
            or path.name.startswith(('cookies', 'id_rsa', 'id_ed25519'))
            or path.name in {'.netrc', '.pypirc'} or path.suffix == '.log'):
        problems.append((relative, 0, "런타임·개인 파일"))
    if content is not None:
        for line_number, line in enumerate(content.splitlines(), 1):
            for label, pattern in PATTERNS.items():
                if pattern.search(line):
                    problems.append((relative, line_number, label))
    return problems


def candidates(root=ROOT):
    result = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'], cwd=root, capture_output=True, check=True)
    return sorted(set(os.fsdecode(item) for item in result.stdout.split(b'\0') if item))


def main():
    problems = []
    files = candidates()
    for relative in files:
        path = ROOT / relative
        if path.is_symlink():
            problems.append((relative, 0, "업로드 후보 심볼릭 링크 (수동 검토 필요)"))
            continue
        if not path.is_file():
            continue
        if path.stat().st_size > 2 * 1024 * 1024:
            problems.append((relative, 0, "2 MB 초과 파일 (모델·출력·비밀 파일인지 검토)"))
            continue
        try:
            content = path.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            content = None
        problems.extend(inspect_file(relative, content))
    for relative, line, kind in problems:
        print(f'{relative}{":" + str(line) if line else ""}: {kind}')
    if problems:
        print(f'공개 전 확인할 항목 {len(problems)}개. 일치한 값은 표시하지 않습니다.')
        return 1
    print(f'Git 업로드 후보 {len(files)}개: 개인 홈 경로·주요 비밀 패턴·런타임 파일 검사 통과.')
    print('이 검사는 Git 과거 이력이나 모든 종류의 비밀을 보증하지 않습니다.')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, subprocess.CalledProcessError):
        print('Git 프로젝트 루트에서 실행해 주세요. Git이 필요합니다.')
        raise SystemExit(2)
