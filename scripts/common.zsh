# Shared by the .command launchers. Never source user shell profiles or eval brew output.
typeset -g TUBE_PROJECT_ROOT="${${(%):-%x}:A:h:h}"
typeset -g TUBE_BREW="" TUBE_PYTHON=""
typeset -ga TUBE_MISSING=()

tube_pause() {
  if [[ -t 0 && -t 1 ]]; then
    read 'task_reply?Enter를 누르면 닫습니다. '
  fi
}

tube_native() {
  if [[ "$(/usr/bin/uname -s)" != Darwin ]]; then
    print -u2 '이 런처는 macOS 전용입니다.'
    return 1
  fi
  if [[ "$(/usr/sbin/sysctl -in sysctl.proc_translated 2>/dev/null)" == 1 ]]; then
    print 'Rosetta를 감지했습니다. Apple Silicon 기본 아키텍처로 다시 실행합니다.'
    exec /usr/bin/arch -arm64 /bin/zsh "$@"
    return 1
  fi
}

tube_prepare_path() {
  local task_arch="$(/usr/bin/uname -m)" task_brew task_prefix task_python_prefix
  local -a task_candidates
  if [[ "$task_arch" == arm64 ]]; then
    export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
    task_candidates=(/opt/homebrew/bin/brew)
  else
    export PATH="/usr/local/bin:$PATH"
    task_candidates=(/usr/local/bin/brew)
  fi
  [[ -n "${HOMEBREW_PREFIX:-}" ]] && task_candidates+=("$HOMEBREW_PREFIX/bin/brew")
  task_brew="$(whence -p brew 2>/dev/null)"
  [[ -n "$task_brew" ]] && task_candidates+=("$task_brew")
  TUBE_BREW=""
  for task_brew in "${task_candidates[@]}"; do
    [[ -x "$task_brew" ]] || continue
    task_prefix="$(HOMEBREW_NO_AUTO_UPDATE=1 "$task_brew" --prefix 2>/dev/null)" || continue
    [[ -d "$task_prefix" && "$task_prefix" != *$'\n'* ]] || continue
    # An Intel Homebrew under Rosetta must not supply the MLX Python.
    [[ "$task_arch" == arm64 && "$task_prefix" == /usr/local ]] && continue
    [[ "$task_arch" == x86_64 && "$task_prefix" == /opt/homebrew ]] && continue
    TUBE_BREW="$task_brew"
    export PATH="$task_prefix/bin:$task_prefix/sbin:$PATH"
    task_python_prefix="$(HOMEBREW_NO_AUTO_UPDATE=1 "$task_brew" --prefix python@3.12 2>/dev/null)"
    [[ -d "$task_python_prefix/bin" ]] && export PATH="$task_python_prefix/bin:$PATH"
    break
  done
  export PATH="$HOME/.local/bin:$PATH"
  export PYTHONUNBUFFERED=1
  rehash
}

tube_find_python() {
  local task_candidate task_path task_arch="$(/usr/bin/uname -m)" task_mode="${1:-app}"
  TUBE_PYTHON=""
  for task_candidate in python3.12 python3.13 python3.11 python3.10 python3; do
    task_path="$(whence -p "$task_candidate" 2>/dev/null)"
    [[ -x "$task_path" ]] || continue
    if "$task_path" -c 'import platform,sys; mode,arch=sys.argv[1:]; v=sys.version_info[:2]; raise SystemExit(0 if v >= (3,10) and (mode != "whisper" or v <= (3,13)) and platform.machine() == arch else 1)' "$task_mode" "$task_arch" 2>/dev/null; then
      TUBE_PYTHON="$task_path"
      return 0
    fi
  done
  return 1
}

tube_missing_tools() {
  local task_tool
  TUBE_MISSING=()
  for task_tool in yt-dlp ffmpeg ffprobe deno; do
    whence -p "$task_tool" >/dev/null 2>&1 || TUBE_MISSING+=("$task_tool")
  done
  (( ${#TUBE_MISSING} == 0 ))
}

tube_report() {
  local task_result=0
  if tube_find_python; then
    print "Python: $("$TUBE_PYTHON" --version) · $(/usr/bin/uname -m)"
  else
    print 'Python 3.10 이상의 기본 아키텍처 실행 파일이 필요합니다.'
    task_result=1
  fi
  if ! tube_missing_tools; then
    print "설치 필요: ${(j:, :)TUBE_MISSING}"
    task_result=1
  fi
  if (( task_result )); then
    print '이 폴더의 Setup.command를 실행하면 필요한 도구를 설치하고 앱을 엽니다.'
  else
    print '기본 실행 환경이 준비되었습니다. Node와 MacWhisper는 필요하지 않습니다.'
  fi
  return $task_result
}
