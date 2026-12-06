#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lut_min.py – bảng màu học bị GÃY ở tông da (da tối dần mà bảng lại sáng lên rồi rơi thẳng) -> vệt răng cưa, mảng bệch
trên má / hàm. [EVO-07] P1076421: L vào 152 -> 132 mà ra 183 -> 146; tắt chân dung, da mới, bản đồ vùng vẫn còn vệt.
Cách sửa lúc dựng, KHÔNG học lại: làm mượt riêng các ô gãy (S), giữ lại phần chênh O − S ở dạng trải theo sáng tối của ảnh
gốc (guided filter) -> mảng lớn y như cũ (bản đồ chân dung / vùng học trên bảng cũ vẫn đúng), chỉ mất vệt gãy."""
import cv2
import numpy as np

_NHO = {}


def _lab(x):
    return cv2.cvtColor(np.clip(x, 0, 1).astype(np.float32).reshape(1, -1, 3), cv2.COLOR_RGB2LAB).reshape(x.shape)


def o_gay(lut, dung=2.2):
    """0..1 từng ô: dốc sáng ra / vào theo hướng sáng dần > 'dung' lần, hoặc đảo sáng; chỉ trong tông da."""
    N = lut.shape[0]
    g = np.linspace(0, 1, N, dtype=np.float32)
    vao = _lab(np.stack(np.meshgrid(g, g, g, indexing="ij"), -1))
    Li, Lo = vao[..., 0], _lab(lut)[..., 0]
    s = (Lo[1:, 1:, 1:] - Lo[:-1, :-1, :-1]) / np.maximum(Li[1:, 1:, 1:] - Li[:-1, :-1, :-1], 0.5)
    v = np.maximum(np.clip(s - dung, 0, 1), np.clip((0.15 - s) / 0.4, 0, 1)).astype(np.float32)
    d = np.zeros((N, N, N), np.float32)
    d[1:, 1:, 1:] = v
    d[:-1, :-1, :-1] = np.maximum(d[:-1, :-1, :-1], v)
    h, c = np.degrees(np.arctan2(vao[..., 2], vao[..., 1])), np.hypot(vao[..., 1], vao[..., 2])
    return d * ((Li > 30) & (Li < 85) & (c > 6) & (c < 48) & (h > -40) & (h < 85))


def bang_min(lut, mo3):
    """Bảng đã mịn ô gãy; None nếu bảng không gãy đáng kể."""
    x = o_gay(lut)
    if (x > 0.5).sum() < 4:
        return None
    N = lut.shape[0]
    y = x.copy()
    for ax in range(3):
        p = np.pad(y, [(1, 1) if k == ax else (0, 0) for k in range(3)], mode="edge")
        c = lambda a, b: p[tuple(slice(a, b) if k == ax else slice(None) for k in range(3))]
        y = np.maximum(np.maximum(c(0, N), c(1, N + 1)), c(2, N + 2))
    w = np.clip(mo3(y, 1.2) * 1.3, 0, 1)[..., None]
    g = np.linspace(0, 1, N, dtype=np.float32)
    I = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1)
    D = lut - I
    return (I + D * (1 - w) + mo3(D, 2.0) * w).astype(np.float32)


def _trai(G, D, r, eps):
    """Hệ số guided filter (dẫn bằng ảnh màu G): D ~ a·G + b. Trả (a H,W,3,3 ; b H,W,3)."""
    m = lambda x: cv2.boxFilter(x, cv2.CV_32F, (2 * r + 1,) * 2, borderType=cv2.BORDER_REFLECT)
    mG, mD = m(G), m(D)
    # [PHN-04] nghiệm đóng ma trận đối xứng 3×3 (float64 cho chắc); np.linalg.solve từng điểm mất ~0,5 s mỗi lần dựng
    g, d = G.astype(np.float64), D.astype(np.float64)
    m6 = lambda x: cv2.boxFilter(x, cv2.CV_64F, (2 * r + 1,) * 2, borderType=cv2.BORDER_REFLECT)
    g0, g1, g2 = cv2.split(g)
    u0, u1, u2 = (m6(x) for x in (g0, g1, g2))
    c00, c11, c22 = m6(g0 * g0) - u0 * u0 + eps, m6(g1 * g1) - u1 * u1 + eps, m6(g2 * g2) - u2 * u2 + eps
    c01, c02, c12 = m6(g0 * g1) - u0 * u1, m6(g0 * g2) - u0 * u2, m6(g1 * g2) - u1 * u2
    n00, n01, n02 = c11 * c22 - c12 * c12, c02 * c12 - c01 * c22, c01 * c12 - c02 * c11
    n11, n12, n22 = c00 * c22 - c02 * c02, c01 * c02 - c00 * c12, c00 * c11 - c01 * c01
    dt = 1.0 / (c00 * n00 + c01 * n01 + c02 * n02)
    A = np.empty(G.shape[:2] + (3, 3), np.float32)
    for c, dc in enumerate(cv2.split(d)):
        v = m6(dc)
        k0, k1, k2 = m6(g0 * dc) - u0 * v, m6(g1 * dc) - u1 * v, m6(g2 * dc) - u2 * v
        A[..., 0, c] = (n00 * k0 + n01 * k1 + n02 * k2) * dt
        A[..., 1, c] = (n01 * k0 + n11 * k1 + n12 * k2) * dt
        A[..., 2, c] = (n02 * k0 + n12 * k1 + n22 * k2) * dt
    b = mD - np.einsum("...i,...ij->...j", mG, A)
    A = A.reshape(A.shape[0], A.shape[1], 9)
    A = m(A[..., :4].copy()), m(A[..., 4:8].copy()), m(A[..., 8].copy())
    return np.dstack([A[0], A[1], A[2][..., None]]), m(b)


def _chot(G, o, n):
    """0..1 từng điểm: chỉ nhận bản mịn n ở nơi nó PHẲNG hơn bản cũ o (cỡ chi tiết vừa), và cấm cả vùng quanh nơi nó
    xấu đi rõ (2 cỡ). Không có chốt này, P1076787 (người mờ phía trước) lộ thêm một dải cạnh, P1076300 tóc nổi sạn."""
    k = max(G.shape[:2])
    mo = lambda z, r: cv2.GaussianBlur(z, (0, 0), r * k)
    e = {r: [mo(((z - mo(z, r)) ** 2).mean(axis=2), 0.008) for z in (np.clip(o, 0, 1), np.clip(n, 0, 1))]
         for r in (0.0015, 0.006)}
    a, b = e[0.006]
    X = np.clip(((a - b) / (a + 1e-6) - 0.01) / 0.07, 0, 1)
    xau = np.maximum.reduce([(y - x) / (x + 1e-6) - 2e-6 / (x + 1e-6) for x, y in e.values()])
    r = max(1, int(round(0.015 * k)))
    xau = cv2.dilate(xau.astype(np.float32), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2))
    return mo((cv2.dilate(X.astype(np.float32), np.ones((7, 7))) * np.clip((0.35 - xau) / 0.2, 0, 1)).astype(np.float32), 0.006)


def ap(f, lut, muc, k, ap_lut, mo3, khoa=None):
    """f RGB 0..1. k 0..1: mức mịn."""
    o = ap_lut(f, lut, muc)
    if k <= 0 or lut.shape[0] < 17:
        return o
    if khoa not in _NHO or _NHO[khoa][0] is not lut:
        _NHO[khoa] = (lut, bang_min(lut, mo3))
        while len(_NHO) > 24:
            _NHO.pop(next(iter(_NHO)), None)
    S = _NHO[khoa][1]
    if S is None:
        return o
    H, W = f.shape[:2]
    t = min(1.0, 1200 / max(H, W))
    G = cv2.resize(f, (max(8, round(W * t)), max(8, round(H * t))), interpolation=cv2.INTER_AREA) if t < 1 else f.astype(np.float32)
    D = (ap_lut(G, lut, muc) - ap_lut(G, S, muc)).astype(np.float32)
    if np.percentile(np.abs(D).max(axis=2), 99.8) < 0.008:  # ảnh này hầu như không có màu rơi vào ô gãy
        return o
    A, b = _trai(G.astype(np.float32), D, max(2, int(round(0.02 * max(G.shape[:2])))), 0.0025)
    X = _chot(G, o if t == 1 else cv2.resize(o, (G.shape[1], G.shape[0]), interpolation=cv2.INTER_AREA),
              ap_lut(G, S, muc) + np.einsum("...i,...ij->...j", G, A.reshape(G.shape + (3,))) + b)
    if X.max() < 0.02:
        return o
    X[X < 0.004] = 0
    n, _, hop, _ = cv2.connectedComponentsWithStats((cv2.dilate(X, np.ones((9, 9))) > 0).astype(np.uint8))
    u, v = A.shape[1] / W, A.shape[0] / H
    A = [A[..., j:j + 3].copy() for j in (0, 3, 6)]         # chỉ tính các ô chữ nhật có việc (cả ảnh thì chậm thêm 3 s)
    xong = np.zeros((H, W), bool)
    for x0, y0, w0, h0 in hop[1:, :4]:
        x1, x0 = min(W, int((x0 + w0) / u) + 1), int(x0 / u)
        yc, y0 = min(H, int((y0 + h0) / v) + 1), int(y0 / v)
        for y in range(y0, yc, 400):
            y1 = min(yc, y + 400)
            lam = ~xong[y:y1, x0:x1]                        # ô chữ nhật có thể chồng nhau: mỗi điểm chỉ sửa một lần
            xong[y:y1, x0:x1] = True
            yy, xx = np.mgrid[y:y1, x0:x1].astype(np.float32)
            mx, my = (xx + 0.5) * u - 0.5, (yy + 0.5) * v - 0.5
            q = lambda z: cv2.remap(z, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            m = q(X) * k * lam
            if m.max() <= 0:
                continue
            fy = f[y:y1, x0:x1].astype(np.float32)
            dt = q(b)
            for i in range(3):
                dt += fy[..., i:i + 1] * q(A[i])
            o[y:y1, x0:x1] += m[..., None] * (ap_lut(fy, S, muc) + dt - o[y:y1, x0:x1])
    return np.maximum(o, 0)
