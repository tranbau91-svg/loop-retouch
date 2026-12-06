#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mat_na_ai.py – mặt nạ người / phông nền chính xác hơn cho Loop Retouch (chạy hoàn toàn trên máy, không cần mạng).

  1. Apple Vision (macOS 14+): tách TIỀN CẢNH (cả nhóm người, kể cả ảnh tập thể đông người) và tách người có
     sẵn trong hệ điều hành – nhanh, dùng Neural Engine;
  2. làm sắc viền theo ảnh (guided filter): viền tóc, vai, váy bám đúng mép thật thay vì viền tròn mờ;
  3. chia TỪNG NGƯỜI: hạt giống từ phân vùng đầu-vai / thân của từng khuôn mặt (lõi), loang (watershed) trong
     vùng người của Vision -> mỗi điểm ảnh thuộc về đúng một người;
  4. Da / Tóc / Quần áo: lớp của mô hình phân vùng selfie (lõi) cắt theo vùng người đã làm sắc.

Không có Vision (máy cũ) -> trả None, phần mềm dùng lại cách cũ (chỉ phân vùng selfie).
"""
import mac_bo_nho as mbn
import hashlib
import threading
from collections import OrderedDict

import cv2
import numpy as np

CANH_VISION = 1600            # cạnh dài ảnh đưa vào Vision
_KHOA = threading.Lock()
_TIEN_CANH = OrderedDict()    # dấu vân tay ảnh -> mặt nạ tiền cảnh float32 (≤ 1600 px)
_NGUOI = OrderedDict()        # (vân tay, W, H, số người) -> (mặt nạ cả nhóm, nhãn từng người)
_LOI = {"vision": ""}


def van_tay(img):
    """Dấu vân tay gần như không đổi theo độ phân giải (ảnh xem 1600 px hay ảnh xuất cỡ gốc đều ra cùng mã)."""
    nho = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (16, 16), interpolation=cv2.INTER_AREA)
    return img.shape[1] / img.shape[0] // 0.01, hashlib.sha1((nho // 24).astype(np.uint8).tobytes()).hexdigest()


@mbn.co_ho
def _vision_tien_canh(bgr):
    mbn.sua_vision()
    import Quartz
    import Vision
    from Foundation import NSData
    ok, b = cv2.imencode(".png", bgr)
    h = Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(b.tobytes(), len(b)), None)
    r = Vision.VNGenerateForegroundInstanceMaskRequest.alloc().initWithCompletionHandler_(None)
    ok, _ = h.performRequests_error_([r], None)
    if not ok or not r.results():
        return np.zeros(bgr.shape[:2], np.float32)
    o = r.results()[0]
    pb, _ = o.generateScaledMaskForImageForInstances_fromRequestHandler_error_(o.allInstances(), h, None)
    Quartz.CVPixelBufferLockBaseAddress(pb, 1)
    try:
        w, hh = Quartz.CVPixelBufferGetWidth(pb), Quartz.CVPixelBufferGetHeight(pb)
        bpr = Quartz.CVPixelBufferGetBytesPerRow(pb)
        a = np.frombuffer(Quartz.CVPixelBufferGetBaseAddress(pb).as_buffer(bpr * hh), np.uint8).reshape(hh, bpr).copy()
    finally:
        Quartz.CVPixelBufferUnlockBaseAddress(pb, 1)
    m = a.view(np.float32)[:, :w] if Quartz.CVPixelBufferGetPixelFormatType(pb) == 1278226534 else a[:, :w] / 255.0
    return cv2.resize(np.clip(m, 0, 1).astype(np.float32), (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_LINEAR)


@mbn.co_ho
def _vision_nguoi(bgr):
    """Tách người độ chính xác cao của Apple Vision (VNGeneratePersonSegmentationRequest, mức 'accurate').
    Rất chi tiết (sợi tóc, khe chân) nhưng chỉ tốt khi người chiếm phần lớn khung -> gọi theo từng ô."""
    import Quartz
    import Vision
    from Foundation import NSData
    ok, b = cv2.imencode(".png", bgr)
    h = Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(b.tobytes(), len(b)), None)
    r = Vision.VNGeneratePersonSegmentationRequest.alloc().initWithCompletionHandler_(None)
    r.setQualityLevel_(0)                                    # VNGeneratePersonSegmentationRequestQualityLevelAccurate
    ok, _ = h.performRequests_error_([r], None)
    if not ok or not r.results():
        return np.zeros(bgr.shape[:2], np.float32)
    pb = r.results()[0].pixelBuffer()
    Quartz.CVPixelBufferLockBaseAddress(pb, 1)
    try:
        w, hh = Quartz.CVPixelBufferGetWidth(pb), Quartz.CVPixelBufferGetHeight(pb)
        bpr = Quartz.CVPixelBufferGetBytesPerRow(pb)
        a = np.frombuffer(Quartz.CVPixelBufferGetBaseAddress(pb).as_buffer(bpr * hh), np.uint8).reshape(hh, bpr)[:, :w].copy()
    finally:
        Quartz.CVPixelBufferUnlockBaseAddress(pb, 1)
    return cv2.resize(a.astype(np.float32) / 255.0, (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_LINEAR)


CANH_LAM = 3000               # cạnh dài ảnh làm việc cho mặt nạ chi tiết
CANH_O = 1536                 # cạnh dài mỗi ô đưa vào Vision
_CHI_TIET = OrderedDict()


def nguoi_chi_tiet(img, mats=None):
    """Mặt nạ cả nhóm người chi tiết (0..1, cạnh dài ≤ 3000 px) hoặc None nếu không có Vision.
    1) tiền cảnh (toàn ảnh) -> khung chứa người; 2) tách người 'accurate' theo từng ô chồng nhau (ô vuông theo
    chiều cao nhóm người, mỗi ô vài người) -> viền tóc / khe chân chi tiết; 3) chặn vùng lem ngoài tiền cảnh,
    lấp phần thiếu bằng lõi tiền cảnh.
    mats (toạ độ của img): "tách chủ thể" của Vision đôi khi chỉ chọn 1 vật nổi bật (vd chiếc váy cưới) -> vùng tìm
    người lấy thêm theo vị trí từng khuôn mặt (đầu tới chân), không bỏ sót người."""
    fg0 = tien_canh(img)
    if fg0 is None:
        return None
    k = (van_tay(img), len(mats or []))
    with _KHOA:
        if k in _CHI_TIET:
            _CHI_TIET.move_to_end(k)
            return _CHI_TIET[k]
    s = min(1.0, CANH_LAM / max(img.shape[:2]))
    lam = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img
    H, W = lam.shape[:2]
    fg = cv2.resize(fg0, (W, H), interpolation=cv2.INTER_LINEAR)
    vung = (fg > 0.4).astype(np.uint8)
    for f in mats or []:                     # vùng có người theo khuôn mặt: đầu -> chân, rộng ~4 lần mặt
        x, y, w, h = [v * s for v in f["box"]]
        cv2.rectangle(vung, (int(x - 1.6 * w), int(y - 0.7 * h)), (int(x + 2.6 * w), int(min(H - 1, y + 9.5 * h))), 1, -1)
    ys, xs = np.nonzero(vung)
    if len(xs) == 0:
        kq = fg
    else:
        px, py = int((xs.max() - xs.min()) * 0.03) + 8, int((ys.max() - ys.min()) * 0.04) + 8
        x0, x1 = max(0, xs.min() - px), min(W, xs.max() + px)
        y0, y1 = max(0, ys.min() - py), min(H, ys.max() + py)
        tw = int(min(x1 - x0, max(y1 - y0, 160)))
        buoc = max(1, int(tw * 0.55))
        ct = np.zeros((H, W), np.float32)
        try:
            xa = x0
            while True:
                xa = min(xa, x1 - tw)
                o = lam[y0:y1, xa:xa + tw]
                so = min(1.0, CANH_O / max(o.shape[:2]))
                m = _vision_nguoi(cv2.resize(o, None, fx=so, fy=so, interpolation=cv2.INTER_AREA) if so < 1 else o)
                m = cv2.resize(m, (o.shape[1], o.shape[0]), interpolation=cv2.INTER_LINEAR)
                ct[y0:y1, xa:xa + tw] = np.maximum(ct[y0:y1, xa:xa + tw], m)
                if xa + tw >= x1:
                    break
                xa += buoc
        except Exception as e:
            _LOI["vision_nguoi"] = str(e)
            ct = fg
        d = max(3, int(max(H, W) * 0.012))
        chan = cv2.GaussianBlur(cv2.dilate(((fg > 0.25) | (vung > 0)).astype(np.uint8), np.ones((d, d), np.uint8)).astype(np.float32), (0, 0), d / 3)
        loi = cv2.erode((fg > 0.6).astype(np.uint8), np.ones((d, d), np.uint8)).astype(np.float32)
        loi = cv2.GaussianBlur(loi, (0, 0), d / 2)
        kq = np.clip(np.maximum(ct * chan, loi), 0, 1).astype(np.float32)
    with _KHOA:
        _CHI_TIET[k] = kq
        while len(_CHI_TIET) > 12:
            _CHI_TIET.popitem(last=False)
    return kq


def _doc_pb(pb):
    import Quartz
    Quartz.CVPixelBufferLockBaseAddress(pb, 1)
    try:
        w, hh = Quartz.CVPixelBufferGetWidth(pb), Quartz.CVPixelBufferGetHeight(pb)
        bpr = Quartz.CVPixelBufferGetBytesPerRow(pb)
        return np.frombuffer(Quartz.CVPixelBufferGetBaseAddress(pb).as_buffer(bpr * hh), np.uint8).reshape(hh, bpr)[:, :w].copy()
    finally:
        Quartz.CVPixelBufferUnlockBaseAddress(pb, 1)


@mbn.co_ho
def _vision_tung_nguoi(bgr):
    """Nhãn từng người (0 = nền, 1..4) của Apple Vision (VNGeneratePersonInstanceMaskRequest, tối đa 4 người
    mỗi lần) ở cỡ ảnh vào."""
    import Vision
    from Foundation import NSData
    ok, b = cv2.imencode(".png", bgr)
    h = Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(b.tobytes(), len(b)), None)
    r = Vision.VNGeneratePersonInstanceMaskRequest.alloc().initWithCompletionHandler_(None)
    ok, _ = h.performRequests_error_([r], None)
    if not ok or not r.results():
        return np.zeros(bgr.shape[:2], np.uint8)
    a = _doc_pb(r.results()[0].instanceMask())
    return cv2.resize(a, (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_NEAREST)


def phieu_tung_nguoi(anh, mats, W, H):
    """Với mỗi khuôn mặt: cắt vùng quanh người đó (rộng ~7 lần mặt, cao tới chân), hỏi Vision tách từng người,
    lấy đúng người có khuôn mặt ở giữa -> ma trận 'phiếu' (số người, H, W) uint8."""
    g = cv2.resize(anh, (W, H), interpolation=cv2.INTER_AREA) if anh.shape[:2] != (H, W) else anh
    phieu = np.zeros((len(mats), H, W), np.uint8)
    for i, f in enumerate(mats):
        x, y, w, h = f["box"]
        cx, cy = x + w / 2, y + h / 2
        x0, x1 = int(max(0, cx - 3.5 * w)), int(min(W, cx + 3.5 * w))
        y0, y1 = int(max(0, y - 0.8 * h)), int(min(H, y + 10 * h))
        if x1 - x0 < 16 or y1 - y0 < 16:
            continue
        o = g[y0:y1, x0:x1]
        so = min(1.0, 1024 / max(o.shape[:2]))
        try:
            nh = _vision_tung_nguoi(cv2.resize(o, None, fx=so, fy=so, interpolation=cv2.INTER_AREA) if so < 1 else o)
        except Exception as e:
            _LOI["vision_tung_nguoi"] = str(e)
            return None
        nh = cv2.resize(nh, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
        mx0, my0 = int(x - x0 + w * 0.25), int(y - y0 + h * 0.25)
        vung = nh[my0:my0 + max(1, int(h * 0.5)), mx0:mx0 + max(1, int(w * 0.5))]
        vung = vung[vung > 0]
        if vung.size == 0:
            continue
        lb = np.bincount(vung).argmax()
        phieu[i, y0:y1, x0:x1] = (nh == lb)
    return phieu


def tien_canh(img):
    """Mặt nạ tiền cảnh (người + vật cầm trên tay) của ảnh, 0..1, ≤ 1600 px; None nếu máy không có Vision."""
    if _LOI["vision"]:
        return None
    k = van_tay(img)
    with _KHOA:
        if k in _TIEN_CANH:
            _TIEN_CANH.move_to_end(k)
            return _TIEN_CANH[k]
        s = min(1.0, CANH_VISION / max(img.shape[:2]))
        nho = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img
        try:
            m = _vision_tien_canh(nho)
        except Exception as e:      # macOS < 14 hoặc thiếu pyobjc-Vision
            _LOI["vision"] = f"Không dùng được Apple Vision: {e}"
            return None
        _TIEN_CANH[k] = m
        while len(_TIEN_CANH) > 20:
            _TIEN_CANH.popitem(last=False)
        return m


def lam_sac_vien(mn, anh, ban_kinh=None):
    """Guided filter: mặt nạ thô -> viền bám theo mép thật của ảnh (tóc, vai, váy)."""
    H, W = mn.shape[:2]
    r = ban_kinh or max(2, int(round(max(H, W) * 0.005)))
    g = cv2.resize(anh, (W, H), interpolation=cv2.INTER_AREA) if anh.shape[:2] != (H, W) else anh
    try:
        out = cv2.ximgproc.guidedFilter(g, mn.astype(np.float32), r, 1e-4 * 255 * 255)
    except Exception:
        return mn
    # kéo về 0 / 1 rõ hơn ở vùng chắc chắn, giữ chuyển tiếp mềm ở sợi tóc
    return np.clip((out - 0.08) / 0.84, 0, 1).astype(np.float32)


_NHAN = OrderedDict()          # (vân tay, số người) -> nhãn từng người (tính một lần, đổi cỡ cho các lần sau)


def _chia_tung_nguoi(anh, mats, ghep_mat_na, nhom, W, H):
    """Nhãn từng người trong vùng người (watershed). Hạt giống: phần Vision gán chắc chắn cho đúng MỘT người
    (tách từng người quanh mỗi khuôn mặt) + khuôn mặt; không có Vision từng người thì dùng phân vùng của lõi."""
    mk = np.zeros((H, W), np.int32)
    mk[nhom < 0.1] = 1                                             # nền
    phieu = phieu_tung_nguoi(anh, mats, W, H)
    if phieu is not None and phieu.any():
        dem = phieu.sum(axis=0)
        k5 = np.ones((5, 5), np.uint8)
        for i in range(len(mats)):
            loi = cv2.erode(((phieu[i] > 0) & (dem == 1)).astype(np.uint8), k5) > 0
            mk[loi & (nhom > 0.5)] = i + 2
    else:
        dem = np.zeros((H, W), np.uint8)
        rieng = []
        for f in mats:
            r = np.zeros((H, W), np.float32)
            for khoa in ("seg", "seg_than"):
                r = np.maximum(r, ghep_mat_na([f], khoa, (1, 2, 3, 4, 5), W, H))
            r = r > 0.5
            dem += r
            rieng.append(r)
        for i, r in enumerate(rieng):
            loi = cv2.erode((r & (dem == 1)).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
            mk[loi & (nhom > 0.5)] = i + 2
    for i, f in enumerate(mats):                                   # mặt luôn là của đúng người đó
        x, y, w, h = [int(v) for v in f["box"]]
        mk[max(0, y + h // 6):max(0, y + h - h // 6), max(0, x + w // 4):max(0, x + w - w // 4)] = i + 2
    g = cv2.resize(anh, (W, H), interpolation=cv2.INTER_AREA) if anh.shape[:2] != (H, W) else anh
    cv2.watershed(np.ascontiguousarray(g), mk)
    return np.where(mk >= 2, mk - 2, -1).astype(np.int32)


def nguoi(anh, mats, ghep_mat_na, W, H):
    """(mặt nạ cả nhóm người 0..1, nhãn từng người int32 -1 = nền) ở cỡ W×H, hoặc None nếu không có Vision.
    ghep_mat_na(ds_mat, khoa, loai, W, H) = hàm ghép phân vùng của lõi."""
    sa = anh.shape[1] / float(W)
    fg = nguoi_chi_tiet(anh, [dict(f, box=tuple(v * sa for v in f["box"])) for f in mats])
    if fg is None:
        return None
    k = (van_tay(anh), W, H, len(mats))
    with _KHOA:
        if k in _NGUOI:
            _NGUOI.move_to_end(k)
            return _NGUOI[k]
    fg = cv2.resize(fg, (W, H), interpolation=cv2.INTER_AREA if W < fg.shape[1] else cv2.INTER_LINEAR)
    # chỉ giữ tiền cảnh có người: vùng liền nhau chứa khuôn mặt / phân vùng người của lõi
    hat = np.zeros((H, W), np.float32)
    for khoa in ("seg", "seg_than"):
        hat = np.maximum(hat, ghep_mat_na(mats, khoa, (1, 2, 3, 4, 5), W, H))
    if mats:
        so, nhan = cv2.connectedComponents((fg > 0.5).astype(np.uint8))
        giu = set(np.unique(nhan[hat > 0.5])) - {0}
        for f in mats:
            x, y, w, h = f["box"]
            cx, cy = int(min(W - 1, max(0, x + w / 2))), int(min(H - 1, max(0, y + h / 2)))
            if nhan[cy, cx]:
                giu.add(int(nhan[cy, cx]))
        if giu and len(giu) < so - 1:
            fg = fg * np.isin(nhan, list(giu))
    nhom = fg
    nhan = np.full((H, W), -1, np.int32)
    if mats:
        kn = (van_tay(anh), len(mats))
        with _KHOA:
            cu = _NHAN.get(kn)
        if cu is None:
            cu = _chia_tung_nguoi(anh, mats, ghep_mat_na, nhom, W, H)
            with _KHOA:
                _NHAN[kn] = cu
                while len(_NHAN) > 12:
                    _NHAN.popitem(last=False)
        nhan = cu if cu.shape == (H, W) else cv2.resize(cu, (W, H), interpolation=cv2.INTER_NEAREST)
        nhan = np.where(nhom < 0.1, -1, nhan).astype(np.int32)
    kq = (nhom, nhan)
    with _KHOA:
        _NGUOI[k] = kq
        while len(_NGUOI) > 12:
            _NGUOI.popitem(last=False)
    return kq


# ===================== PHÂN VÙNG KHUÔN MẶT CHI TIẾT (19 vùng) =====================
# Mô hình BiSeNet face-parsing (resnet18, bản ONNX của github.com/yakhyo/face-parsing, mã nguồn MIT; trọng số huấn
# luyện trên CelebAMask-HQ). Chạy CPU ~0,1 s một mặt. Kết quả f["fp"] = (x0, y0, x1, y1, nhãn 512x512) cùng dạng
# f["seg"] của lõi -> doi_ty_le đổi cỡ được và ca._mat_na_phan_vung lấy được mặt nạ từng lớp.
TEP_VUNG_MAT = "face_parsing_resnet18.onnx"
DA = (1, 10)              # da mặt, mũi
DA_CO = (1, 10, 14)       # + cổ
MAY = (2, 3)
MAT = (4, 5)
KINH = (6,)
MIENG = (11,)             # khoang miệng (răng, lưỡi)
MOI = (12, 13)
TOC = (17,)
_FP = {"sess": None, "loi": ""}
_FP_KHOA = threading.Lock()
_FP_MEAN = np.float32([0.485, 0.456, 0.406])
_FP_STD = np.float32([0.229, 0.224, 0.225])
CANH_MAT_NHO = 60         # mặt nhỏ hơn (px, ảnh phân tích ~2900) thì bỏ qua: quá ít điểm ảnh để tách vùng chi tiết,
                          # dùng mặt nạ theo điểm mốc (ảnh nhóm 29 người S52 P1410817: mở nhanh hơn ~3 giây)


def _duong_vung_mat():
    import os
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), TEP_VUNG_MAT)


def co_vung_mat():
    import os
    d = _duong_vung_mat()
    return os.path.isfile(d) and os.path.getsize(d) > 10_000_000


def _bo_vung_mat():
    with _FP_KHOA:
        if _FP["sess"] is None and not _FP["loi"]:
            if not co_vung_mat():
                _FP["loi"] = "chưa có mô hình " + TEP_VUNG_MAT
            else:
                try:
                    import onnxruntime as ort
                    _FP["sess"] = ort.InferenceSession(_duong_vung_mat(), providers=["CPUExecutionProvider"])
                except Exception as e:
                    _FP["loi"] = f"{type(e).__name__}: {e}"
        return _FP["sess"]


def khung_vung_mat(box, W, H):
    """Ô vuông quanh khuôn mặt (1,9 lần cạnh khung mặt, nhích lên một chút để lấy cả tóc và cằm)."""
    x, y, w, h = box
    c = 1.9 * max(w, h)
    cx, cy = x + w / 2, y + h / 2 - 0.05 * h
    return (int(max(0, cx - c / 2)), int(max(0, cy - c / 2)), int(min(W, cx + c / 2)), int(min(H, cy + c / 2)))


def phan_vung_mat_chi_tiet(img, mats):
    """Gắn f["fp"] cho từng khuôn mặt đủ lớn. Không có mô hình -> giữ nguyên mats (phần mềm dùng mặt nạ cũ)."""
    sess = _bo_vung_mat() if mats else None
    if sess is None:
        return mats
    H, W = img.shape[:2]
    ten = sess.get_inputs()[0].name
    for f in mats:
        try:
            if max(f["box"][2], f["box"][3]) < CANH_MAT_NHO:
                continue
            x0, y0, x1, y1 = khung_vung_mat(f["box"], W, H)
            if x1 - x0 < 16 or y1 - y0 < 16:
                continue
            o = cv2.resize(cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2RGB), (512, 512), interpolation=cv2.INTER_LINEAR)
            x = ((o.astype(np.float32) / 255 - _FP_MEAN) / _FP_STD).transpose(2, 0, 1)[None]
            nhan = sess.run(None, {ten: np.ascontiguousarray(x)})[0][0].argmax(0).astype(np.uint8)
            f["fp"] = (x0, y0, x1, y1, nhan)
        except Exception as e:
            print("Lỗi phân vùng khuôn mặt chi tiết:", e)
    return mats
