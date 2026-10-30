#!/bin/bash
# Cài môi trường Python riêng cho Loop Retouch (~/.venvs/loop-retouch). Chạy lại nhiều lần được.
VENV="$HOME/.venvs/loop-retouch"
command -v uv >/dev/null 2>&1 || { echo "Cần uv: brew install uv"; read -r; exit 1; }
[ -x "$VENV/bin/python" ] || uv venv --python 3.13 "$VENV"
VIRTUAL_ENV="$VENV" uv pip install numpy "opencv-contrib-python<5" mediapipe rawpy pillow onnxruntime \
  pyobjc-framework-Vision pyobjc-framework-Quartz pywebview torch   # torch: xoá thông minh (LaMa big-lama.pt đặt trong loop_retouch/)
"$VENV/bin/python" -c "import numpy, cv2, mediapipe, rawpy, PIL, onnxruntime; print('Xong – OpenCV', cv2.__version__)"
echo "Có thể đóng cửa sổ này và bấm đúp 'MO LOOP RETOUCH.command'."
