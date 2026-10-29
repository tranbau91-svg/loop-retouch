"""Đọc/ghi ảnh cho Style Learning.

Quy ước nội bộ: ảnh là mảng float32 RGB (sRGB đã mã hoá gamma) trong [0, 1], kích thước H×W×3, đã xoay
đúng hướng theo EXIF. Không bao giờ ghi vào file nguồn: save_image từ chối đường dẫn trùng với ảnh gốc.
"""
from __future__ import annotations

import hashlib
import io
import logging
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from .config import RAW_EXTS

log = logging.getLogger(__name__)
Image.MAX_IMAGE_PIXELS = 400_000_000

try:
    import rawpy
    RAW_AVAILABLE = True
except Exception:  # pragma: no cover - phụ thuộc môi trường
    rawpy = None
    RAW_AVAILABLE = False

try:
    from PIL import ImageCms
    CMS_AVAILABLE = True
except Exception:  # pragma: no cover
    ImageCms = None
    CMS_AVAILABLE = False

ORIENTATION_TAG = 0x0112
# Chỉ giữ các thông số chụp phục vụ phân tích điều kiện ánh sáng; không lưu GPS, tên chủ máy, số serial.
_EXIF_KEEP = {33434: "exposure_time", 33437: "f_number", 34855: "iso", 37385: "flash", 37386: "focal_length",
              36867: "datetime_original"}


class ImageLoadError(Exception):
    pass


class ImageSaveError(Exception):
    pass


@dataclass
class LoadedImage:
    rgb: np.ndarray                      # float32 H×W×3 trong [0,1], đã xoay đúng hướng
    path: str
    bit_depth: int = 8                   # 8 hoặc 16 (độ sâu của nguồn)
    source_format: str = ""
    exif: bytes | None = None            # EXIF gốc (orientation đã đặt về 1) để ghi kèm ảnh xuất
    icc_converted: bool = False          # đã chuyển từ không gian màu khác (Adobe RGB…) về sRGB
    orientation: int = 1                 # orientation gốc trong EXIF (đã áp dụng vào pixel)
    shooting: dict = field(default_factory=dict)
    full_size: tuple[int, int] | None = None   # (w, h) gốc đã xoay đúng, kể cả khi đọc bản thu nhỏ

    @property
    def size(self) -> tuple[int, int]:
        return self.rgb.shape[1], self.rgb.shape[0]


def file_fingerprint(path: str | Path) -> str:
    """Băm nhanh nội dung (kích thước + 4 MB đầu + 1 MB cuối) để phát hiện ảnh trùng / ảnh bị đổi chỗ."""
    p = Path(path)
    size = p.stat().st_size
    h = hashlib.sha1(str(size).encode())
    with open(p, "rb") as fh:
        h.update(fh.read(4_000_000))
        if size > 5_000_000:
            fh.seek(-1_000_000, io.SEEK_END)
            h.update(fh.read())
    return h.hexdigest()


def _orient_array(a: np.ndarray, orientation: int) -> np.ndarray:
    """Áp dụng EXIF orientation lên mảng numpy (dùng cho ảnh 16-bit đọc bằng OpenCV)."""
    if orientation == 2:
        return a[:, ::-1]
    if orientation == 3:
        return a[::-1, ::-1]
    if orientation == 4:
        return a[::-1]
    if orientation == 5:
        return np.swapaxes(a, 0, 1)
    if orientation == 6:
        return np.rot90(a, -1)
    if orientation == 7:
        return np.rot90(a, 1)[::-1]  # transverse
    if orientation == 8:
        return np.rot90(a, 1)
    return a


def _shooting_info(exif) -> dict:
    out = {}
    try:
        merged = dict(exif)
        try:
            merged.update(exif.get_ifd(0x8769))
        except Exception:
            pass
        for tag, name in _EXIF_KEEP.items():
            v = merged.get(tag)
            if v is None:
                continue
            if name == "datetime_original":
                out[name] = str(v)
            else:
                try:
                    out[name] = float(v[0] if isinstance(v, tuple) else v)
                except Exception:
                    pass
    except Exception:
        pass
    return out


def _clean_exif_bytes(exif) -> bytes | None:
    try:
        exif[ORIENTATION_TAG] = 1
        return exif.tobytes()
    except Exception:
        return None


def _is_srgb(icc: bytes) -> bool:
    if not CMS_AVAILABLE:
        return True
    try:
        prof = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        desc = (ImageCms.getProfileDescription(prof) or "").lower()
        return "srgb" in desc or "iec61966" in desc
    except Exception:
        return True


def _to_srgb(img: Image.Image) -> tuple[Image.Image, bool]:
    icc = img.info.get("icc_profile")
    if not icc or not CMS_AVAILABLE or _is_srgb(icc):
        return img, False
    try:
        src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        dst = ImageCms.createProfile("sRGB")
        out = ImageCms.profileToProfile(img.convert("RGB"), src, dst, outputMode="RGB")
        return out, True
    except Exception as e:
        log.warning("Không chuyển được profile màu về sRGB (%s), xử lý như sRGB", e)
        return img, False


