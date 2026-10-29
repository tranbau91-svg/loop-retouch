#!/bin/zsh
# Cài đặt lần đầu. Nếu đã có môi trường của Loop AI Culling thì chỉ kiểm tra/bổ sung thư viện.
set -e
cd "$(dirname "$0")"
VENV="${LOOP_VENV:-$HOME/.venvs/loop-ai-culling}"
# venv đặt trong thư mục home vì ổ exFAT (SSD ngoài) không hỗ trợ symlink của venv
if [[ ! -x "$VENV/bin/python" ]]; then
  command -v uv >/dev/null 2>&1 || { echo "Cài uv trước: brew install uv"; exit 1; }
  uv venv --python 3.12 "$VENV"
fi
if command -v uv >/dev/null 2>&1; then
  VIRTUAL_ENV="$VENV" uv pip install -r requirements.txt
else
  "$VENV/bin/python" -m pip install -r requirements.txt
fi
"$VENV/bin/python" main.py --check
echo "\nXong. Chạy phần mềm: ./run.sh"
