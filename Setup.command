#!/bin/zsh
# First installation only. Start.command never installs global software.
typeset task_root="${0:A:h}"
source "$task_root/scripts/common.zsh" || exit 1
tube_native "${0:A}" "$@" || exit 1
cd -- "$TUBE_PROJECT_ROOT" || exit 1
umask 077

typeset task_whisper=ask task_start=yes task_check=no
for task_arg in "$@"; do
  case "$task_arg" in
    --with-whisper) task_whisper=yes ;;
    --without-whisper) task_whisper=no ;;
    --no-start) task_start=no ;;
    --check) task_check=yes ;;
    --help) print 'Setup.command [--with-whisper|--without-whisper] [--no-start] [--check]'; exit 0 ;;
    *) print -u2 "알 수 없는 옵션: $task_arg"; exit 2 ;;
  esac
done
tube_prepare_path
if [[ "$task_check" == yes ]]; then
  tube_report
  exit $?
fi

tube_setup() {
  local task_tool task_answer task_download task_result
  local -a task_formulae=()
  print 'Tube Extract 첫 설치: Python · yt-dlp · ffmpeg/ffprobe · Deno'
  print '기존 도구는 재사용합니다. Node·MacWhisper는 설치하지 않습니다.'
  tube_find_python whisper || task_formulae+=(python@3.12)
  whence -p yt-dlp >/dev/null || task_formulae+=(yt-dlp)
  if ! whence -p ffmpeg >/dev/null || ! whence -p ffprobe >/dev/null; then
    task_formulae+=(ffmpeg)
  fi
  whence -p deno >/dev/null || task_formulae+=(deno)
  if (( ${#task_formulae} )) && [[ -z "$TUBE_BREW" ]]; then
    print 'Homebrew가 필요합니다. brew.sh 공식 설치 프로그램을 실행합니다.'
    print 'Homebrew가 시스템 변경 내용을 표시하며 관리자 암호·확인을 요청할 수 있습니다.'
    # Store only the official HTTPS installer in a private temporary directory.
    task_download="$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/tube-extract-brew.XXXXXX")" || return 1
    /usr/bin/curl --proto '=https' --tlsv1.2 -fsSL --connect-timeout 20 --max-time 180 \
      https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh -o "$task_download/install.sh"
    task_result=$?
    if (( task_result == 0 )); then
      /bin/bash "$task_download/install.sh"
      task_result=$?
    fi
    /bin/rm -f -- "$task_download/install.sh"
    /bin/rmdir -- "$task_download"
    (( task_result == 0 )) || return $task_result
    tube_prepare_path
    [[ -n "$TUBE_BREW" ]] || { print 'Homebrew를 찾지 못했습니다. https://brew.sh 안내를 확인해 주세요.'; return 1; }
  fi
  if (( ${#task_formulae} )); then
    print "필요한 항목 설치: ${(j:, :)task_formulae}"
    "$TUBE_BREW" install "${task_formulae[@]}" || return $?
  fi
  tube_prepare_path
  tube_report || return 1
  if [[ "$task_whisper" == ask ]]; then
    task_whisper=no
    if ! "$TUBE_PYTHON" "$TUBE_PROJECT_ROOT/scripts/setup_whisper.py" --check; then
      "$TUBE_PYTHON" "$TUBE_PROJECT_ROOT/scripts/setup_whisper.py" --info || return $?
      if [[ -t 0 ]]; then
        read 'task_answer?지금 Whisper 실행 패키지를 설치할까요? 권장 기본값: 나중에 설치 [y/N] '
        [[ "$task_answer" == [yY] || "$task_answer" == [yY][eE][sS] ]] && task_whisper=yes
      fi
    fi
  fi
  if [[ "$task_whisper" == yes ]]; then
    tube_find_python whisper || { print 'Whisper용 Python을 찾지 못했습니다.'; return 1; }
    "$TUBE_PYTHON" "$TUBE_PROJECT_ROOT/scripts/setup_whisper.py" || return $?
  fi
  print '설치가 완료되었습니다. 다음부터는 Start.command만 실행하세요.'
  if [[ "$task_start" == yes ]]; then
    /bin/zsh "$TUBE_PROJECT_ROOT/Start.command"
    return $?
  fi
  return 0
}

tube_setup
task_status=$?
if (( task_status )); then
  print -u2 '설치하지 못했습니다. 네트워크·저장 공간·Homebrew의 macOS 지원 여부를 확인하고 Setup.command를 다시 실행해 주세요.'
  tube_pause
fi
exit $task_status