def _load_raw(path: str, half: bool) -> LoadedImage:
    if not RAW_AVAILABLE:
        raise ImageLoadError("Chưa cài rawpy nên không đọc được file RAW.")
    try:
        with rawpy.imread(path) as raw:
            fs = (raw.sizes.width, raw.sizes.height)
            if raw.sizes.flip in (5, 6):
                fs = (fs[1], fs[0])
            rgb16 = raw.postprocess(use_camera_wb=True, output_bps=16, half_size=half,
                                    output_color=rawpy.ColorSpace.sRGB)
    except Exception as e:
        raise ImageLoadError(f"Không giải mã được RAW: {e}") from e
    return LoadedImage(rgb=rgb16.astype(np.float32) / 65535.0, path=path, bit_depth=16, source_format="RAW",
                       full_size=fs)


def _source_bits(path: str, img: Image.Image) -> int:
    """Độ sâu bit mỗi kênh đọc từ header (không giải mã ảnh). Chỉ ảnh > 8 bit mới cần đọc bằng OpenCV."""
    try:
        if img.format == "PNG":
            with open(path, "rb") as fh:
                head = fh.read(25)
            return head[24] if len(head) == 25 and head[12:16] == b"IHDR" else 8
        if img.format == "TIFF":
            bps = img.tag_v2.get(258, (8,))
            return max(bps) if isinstance(bps, tuple) else int(bps)
    except Exception:
        return 16  # không chắc -> để OpenCV kiểm tra
    return 8


def _load_16bit_cv(path: str, pil_img: Image.Image | None) -> LoadedImage | None:
    """PNG/TIFF 16-bit: Pillow không đọc được RGB 48-bit -> dùng OpenCV, tự xoay theo EXIF."""
    arr = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if arr is None or arr.dtype != np.uint16:
        return None
    if arr.ndim == 2:
        arr = np.stack([arr] * 3, axis=-1)
    elif arr.shape[2] == 4:
        arr = cv2.cvtColor(arr, cv2.COLOR_BGRA2RGB)
    else:
        arr = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
    orientation, exif_bytes, shooting = 1, None, {}
    if pil_img is not None:
        exif = pil_img.getexif()
        orientation = int(exif.get(ORIENTATION_TAG, 1) or 1)
        shooting = _shooting_info(exif)
        exif_bytes = _clean_exif_bytes(exif) if len(exif) else None
    arr = np.ascontiguousarray(_orient_array(arr, orientation))
    return LoadedImage(rgb=arr.astype(np.float32) / 65535.0, path=path, bit_depth=16,
                       source_format=Path(path).suffix.upper().lstrip("."), exif=exif_bytes,
                       orientation=orientation, shooting=shooting)


def load_image(path: str | Path, max_side: int | None = None) -> LoadedImage:
    """Đọc ảnh đúng hướng. max_side=None: độ phân giải gốc (để xuất); có giá trị: bản thu nhỏ để phân tích."""
    path = str(path)
    p = Path(path)
    if not p.is_file():
        raise ImageLoadError(f"Không tìm thấy file: {path}")
    ext = p.suffix.lower()
    if ext in RAW_EXTS:
        li = _load_raw(path, half=max_side is not None)
    else:
        try:
            img = Image.open(path)
        except Exception as e:
            raise ImageLoadError(f"Không mở được ảnh: {e}") from e
        li = None
        if ext in (".png", ".tif", ".tiff") and _source_bits(path, img) > 8:
            # PNG/TIFF 16-bit (kể cả RGB 48-bit Pillow không đọc trọn vẹn) -> OpenCV giữ đủ độ sâu
            li = _load_16bit_cv(path, img)
        if li is None and ext in (".tif", ".tiff"):
            try:
                img.load()
            except Exception as e:
                raise ImageLoadError(f"Không đọc được TIFF này: {e}") from e
        if li is None:
            try:
                fmt = img.format or ext.upper().lstrip(".")
                src_size = img.size
                if max_side and img.format == "JPEG":
                    img.draft("RGB", (max_side, max_side))
                exif = img.getexif()
                orientation = int(exif.get(ORIENTATION_TAG, 1) or 1)
                shooting = _shooting_info(exif)
                img2 = ImageOps.exif_transpose(img)
                if img2.mode in ("I;16", "I;16B", "I;16L", "I"):
                    a = np.asarray(img2, dtype=np.float32)
                    rgb = np.repeat((a / (65535.0 if a.max() > 255 else 255.0))[..., None], 3, axis=2)
                    li = LoadedImage(rgb=np.clip(rgb, 0, 1).astype(np.float32), path=path, bit_depth=16,
                                     source_format=fmt, orientation=orientation, shooting=shooting)
                else:
                    if img2.mode == "RGBA" or img2.mode == "LA" or (img2.mode == "P" and "transparency" in img2.info):
                        rgba = img2.convert("RGBA")
                        bg = Image.new("RGB", rgba.size, (255, 255, 255))
                        bg.paste(rgba, mask=rgba.split()[-1])
                        img2 = bg
                    img2.info["icc_profile"] = img.info.get("icc_profile")
                    img3, converted = _to_srgb(img2)
                    rgb = np.asarray(img3.convert("RGB"), dtype=np.float32) / 255.0
                    li = LoadedImage(rgb=rgb, path=path, bit_depth=8, source_format=fmt,
                                     exif=_clean_exif_bytes(exif) if len(exif) else None,
                                     icc_converted=converted, orientation=orientation, shooting=shooting)
            except ImageLoadError:
                raise
            except Exception as e:
                raise ImageLoadError(f"Ảnh lỗi hoặc không đọc được: {e}") from e
    if li.rgb.ndim != 3 or li.rgb.shape[2] != 3 or li.rgb.size == 0:
        raise ImageLoadError("Ảnh không có dữ liệu màu hợp lệ.")
    if li.full_size is None:
        if li.source_format not in ("RAW",) and "src_size" in locals():
            fw, fh = src_size
            li.full_size = (fh, fw) if li.orientation in (5, 6, 7, 8) else (fw, fh)
        else:
            li.full_size = (li.rgb.shape[1], li.rgb.shape[0])
    if max_side and max(li.rgb.shape[:2]) > max_side:
        li.rgb = resize_max(li.rgb, max_side)
    li.rgb = np.ascontiguousarray(li.rgb, dtype=np.float32)
    return li


