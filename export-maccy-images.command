#!/bin/zsh

set -u
SCRIPT_DIR="${0:A:h}"
/usr/bin/env python3 "$SCRIPT_DIR/maccy_export.py"
STATUS=$?

if (( STATUS != 0 )); then
  echo
  echo "오류가 발생했습니다. 위 메시지를 확인한 뒤 Enter를 누르면 닫힙니다."
  read -r
fi

exit $STATUS
