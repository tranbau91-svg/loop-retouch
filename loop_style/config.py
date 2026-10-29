"""Cấu hình chung và đường dẫn dữ liệu của Loop AI Style Learning (chỉ lưu trên máy)."""
from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP_NAME = "Loop AI Style Learning"
APP_VERSION = "1.0.0"
# Phiên bản thuật toán trích xuất đặc trưng. Đổi khi công thức đo thay đổi -> hồ sơ cũ cần phân tích lại.
ANALYZER_VERSION = 1
# Phiên bản engine áp dụng (ghi vào kế hoạch chỉnh để biết ảnh xuất ra bằng cách nào)
ENGINE_VERSION = 1

ANALYSIS_SIDE = 1024        # cạnh dài chuẩn hoá khi phân tích (ảnh xuất vẫn giữ độ phân giải gốc)
FACE_SIDE = 1600            # cạnh dài khi tìm khuôn mặt
THUMB_SIDE = 256


def app_dir() -> Path:
    # Đọc biến môi trường mỗi lần gọi để test có thể trỏ sang thư mục tạm
    return Path(os.environ.get("LOOP_STYLE_HOME", Path.home() / "Library/Application Support/LoopStyleLearning"))


def db_path() -> Path:
    return app_dir() / "styles.db"


def thumbs_dir() -> Path:
    return app_dir() / "thumbs"


def models_dirs() -> list[Path]:
    """Nơi tìm mô hình khuôn mặt: thư mục riêng, rồi thư mục của Loop AI Culling (dùng chung, chỉ đọc)."""
    dirs = [app_dir() / "models"]
    extra = os.environ.get("LOOP_STYLE_MODELS")
    if extra:
        dirs.insert(0, Path(extra))
    dirs.append(Path.home() / "Library/Application Support/LoopAICulling/models")
    return dirs


JPEG_EXTS = {".jpg", ".jpeg"}
OTHER_EXTS = {".png", ".tif", ".tiff"}
RAW_EXTS = {".cr2", ".cr3", ".nef", ".nrw", ".arw", ".srf", ".sr2", ".raf", ".dng",
            ".orf", ".rw2", ".pef", ".srw", ".3fr", ".iiq", ".rwl", ".x3f"}
SUPPORTED_EXTS = JPEG_EXTS | OTHER_EXTS | RAW_EXTS


def is_supported(path: str | Path) -> bool:
    p = Path(path)
    # ổ exFAT tạo file "._ten.jpg" (metadata macOS) – không phải ảnh
    return p.suffix.lower() in SUPPORTED_EXTS and not p.name.startswith("._")


def ensure_dirs() -> None:
    for d in (app_dir(), thumbs_dir(), app_dir() / "logs", app_dir() / "backups"):
        d.mkdir(parents=True, exist_ok=True)


def setup_logging(level=logging.INFO) -> None:
    ensure_dirs()
    root = logging.getLogger()
    if any(isinstance(h, RotatingFileHandler) for h in root.handlers):
        return
    root.setLevel(level)
    fh = RotatingFileHandler(app_dir() / "logs" / "style_learning.log", maxBytes=2_000_000, backupCount=3,
                             encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setLevel(logging.WARNING)
    root.addHandler(sh)
