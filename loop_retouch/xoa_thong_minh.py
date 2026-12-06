#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
xoa_thong_minh.py – công cụ XOÁ / PHỤC HỒI THÔNG MINH của Loop Retouch (giống Remove / Spot Healing của Photoshop).

Người dùng tô cọ lên vật cần xoá (dây điện, người lọt khung, vết bẩn, mụn…). Mỗi lần dựng ảnh:
  - các nét cọ (toạ độ 0..1 theo ảnh) -> mặt nạ ở đúng độ phân giải đang dựng;
  - từng vùng liền nhau được cắt kèm phần xung quanh, lấp bằng LaMa (mô hình AI lấp ảnh, Apache-2.0, chạy trên
    GPU Apple qua torch MPS) – vùng mảnh / nhỏ dùng OpenCV Telea (nhanh, đủ tốt);
  - trộn lại với viền mềm; ngoài vùng tô ảnh giữ nguyên tuyệt đối.
Xoá chạy TRƯỚC mọi bước chỉnh màu / da, nên các chỉnh sửa khác áp đều lên vùng đã lấp.
Kết quả được nhớ (theo ảnh + nét cọ) nên kéo thanh trượt khác không phải lấp lại.
Không có torch hoặc mô hình -> tự dùng OpenCV.
"""
import hashlib
import json
import os
import threading
from collections import OrderedDict

import cv2
import numpy as np

THU_MUC = os.path.dirname(os.path.abspath(__file__))
TEP_LAMA = os.path.join(THU_MUC, "big-lama.pt")
CANH_LAMA = 1024
_KHOA = threading.Lock()
_MH = {"net": None, "dev": None, "loi": ""}
_DEM = OrderedDict()


def lam_sach(ds):
    """Nét cọ xoá từ giao diện / phiên chỉnh -> danh sách hợp lệ."""
    kq = []
    for n in (ds if isinstance(ds, list) else [])[:300]:
        if not isinstance(n, dict):
            continue
        d = [[float(min(2, max(-1, a))), float(min(2, max(-1, b)))] for a, b in (n.get("d") or [])[:3000]
             if isinstance(a, (int, float)) and isinstance(b, (int, float))]
        try:
            r = float(n.get("r", 0.01))
        except (TypeError, ValueError):
            r = 0.01
        if d:
            k = {"d": d, "r": min(0.3, max(0.0005, r))}
            v = [q for q in ([[float(min(2, max(-1, a))), float(min(2, max(-1, b)))] for a, b in c[:3000]]
                             for c in (n.get("v") or [])[:40]) if len(q) >= 3]
            if v:                                  # [XOA-01] nét do máy nhớ vật: đa giác (có thể có lỗ chừa người)
                k["v"] = v
                if n.get("nho"):
                    k["nho"] = str(n["nho"])[:80]
            kq.append(k)
    return kq


def co_lama():
    if not os.path.isfile(TEP_LAMA) or os.path.getsize(TEP_LAMA) < 100_000_000:
        _MH["loi"] = "Chưa có mô hình big-lama.pt trong thư mục phần mềm"
        return False
    try:
        import torch  # noqa: F401
    except Exception:
        _MH["loi"] = "Chưa cài torch trong môi trường của Loop Retouch"
        return False
    return True


def _nap():
    import torch
    if _MH["net"] is None:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            net = torch.jit.load(TEP_LAMA, map_location="cpu")
        net.eval()
        dev = "cpu"
        if torch.backends.mps.is_available():
            try:
                net, dev = net.to("mps"), "mps"
            except Exception:
                pass
        _MH.update(net=net, dev=dev)
    return _MH["net"], _MH["dev"]


def _lama(rgb, m):
    """rgb float 0..1 (h, w, 3), m {0,1} (h, w); h, w bội số của 8."""
    import torch
    net, dev = _nap()
    ti = torch.from_numpy(np.ascontiguousarray(rgb.transpose(2, 0, 1)))[None].float()
    tm = torch.from_numpy(np.ascontiguousarray(m[None, None])).float()
    try:
        with torch.no_grad():
            o = net(ti.to(dev), tm.to(dev))
    except Exception:
        if dev == "cpu":
            raise
        _MH.update(net=net.to("cpu"), dev="cpu")
        with torch.no_grad():
            o = _MH["net"](ti, tm)
    return np.clip(o[0].permute(1, 2, 0).float().cpu().numpy(), 0, 1).astype(np.float32)


def _telea(bgr, m8, r):
    return cv2.inpaint(bgr, m8, max(2.0, r), cv2.INPAINT_TELEA)


def mat_na(net, W, H):
    m = np.zeros((H, W), np.uint8)
    canh = max(W, H)
    for n in net:
        if n.get("v"):                             # [XOA-01]
            t = np.zeros_like(m)
            cv2.fillPoly(t, [np.int32(np.round(np.float64(q) * (W, H))) for q in n["v"]], 255)
            m |= t
            continue
        r = max(1, int(round(n["r"] * canh)))
        pts = [(int(round(x * W)), int(round(y * H))) for x, y in n["d"]]
        for a, b in zip(pts, pts[1:] or pts):
            cv2.line(m, a, b, 255, thickness=2 * r, lineType=cv2.LINE_8)
        for a in pts[:1] + pts[-1:]:
            cv2.circle(m, a, r, 255, -1)
    return m


def _lap_vung(out, m8, dung_lama):
    """Lấp một vùng (m8 cỡ cả ảnh, chỉ chứa vùng này)."""
    H, W = m8.shape
    ys, xs = np.nonzero(m8)
    by0, by1, bx0, bx1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    pad = int(max(32, 0.7 * max(by1 - by0, bx1 - bx0), 0.02 * max(H, W)))
    y0, y1, x0, x1 = max(0, by0 - pad), min(H, by1 + pad), max(0, bx0 - pad), min(W, bx1 + pad)
    crop, cm = out[y0:y1, x0:x1], m8[y0:y1, x0:x1]
    cm = cv2.dilate(cm, np.ones((5, 5), np.uint8))                 # ăn thêm viền để không còn bóng vật
    dist = cv2.distanceTransform((cm > 0).astype(np.uint8), cv2.DIST_L2, 3)
    day = float(np.percentile(dist[cm > 0], 90)) if (cm > 0).any() else 0
    if dung_lama and day >= 0.003 * max(H, W) + 2:
        h, w = crop.shape[:2]
        s = min(1.0, CANH_LAMA / max(h, w))
        sw, sh = max(8, int(round(w * s / 8)) * 8), max(8, int(round(h * s / 8)) * 8)
        rgb = cv2.resize(crop, (sw, sh), interpolation=cv2.INTER_AREA)[..., ::-1].astype(np.float32) / 255
        mm = (cv2.resize(cm, (sw, sh), interpolation=cv2.INTER_NEAREST) > 0).astype(np.float32)
        with _KHOA:
            lp = _lama(rgb, mm)
        lap = cv2.resize((lp[..., ::-1] * 255 + 0.5).astype(np.uint8), (w, h), interpolation=cv2.INTER_CUBIC)
        # giữ hạt / chi tiết nhỏ của ảnh gốc quanh vùng lấp khi phải phóng kết quả lên
        if s < 0.8:
            mo = cv2.GaussianBlur(crop, (0, 0), 1.2 / s)
            hat = crop.astype(np.int16) - mo.astype(np.int16)
            hat_tb = cv2.inpaint(np.clip(hat + 128, 0, 255).astype(np.uint8), cm, 3, cv2.INPAINT_TELEA).astype(np.int16) - 128
            lap = np.clip(lap.astype(np.int16) + (hat_tb * 0.6).astype(np.int16), 0, 255).astype(np.uint8)
    else:
        lap = _telea(crop, cm, max(3.0, day * 1.5))
    a = cv2.GaussianBlur((cm > 0).astype(np.float32), (0, 0), max(1.0, 0.0015 * max(H, W)))
    a = np.maximum(a, (cm > 0).astype(np.float32))[..., None]
    out[y0:y1, x0:x1] = (crop.astype(np.float32) * (1 - a) + lap.astype(np.float32) * a + 0.5).astype(np.uint8)


def ap_xoa(img, net):
    """Ảnh BGR uint8 + nét cọ xoá -> ảnh đã lấp (ảnh mới; ảnh vào không bị sửa)."""
    if not net:
        return img
    H, W = img.shape[:2]
    nho = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (24, 24), interpolation=cv2.INTER_AREA)
    k = hashlib.sha1(nho.tobytes() + json.dumps(net).encode() + f"{W}x{H}".encode()).hexdigest()
    with _KHOA:
        if k in _DEM:
            _DEM.move_to_end(k)
            return _DEM[k].copy()
    m = mat_na(net, W, H)
    out = img.copy()
    dung = co_lama()
    so, nhan = cv2.connectedComponents((m > 0).astype(np.uint8))
    for i in range(1, so):
        try:
            _lap_vung(out, np.where(nhan == i, 255, 0).astype(np.uint8), dung)
        except Exception as e:            # LaMa lỗi -> lấp bằng OpenCV, không làm hỏng lần dựng
            _MH["loi"] = str(e)
            _lap_vung(out, np.where(nhan == i, 255, 0).astype(np.uint8), False)
    with _KHOA:
        _DEM[k] = out
        while len(_DEM) > 8:
            _DEM.popitem(last=False)
    return out.copy()
