#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mac_bo_nho.py – trả bộ nhớ cho macOS. Luồng Python không có "autorelease pool": mỗi lần gọi Vision / Trợ năng / CoreGraphics
ở luồng nền để lại đối tượng không bao giờ được giải phóng (đo 03/12: Loop phình 14 GB sau 1 giờ học trên máy 16 GB).
"""
import functools

try:
    import objc
except Exception:                                  # noqa: BLE001
    objc = None


def co_ho(f):
    """Bọc hàm gọi macOS: xong hàm là giải phóng đối tượng tạm."""
    if objc is None:
        return f

    @functools.wraps(f)
    def g(*a, **k):
        with objc.autorelease_pool():
            return f(*a, **k)
    return g


def sua_vision():
    """Vision trả mặt nạ tiền cảnh ĐÃ giữ (+1) nhưng pyobjc không biết -> rò 6–7 MB mỗi lần. Khai báo lại cho đúng."""
    if objc is None or getattr(sua_vision, "xong", False):
        return
    sua_vision.xong = True
    for ten in (b"generateScaledMaskForImageForInstances:fromRequestHandler:error:",
                b"generateMaskForInstances:error:"):
        try:
            objc.registerMetaDataForSelector(b"VNInstanceMaskObservation", ten, {
                "retval": {"type": b"^{__CVBuffer=}", "already_cfretained": True},
                "arguments": {(4 if ten.count(b":") == 3 else 3): {"type": b"^@", "type_modifier": b"o", "null_accepted": True}}})
        except Exception:                          # noqa: BLE001
            pass
