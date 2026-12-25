#!/bin/bash
# 구름 (Gureum) macOS 실행기 — 더블클릭하면 이 Mac 안에서만 본체를 켜고 브라우저를 엽니다.
# 환경변수: GUREUM_PYTHON · GUREUM_PORT(기본 29100) · GUREUM_DATA(기본 ~/Library/Application Support/Gureum)
set -e
cd "$(dirname "$0")"

if [ -n "$GUREUM_PYTHON" ]; then
  PY="$GUREUM_PYTHON"
elif [ -x ".venv/bin/python3" ]; then
  PY=".venv/bin/python3"
elif command -v python3 >/dev/null 2>&1; then
  PY="python3"
else
  echo "[Gureum] Python 3.11+ 를 찾지 못했어요. Homebrew(brew install python@3.11)로 설치해 주세요."
  read -r -p "엔터를 누르면 닫힙니다..."
  exit 1
fi

"$PY" -X utf8 구름_본체.py --열기 || {
  echo ""
  echo "[Gureum] 실행 중 문제가 생겼어요. 필수 꾸러미가 깔려 있는지 확인해 주세요:"
  echo "  $PY -m pip install pipecat-ai fastapi uvicorn httpx openai loguru cryptography"
  read -r -p "엔터를 누르면 닫힙니다..."
  exit 1
}