def resize_max(rgb: np.ndarray, max_side: int) -> np.ndarray:
    h, w = rgb.shape[:2]
    s = max_side / max(h, w)
    if s >= 1:
        return rgb
    return cv2.resize(rgb, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA)


def _same_file(a: Path, b: Path) -> bool:
    try:
        if a.exists() and b.exists():
            return a.samefile(b)
    except OSError:
        pass
    return a.resolve() == b.resolve()


def save_image(rgb: np.ndarray, out_path: str | Path, source: LoadedImage | None = None, quality: int = 95,
               overwrite: bool = False, bit_depth: int | None = None, strip_gps: bool = False) -> Path:
    """Ghi ảnh kết quả. Không bao giờ ghi đè ảnh nguồn; không ghi đè file khác trừ khi overwrite=True."""
    out = Path(out_path)
    if source is not None and _same_file(out, Path(source.path)):
        raise ImageSaveError("Không được ghi đè ảnh gốc. Hãy chọn tên file hoặc thư mục khác.")
    if out.exists() and not overwrite:
        raise ImageSaveError(f"File đã tồn tại: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    ext = out.suffix.lower()
    if not np.all(np.isfinite(rgb)):
        raise ImageSaveError("Ảnh kết quả có giá trị không hợp lệ (NaN/Inf).")
    rgb = np.clip(rgb, 0.0, 1.0)
    depth = bit_depth or (source.bit_depth if source is not None else 8)
    exif = source.exif if source is not None else None
    if exif and strip_gps:
        exif = _without_gps(exif)
    srgb_icc = None
    if CMS_AVAILABLE:
        try:
            srgb_icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        except Exception:
            srgb_icc = None
    try:
        if ext in (".jpg", ".jpeg"):
            im = Image.fromarray((rgb * 255.0 + 0.5).astype(np.uint8), "RGB")
            kw = {"quality": int(quality), "subsampling": 0, "optimize": True}
            if exif:
                kw["exif"] = exif
            if srgb_icc:
                kw["icc_profile"] = srgb_icc
            im.save(out, "JPEG", **kw)
        elif ext in (".tif", ".tiff", ".png") and depth == 16:
            a16 = (rgb * 65535.0 + 0.5).astype(np.uint16)
            ok = cv2.imwrite(str(out), cv2.cvtColor(a16, cv2.COLOR_RGB2BGR))
            if not ok:
                raise ImageSaveError("OpenCV không ghi được file 16-bit.")
        elif ext in (".tif", ".tiff", ".png"):
            im = Image.fromarray((rgb * 255.0 + 0.5).astype(np.uint8), "RGB")
            kw = {}
            if srgb_icc:
                kw["icc_profile"] = srgb_icc
            if exif and ext != ".png":
                kw["exif"] = exif
            im.save(out, "TIFF" if ext != ".png" else "PNG", **kw)
        else:
            raise ImageSaveError(f"Định dạng xuất không hỗ trợ: {ext} (dùng .jpg, .tif, .png)")
    except ImageSaveError:
        raise
    except Exception as e:
        raise ImageSaveError(f"Không ghi được ảnh: {e}") from e
    return out


def _without_gps(exif_bytes: bytes) -> bytes | None:
    """Bỏ khối GPS (0x8825) khỏi EXIF khi giao ảnh cho khách."""
    try:
        ex = Image.Exif()
        ex.load(exif_bytes)
        ex.pop(0x8825, None)
        return ex.tobytes()
    except Exception:
        return None


def make_thumbnail(rgb: np.ndarray, out_path: str | Path, side: int = 256) -> Path:
    small = resize_max(rgb, side)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(small, 0, 1) * 255 + 0.5).astype(np.uint8)).save(out, "JPEG", quality=85)
    return out
