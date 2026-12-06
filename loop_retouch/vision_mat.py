# -*- coding: utf-8 -*-
"""vision_mat.py - Tìm khuôn mặt bằng Apple Vision (chạy trên Neural Engine của Mac).

Apple Vision thu nhỏ ảnh trước khi tìm, nên mặt nhỏ trong ảnh nhóm bị mất.
Cách xử lý (đã thử trên ảnh nhóm 18 người: tìm đủ 18/18 mặt trong 0.16 giây):
  chia ảnh thành các ô ~1900px chồng nhau 25% -> tìm mặt trong từng ô bằng thuật toán mới nhất
  -> chấm điểm chất lượng đúng các mặt đó -> gộp lại, bỏ mặt bị đếm trùng.

Dùng:
    import vision_mat
    if vision_mat.CO_VISION:
        mats = vision_mat.tim_mat(anh_bgr)   # [{'box': [x, y, w, h], 'q': 0..1 hoặc None}, ...]
"""
import mac_bo_nho as mbn
import math
import os
import tempfile

import cv2
import numpy as np

try:
    import Vision
    from Foundation import NSURL
    CO_VISION = True
except Exception:          # chưa cài pyobjc-framework-Vision hoặc không phải máy Mac
    CO_VISION = False

CANH_O = 1900              # kích thước mỗi ô (px)
CHONG = 0.25               # các ô chồng lên nhau 25% để mặt nằm giữa 2 ô không bị cắt


def _req(loai):
    """Tạo yêu cầu Vision với phiên bản thuật toán mới nhất máy hỗ trợ."""
    req = loai.alloc().init()
    try:
        rev = loai.supportedRevisions().lastIndex()
        if rev:
            req.setRevision_(rev)
    except Exception:
        pass
    return req


def _khung(obs, W, H):
    """Vision trả toạ độ 0..1 với gốc ở góc DƯỚI trái -> đổi sang pixel, gốc trên trái."""
    b = obs.boundingBox()
    return (b.origin.x * W, (1 - b.origin.y - b.size.height) * H, b.size.width * W, b.size.height * H)


def _cac_o(W, H):
    cot, hang = max(1, math.ceil(W / CANH_O)), max(1, math.ceil(H / CANH_O))
    tw, th = W / cot, H / hang
    for r in range(hang):
        for c in range(cot):
            yield (int(max(0, c * tw - tw * CHONG)), int(max(0, r * th - th * CHONG)),
                   int(min(W, (c + 1) * tw + tw * CHONG)), int(min(H, (r + 1) * th + th * CHONG)))


@mbn.co_ho
def _mat_trong_o(img, o, tep_tam):
    x0, y0, x1, y1 = o
    cv2.imwrite(tep_tam, img[y0:y1, x0:x1], [cv2.IMWRITE_JPEG_QUALITY, 94])
    h = Vision.VNImageRequestHandler.alloc().initWithURL_options_(NSURL.fileURLWithPath_(tep_tam), None)
    r1 = _req(Vision.VNDetectFaceRectanglesRequest)
    ok, _ = h.performRequests_error_([r1], None)
    mats = list(r1.results() or []) if ok else []
    if not mats:
        return []
    r2 = _req(Vision.VNDetectFaceCaptureQualityRequest)
    r2.setInputFaceObservations_(mats)
    h.performRequests_error_([r2], None)
    diem = list(r2.results() or [])
    kq = []
    for i, ob in enumerate(mats):
        x, y, w, hh = _khung(ob, x1 - x0, y1 - y0)
        q = None
        if i < len(diem) and diem[i].faceCaptureQuality() is not None:
            q = float(diem[i].faceCaptureQuality())
        kq.append({"box": [x + x0, y + y0, w, hh], "q": q})
    return kq


def tim_mat(img):
    """img: ảnh BGR (numpy). Trả về danh sách mặt theo toạ độ của img."""
    if not CO_VISION or img is None:
        return []
    H, W = img.shape[:2]
    fd, tep_tam = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    tat_ca = []
    try:
        for o in _cac_o(W, H):
            tat_ca += _mat_trong_o(img, o, tep_tam)
    finally:
        try:
            os.remove(tep_tam)
        except OSError:
            pass
    # bỏ trùng: giữ khung lớn hơn (thường là bản thấy đầy đủ, không bị cắt ở mép ô)
    tat_ca.sort(key=lambda m: -m["box"][2])
    giu = []
    for m in tat_ca:
        cx, cy = m["box"][0] + m["box"][2] / 2, m["box"][1] + m["box"][3] / 2
        if all(np.hypot(cx - g["box"][0] - g["box"][2] / 2, cy - g["box"][1] - g["box"][3] / 2)
               > 0.5 * max(m["box"][2], g["box"][2]) for g in giu):
            giu.append(m)
    return giu


@mbn.co_ho
def diem_tham_my(img):
    """Điểm thẩm mỹ cả ảnh của Apple (-1 xấu .. 1 đẹp): bố cục, ánh sáng, màu, độ nét. None nếu không có."""
    if not CO_VISION or img is None or not hasattr(Vision, "VNCalculateImageAestheticsScoresRequest"):
        return None
    H, W = img.shape[:2]
    s = min(1.0, 2048 / max(H, W))
    nho = cv2.resize(img, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA) if s < 1 else img
    fd, tep = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    try:
        cv2.imwrite(tep, nho, [cv2.IMWRITE_JPEG_QUALITY, 92])
        h = Vision.VNImageRequestHandler.alloc().initWithURL_options_(NSURL.fileURLWithPath_(tep), None)
        r = _req(Vision.VNCalculateImageAestheticsScoresRequest)
        ok, _ = h.performRequests_error_([r], None)
        kq = list(r.results() or []) if ok else []
        return float(kq[0].overallScore()) if kq else None
    except Exception:
        return None
    finally:
        try:
            os.remove(tep)
        except OSError:
            pass
