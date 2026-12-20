#!/bin/zsh
typeset task_root="${0:A:h}"
source "$task_root/scripts/common.zsh" || exit 1
tube_native "${0:A}" "$@" || exit 1
cd -- "$TUBE_PROJECT_ROOT" || exit 1
tube_prepare_path
if ! tube_find_python whisper; then
  print 'Whisper용 Python 3.10~3.13이 필요합니다. Setup.command --with-whisper 로 준비해 주세요.'
  tube_pause
  exit 1
fi
"$TUBE_PYTHON" "$TUBE_PROJECT_ROOT/scripts/setup_whisper.py"
task_status=$?
tube_pause
exit $task_status
