#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
da_moi_mh.py – MÔ HÌNH DA NHỎ của Loop Retouch (học từ ảnh Evoto xuất: mau_da/hoc_cnn_da.py).
Chỉ lo VÂN / MỤN / NẾP NHĂN: nhận một vùng mặt đã chuẩn hoá về bề rộng mặt FW điểm ảnh, trả phần chi tiết cần cộng
(L*, a*, b*) – tông da (sáng, đều màu) do quy luật trong da_moi.py. Mạng U nhỏ (~0,5 triệu tham số), chạy CPU / GPU
Apple. Không có tệp trọng số / torch -> trả None, da_moi chỉ dùng quy luật.
"""
import hashlib
import os
import sys
import threading
from collections import OrderedDict

import cv2
import numpy as np

FW = 512                                   # bề rộng mặt chuẩn khi học & khi chạy
TAN_THAP = FW / 10                         # bỏ tầng thấp hơn ~fw/10 (tông, khối lớn)
TEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "da_moi_mh.pt")
_MH = {"m": None, "dev": None, "loi": ""}
_KHOA = threading.Lock()
MPS_TRAN = 1536 << 20                     # bộ đệm GPU của torch vượt mức này thì trả lại máy (đo: 4–5 GB nếu để mặc)


def cao_tan(x):
    """Phần chi tiết (bỏ tầng thấp) – cùng cách cho dữ liệu học và lúc chạy."""
    return x - cv2.GaussianBlur(x, (0, 0), TAN_THAP / 2)


def vao(bgr, da):
    """bgr uint8 (đã chuẩn hoá cỡ), da: mặt nạ da 0/1 -> (đầu vào 4×H×W, lab float)."""
    lab = cv2.cvtColor(bgr.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    x = np.stack([(lab[..., 0] - 60) / 20, lab[..., 1] / 20, lab[..., 2] / 20, da.astype(np.float32)], 0)
    return x.astype(np.float32), lab


try:
    import torch
    import torch.nn as nn

    class _Khoi(nn.Module):
        def __init__(self, a, b):
            super().__init__()
            self.f = nn.Sequential(nn.Conv2d(a, b, 3, padding=1), nn.GELU(), nn.Conv2d(b, b, 3, padding=1), nn.GELU())

        def forward(self, x):
            return self.f(x)

    class MoHinh(nn.Module):
        def __init__(self, c=24):
            super().__init__()
            self.d1, self.d2, self.d3 = _Khoi(4, c), _Khoi(c, 2 * c), _Khoi(2 * c, 4 * c)
            self.u2, self.u1 = _Khoi(6 * c, 2 * c), _Khoi(3 * c, c)
            self.ra = nn.Conv2d(c, 3, 1)
            self.p = nn.AvgPool2d(2)

        def forward(self, x):
            a = self.d1(x)
            b = self.d2(self.p(a))
            c = self.d3(self.p(b))
            u = nn.functional.interpolate(c, size=b.shape[-2:], mode="bilinear", align_corners=False)
            u = self.u2(torch.cat([u, b], 1))
            u = nn.functional.interpolate(u, size=a.shape[-2:], mode="bilinear", align_corners=False)
            u = self.u1(torch.cat([u, a], 1))
            return self.ra(u) * x[:, 3:4]          # chỉ trong da
except Exception:                                  # noqa: BLE001
    torch = None


def _nap():
    with _KHOA:                                    # nhiều luồng (học nền + xem + xuất) không nạp chồng nhau
        return _nap_trong()


def _nap_trong():
    if _MH["m"] is None and not _MH["loi"]:
        try:
            if torch is None or not os.path.isfile(TEP):
                raise RuntimeError("thiếu torch hoặc " + os.path.basename(TEP))
            m = MoHinh()
            m.load_state_dict(torch.load(TEP, map_location="cpu"))
            m.eval()
            for t in m.parameters():               # không cần đạo hàm -> khỏi dùng torch.no_grad (torch còn đang nạp ở
                t.requires_grad_(False)            # luồng khác thì no_grad báo TypeError set_grad_enabled)
            _MH["m"] = m
        except Exception as e:                     # noqa: BLE001
            _MH["loi"] = str(e)
    return _MH["m"]


_DEM = OrderedDict()                       # kết quả gần nhất theo đúng ảnh vào: kéo thanh ở bước SAU bước da khỏi chạy lại


def _chay(m, x):
    """Chạy mạng trên GPU Apple (đo M1 Pro: 0,06 s thay vì 1–7 s CPU mỗi mặt, lệch 5e-6); GPU lỗi -> CPU."""
    if _MH["dev"] is None:
        _MH["dev"] = "cpu"
        try:
            if torch.backends.mps.is_available() and not os.environ.get("LOOP_DA_CPU"):
                g = MoHinh()
                g.load_state_dict(m.state_dict())
                g.eval().to("mps")
                for t in g.parameters():
                    t.requires_grad_(False)
                _MH["gpu"], _MH["dev"] = g, "mps"
        except Exception as e:                     # noqa: BLE001
            print("Da mới: không dùng được GPU –", e, file=sys.stderr)
        if _MH["dev"] == "cpu":
            m.to(memory_format=torch.channels_last)
    t = torch.from_numpy(x)[None]
    if _MH["dev"] == "mps":
        try:
            y = _MH["gpu"](t.to("mps")).detach().cpu().numpy()[0]
            if torch.mps.driver_allocated_memory() > MPS_TRAN:     # [PHN-04] mỗi cỡ mặt một bộ đệm riêng, torch không tự trả
                torch.mps.empty_cache()
            if np.isfinite(y).all():
                return y
            raise RuntimeError("kết quả không hữu hạn")
        except Exception as e:                     # noqa: BLE001
            _MH["loi_gpu"] = _MH.get("loi_gpu", 0) + 1
            print("Da mới: GPU lỗi, chạy CPU –", e, file=sys.stderr)
            if _MH["loi_gpu"] >= 3:
                _MH["dev"], _MH["gpu"] = "cpu", None
                m.to(memory_format=torch.channels_last)
    return m(t.contiguous(memory_format=torch.channels_last)).detach().numpy()[0]


def du_doan(bgr, da):
    """bgr uint8 vùng mặt ĐÃ chuẩn hoá về bề rộng mặt FW; da: mặt nạ 0/1. Trả phần cộng thêm (H×W×3, L*a*b*) hoặc None."""
    m = _nap()
    if m is None:
        return None
    dau = hashlib.sha1(np.ascontiguousarray(bgr).tobytes() + np.ascontiguousarray(da).tobytes()
                       + repr(bgr.shape).encode()).digest()
    with _KHOA:
        if dau in _DEM:
            _DEM.move_to_end(dau)
            return _DEM[dau].astype(np.float32)
    x, _ = vao(bgr, da)
    H, W = x.shape[1:]
    ph, pw = (-H) % 4, (-W) % 4
    x = np.pad(x, ((0, 0), (0, ph), (0, pw)), mode="reflect")
    with _KHOA:
        y = _chay(m, x)
    y = y[:, :H, :W].transpose(1, 2, 0).astype(np.float16)     # lần đầu và lần lấy từ bộ đệm cho kết quả y hệt
    with _KHOA:
        _DEM[dau] = y                              # ~5 MB/mặt
        while len(_DEM) > 12:
            _DEM.popitem(last=False)
    return y.astype(np.float32)
