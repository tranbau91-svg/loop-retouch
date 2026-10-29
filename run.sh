#!/bin/zsh
# Chạy Loop AI Style Learning bằng môi trường ảo dùng chung với Loop AI Culling
VENV="${LOOP_VENV:-$HOME/.venvs/loop-ai-culling}"
cd "$(dirname "$0")"
exec "$VENV/bin/python" main.py "$@"
