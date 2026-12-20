#!/bin/zsh
typeset task_root="${0:A:h}"
source "$task_root/scripts/common.zsh" || exit 1
tube_native "${0:A}" "$@" || exit 1
cd -- "$TUBE_PROJECT_ROOT" || exit 1
tube_prepare_path
if ! tube_report; then
  [[ "${1:-}" != --check ]] && tube_pause
  exit 1
fi
[[ "${1:-}" == --check ]] && exit 0
"$TUBE_PYTHON" "$TUBE_PROJECT_ROOT/launch.py" "$@"
task_status=$?
if (( task_status != 0 )); then
  print '앱 실행에 실패했습니다. 위 안내와 README.md를 확인해 주세요.'
  tube_pause
fi
exit $task_status
