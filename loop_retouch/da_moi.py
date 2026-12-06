#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
da_moi.py – ĐƯỜNG DA MỚI cho Loop Retouch: một đường duy nhất, học "con mắt chỉnh da" từ ảnh Evoto xuất thật
(mau_da/, 02/12/2026: 50 ảnh, ~200 khuôn mặt; quy luật lưu ở da_moi_hoc.json – học lại bằng mau_da/hoc_duong_cong.py).

Không chép số thanh trượt Evoto. Mỗi khuôn mặt Loop tự đo da của CHÍNH ảnh đó rồi áp quy luật đã học:
  1. Chi tiết da theo 3 cỡ (theo bề rộng mặt fw): mỗi điểm biết chi tiết đó "đậm" bao nhiêu so với da chung quanh
     (|chi tiết| / độ lệch chuẩn da của mặt đó) -> nhân hệ số học được: chấm nhạt, hạt, đốm mờ giảm; chi tiết đậm
     (nốt ruồi, lông mày, viền mắt môi) giữ nguyên; vân & khối cỡ vừa tăng nhẹ như Evoto (da không bệt).
  2. Đều màu: bớt loang đỏ / vàng ở tầng thấp của da mặt.
  3. Tông da: sáng da + kéo màu da trung bình của TỪNG người về một tông chung (người càng đỏ / vàng kéo càng nhiều)
     – áp cho da mặt, cổ, tai và da thân liền kề (theo màu da của chính người đó, mờ dần ra xa) -> mặt và cổ không lệch.
Không đụng mắt, mày, môi, tóc, nền (phân vùng mặt 19 lớp). Bóng khối (gò má, hàm) không bị làm phẳng.

Thanh (tất cả theo % của mức Evoto đã học, 100 = như Evoto):
  da_moi  – bật & mức tổng (0 = tắt, dùng da cũ)    dm_min – mịn / xoá đốm nhỏ    dm_van – giữ vân & khối
  dm_sang – sáng da                                  dm_deu – đều màu da
"""
import json
import os

import cv2
import numpy as np

THU_MUC = os.path.dirname(os.path.abspath(__file__))
TEP_HOC = os.path.join(THU_MUC, "da_moi_hoc.json")
THANH = [("da_moi", "Da mới – học từ Evoto (0 = tắt, dùng da cũ)", 0, 150, 0),
         ("dm_min", "Mịn – xoá đốm nhỏ, hạt", 0, 200, 100),
         ("dm_van", "Giữ vân & khối", 0, 200, 100),
         ("dm_sang", "Sáng da", 0, 200, 100),
         ("dm_deu", "Đều màu da", 0, 200, 100),
         ("dm_net", "Nét mắt, mày, môi (mắt mờ làm mạnh hơn)", 0, 200, 100),
         ("dm_mat", "Sáng mắt (lòng trắng, tròng) & tông môi, mày", 0, 200, 100),
         ("dm_toc", "Mượt tóc", 0, 200, 100),
         ("dm_than", "Sáng da thân (cổ, ngực, tay)", 0, 200, 100),
         ("dm_nhieu", "Khử nhiễu màu (lấm tấm màu) toàn ảnh", 0, 200, 100)]
MAC_DINH = {k: md for k, _, _, _, md in THANH}
DA = (1, 10)                              # da, mũi (phân vùng 19 lớp)
KHONG_DA = (2, 3, 4, 5, 6, 11, 12, 13, 17, 18)   # mày, mắt, kính, miệng, môi, tóc, mũ
_HOC = {}
THONG_KE = {"bat": False, "mat": 0, "da_ap": 0, "mo_hinh": False}   # lần dựng gần nhất (giao diện hiện dấu đã áp)
GIU_HAT = 0.8                             # phần hạt vân li ti trả lại sau mô hình (đo trên 10 ảnh kiểm tra)
k_van_toan_cuc = [1.0]                    # mức "Giữ vân & khối" của lần dựng hiện tại (đặt trong ap)


def hoc():
    if not _HOC:
        try:
            with open(TEP_HOC, encoding="utf-8") as fh:
                _HOC.update(json.load(fh))
        except (OSError, ValueError):
            pass
    return _HOC


def _g(x, s):
    return cv2.GaussianBlur(x, (0, 0), max(0.5, float(s)))


def _khung(f, W, H, tren=0.9, duoi=3.2, ngang=1.3):
    x, y, w, h = f["box"]
    fw = max(w, h)
    return (int(max(0, x - ngang * fw)), int(max(0, y - tren * fw)),
            int(min(W, x + w + ngang * fw)), int(min(H, y + h + duoi * fw)))


def _nhan(f, x0, y0, x1, y1):
    """Nhãn phân vùng 19 lớp trong khung (x0,y0,x1,y1); 255 = ngoài vùng đã phân."""
    out = np.full((y1 - y0, x1 - x0), 255, np.uint8)
    if f.get("fp") is None:
        return out
    a0, b0, a1, b1, n = f["fp"]
    a0, b0, a1, b1 = int(round(a0)), int(round(b0)), int(round(a1)), int(round(b1))   # ảnh xem: toạ độ đã co giãn (số lẻ)
    if a1 - a0 < 2 or b1 - b0 < 2:
        return out
    n = cv2.resize(n, (a1 - a0, b1 - b0), interpolation=cv2.INTER_NEAREST)
    ix0, iy0, ix1, iy1 = max(a0, x0), max(b0, y0), min(a1, x1), min(b1, y1)
    if ix1 > ix0 and iy1 > iy0:
        out[iy0 - y0:iy1 - y0, ix0 - x0:ix1 - x0] = n[iy0 - b0:iy1 - b0, ix0 - a0:ix1 - a0]
    return out


def _k2(san, zz, h, ci):
    """Hệ số học được k(độ sần tại chỗ, độ đậm điểm) – nội suy hai chiều trên bảng k2[ci][ô sần][ô đậm]."""
    S, Z, T = np.asarray(h["s"], np.float32), np.asarray(h["zz"], np.float32), np.asarray(h["k2"][ci], np.float32)
    cot = [np.interp(san, S, T[:, j]).astype(np.float32) for j in range(len(Z))]
    zc = np.clip(zz, Z[0], Z[-1])
    j = np.clip(np.searchsorted(Z, zc) - 1, 0, len(Z) - 2)
    t = (zc - Z[j]) / (Z[j + 1] - Z[j])
    st = np.stack(cot, 0)
    a = np.take_along_axis(st, j[None], 0)[0]
    b = np.take_along_axis(st, (j + 1)[None], 0)[0]
    return a + (b - a) * t


def _chi_tiet(lab, da_m, fw, h, k_min, k_van):
    """Bước 1 trên vùng mặt (lab float, sửa tại chỗ). da_m: mặt nạ da mặt mờ biên (0..1).
    Mỗi tầng chi tiết D (cỡ theo fw): độ sần tại chỗ = độ lệch chuẩn D trong cửa sổ ~fw/6; độ đậm = |D| / độ sần;
    D *= k(độ sần, độ đậm) học từ Evoto: biến động nhỏ trên mảng da phẳng giảm, đường nét / khối giữ hoặc rõ hơn."""
    L = lab[..., 0]
    trong = da_m > 0.5
    if trong.sum() < 200 or "k2" not in h:
        return
    kc = cv2.distanceTransform(trong.astype(np.uint8), cv2.DIST_L2, 5) / fw
    gan = np.clip((kc - 0.008) / 0.04, 0, 1)      # sát mắt / môi / mày: giữ như ảnh gốc
    w0 = trong.astype(np.float32)
    ws = _g(w0, fw / 12) + 1e-4
    for ci, cf in enumerate(h["co"]):
        s = fw * cf
        D = _g(L, s) - _g(L, 2.2 * s)
        san = np.sqrt(_g(D * D * w0, fw / 12) / ws)
        k = _k2(san, np.abs(D) / np.maximum(san, 1e-3), h, ci)
        # phần giảm (k<1) theo thanh Mịn, phần tăng (k>1) theo thanh Giữ vân & khối
        k = np.where(k < 1, 1 + (k - 1) * k_min, 1 + (k - 1) * k_van)
        L += (k - 1) * D * da_m * gan
    lab[..., 0] = L


def _mo_hinh(bgr, lab, f, x0, y0, x1, y1, da_mat, da_m, fw, k):
    """Vân / mụn / nếp nhăn bằng mô hình da nhỏ (da_moi_mh): vùng mặt chuẩn hoá về bề rộng mặt FW, đoán phần chi tiết
    cần cộng, trả về cỡ gốc rồi cộng vào lab (chỉ trong da, bớt sát mắt / môi / mày). False nếu không có mô hình."""
    try:
        import da_moi_mh as mh
    except Exception:                                      # noqa: BLE001
        return False
    if k <= 0:
        return True
    a0, b0, a1, b1 = x0, y0, x1, y1
    if f.get("fp") is not None:                            # chỉ vùng đầu (đã phân vùng) – nhanh hơn cả khung
        a0, b0, a1, b1 = (max(x0, int(round(f["fp"][0]))), max(y0, int(round(f["fp"][1]))),
                          min(x1, int(round(f["fp"][2]))), min(y1, int(round(f["fp"][3]))))
    if a1 - a0 < 16 or b1 - b0 < 16:
        return True
    r = mh.FW / fw
    sz = (max(8, int((a1 - a0) * r)), max(8, int((b1 - b0) * r)))
    vung = bgr[b0:b1, a0:a1]
    nho = cv2.resize(vung, sz, interpolation=cv2.INTER_AREA if r < 1 else cv2.INTER_CUBIC)
    dm = cv2.resize(da_mat[b0 - y0:b1 - y0, a0 - x0:a1 - x0].astype(np.uint8), sz, interpolation=cv2.INTER_NEAREST)
    y = mh.du_doan(nho, dm)
    if y is None:
        return False
    y = cv2.resize(y, (a1 - a0, b1 - b0), interpolation=cv2.INTER_CUBIC)
    sl = (slice(b0 - y0, b1 - y0), slice(a0 - x0, a1 - x0))
    trong = da_m[sl] > 0.5
    kc = cv2.distanceTransform(trong.astype(np.uint8), cv2.DIST_L2, 5) / fw
    w = (da_m[sl] * np.clip((kc - 0.004) / 0.03, 0, 1))[..., None]
    L_truoc = lab[sl][..., 0].copy()
    lab[sl] += y * k * w
    # mô hình chạy ở cỡ mặt FW nên làm mất hạt vân li ti (lỗ chân lông) của ảnh lớn; Evoto giữ hạt vân này (còn
    # thêm vân giả). Trả lại tầng li ti của ảnh gốc ở chỗ NHẠT (|chi tiết| < ~2,5 độ lệch chuẩn) – chấm đậm (mụn, đốm)
    # không trả lại. Mức theo thanh "Giữ vân & khối".
    s0 = max(0.6, fw / 300)
    D0 = L_truoc - _g(L_truoc, 2.2 * s0)
    L1 = lab[sl][..., 0]
    D1 = L1 - _g(L1, 2.2 * s0)
    v = D0[trong]
    if v.size > 100:
        sd = 1.4826 * float(np.median(np.abs(v - np.median(v)))) + 1e-4
        nhat = np.clip((2.5 - np.abs(D0) / sd) / 1.0, 0, 1)
        lab[sl][..., 0] = L1 + (D0 - D1) * nhat * w[..., 0] * min(1.0, GIU_HAT * k_van_toan_cuc[0])
    return True


def _mo(m, s):
    return _g(m.astype(np.float32), s)


def _net_mat_moi(lab, n, fw, h, k_net, k_mat):
    """Mắt, mày, môi như Evoto (đo 197 khuôn mặt): làm nét 3 tầng chi tiết – mắt theo ĐỘ MỜ của chính mắt đó (mờ
    làm mạnh hơn: k = a·ln(độ nét) + b), mày / môi hệ số cố định; lòng trắng sáng, tròng đậm; môi sáng & ấm, mày nhạt nhẹ.
    Chống quầng: điểm ảnh không vượt quá sáng / tối nhất quanh nó ±2,5."""
    mn = h.get("mat_net")
    if not mn or (k_net <= 0 and k_mat <= 0):
        return
    L = lab[..., 0]
    mat = np.isin(n, (4, 5))
    if mat.sum() < 20 and not np.isin(n, (2, 3, 12, 13)).any():
        return
    r = max(3, int(fw / 25))
    quanh_mat = cv2.dilate(mat.astype(np.uint8), np.ones((r, r), np.uint8)).astype(bool)
    L0 = L.copy()
    if k_net > 0:
        s0 = fw / 200
        hp = L0 - _g(L0, s0)
        do_net = float(np.std(hp[quanh_mat])) if quanh_mat.sum() > 50 else 3.0
        vung = [(_mo(quanh_mat, fw / 80), [min(mn["tren"], max(1.0, a * np.log(max(do_net, 0.3)) + b))
                                           for a, b in zip(mn["a"], mn["b"])])]
        for lbl, ten in (((2, 3), "may"), ((12, 13), "moi")):
            m = np.isin(n, lbl)
            if m.sum() > 20 and h.get(ten):
                vung.append((_mo(cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)), fw / 120), h[ten]["k"]))
        for ci, cf in enumerate(mn["co"]):
            s = fw * cf
            D = _g(L0, s) - _g(L0, 2.2 * s)
            K = np.zeros_like(L0)
            for w, ks in vung:
                K = np.maximum(K, w * (ks[ci] - 1))
            L += K * D * k_net
        ca = np.ones((3, 3), np.uint8)
        co = np.clip(sum(w for w, _ in vung), 0, 1) > 0.02
        Lk = np.clip(L, cv2.erode(L0, ca) - 2.5, cv2.dilate(L0, ca) + 2.5)
        L[co] = Lk[co]
    if k_mat > 0:
        ms = h.get("mat_sang") or {}
        em = cv2.erode(mat.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        if em.sum() > 30:
            v = L0[em]
            p25, p50, p75 = np.percentile(v, [25, 50, 75])
            wf = _mo(em, max(0.7, fw / 300))
            trang = np.clip((L0 - p50) / max(p75 - p50, 1e-3), 0, 1) * wf
            trong = np.clip((p50 - L0) / max(p50 - p25, 1e-3), 0, 1) * wf
            L += k_mat * (ms.get("trang_dL", 0) * trang + ms.get("trong_dL", 0) * trong)
        for lbl, ten in (((12, 13), "moi"), ((2, 3), "may")):
            m = np.isin(n, lbl)
            q = h.get(ten) or {}
            if m.sum() > 20:
                w = _mo(m, fw / 150)
                L += k_mat * q.get("dL", 0) * w
                lab[..., 2] += k_mat * q.get("db", 0) * w
    lab[..., 0] = np.clip(L, 0, 100)


def _toc_co(lab, n, fw, h, k_toc, k_sang):
    """Tóc mượt (bớt sợi lởm chởm cỡ nhỏ, hơi đậm) và cổ sáng thêm cho bằng Evoto (cổ +3,9 so với mặt +2,4)."""
    t = h.get("toc") or {}
    if k_toc > 0 and t:
        m = n == 17
        if m.sum() > 50:
            w = _mo(m, fw / 100)
            L = lab[..., 0]
            s = fw / 300
            D = L - _g(L, 2.2 * s)
            lab[..., 0] = np.clip(L + (t.get("k0", 1) - 1) * D * w * k_toc + t.get("dL", 0) * w * k_toc, 0, 100)
    # cổ sáng thêm: TẠM TẮT – phân vùng mặt chỉ phủ một đoạn cổ, cộng sáng theo nó sẽ thành vệt ngang ở mép vùng.
    # Cần mặt nạ cổ liền với da thân trước khi bật.
    them = 0.0 * float(h.get("co_them_L", 0) or 0)
    if k_sang > 0 and them:
        m = n == 14
        if m.sum() > 50:
            lab[..., 0] = np.clip(lab[..., 0] + them * k_sang * _mo(m, fw / 25), 0, 100)


def _deu_mau(lab, da_m, fw, h, k):
    for kenh, ten in ((1, "loang_a"), (2, "loang_b")):
        r = float(h.get(ten, 1.0))
        if r >= 1 or k <= 0:
            continue
        x = lab[..., kenh]
        t = _g(x, fw / 60) - _g(x, fw / 12)
        x -= t * (1 - r) * k * da_m


def khu_nhieu(bgr, h, k, tru=None):
    """Khử nhiễu nhẹ như Evoto: tầng chi tiết rất nhỏ (σ ~ cạnh dài/3000) – chỗ NHẠT (giống hạt nhiễu) giảm, chi tiết đậm
    giữ; màu (a, b) giảm lấm tấm mạnh hơn. 'tru': mặt nạ 0..1 nơi không làm (da mặt đã có Da mới lo)."""
    q = h.get("nhieu")
    if not q or k <= 0:
        return bgr
    H, W = bgr.shape[:2]
    s1 = max(H, W) / 3000
    lab = cv2.cvtColor(bgr.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    z = np.asarray(q["z"], np.float32)
    w = 1.0 if tru is None else (1 - tru)
    for c, s, bang in ((0, s1, q["kL"]), (1, 1.5 * s1, q["kc"]), (2, 1.5 * s1, q["kc"])):
        if all(abs(v - 1) < 1e-6 for v in bang):
            continue
        x = lab[..., c]
        D = x - _g(x, s)
        sd = 1.4826 * float(np.median(np.abs(D[::7, ::7]))) + 1e-4
        kk = np.interp(np.abs(D) / sd, z, np.asarray(bang, np.float32))
        lab[..., c] = x + (kk - 1) * D * k * w
    lab[..., 0] = np.clip(lab[..., 0], 0, 100)
    return (np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1) * 255 + 0.5).astype(np.uint8)


def muc(v):
    """[PHN-06] thanh Da mới (0–200, 100 = như học) -> hệ số: 0–100 thẳng, trên 100 tăng nhanh (200 = 4 lần) – trước
    đây 200 chỉ gấp đôi phần học vốn nhẹ nên kéo hết thanh vẫn khó thấy."""
    v = max(0.0, float(v)) / 100
    return v if v <= 1 else 1 + 3 * (v - 1)


def nguoc(k):
    """Hệ số -> giá trị thanh (ngược của muc)."""
    k = max(0.0, float(k))
    return 100 * k if k <= 1 else 100 * (1 + (k - 1) / 3)


def ap(bgr, mats, p, phan_vung=None, da_than=None):
    """bgr uint8 (ảnh sau màu). mats: khuôn mặt (box, lm, fp nếu có). p: thông số. Trả ảnh mới (hoặc chính bgr)."""
    tong = float(p.get("da_moi", 0) or 0) / 100
    THONG_KE.clear()
    THONG_KE.update(bat=tong > 0, mat=len(mats or []), da_ap=0, mo_hinh=False)
    if tong <= 0 or not mats:
        return bgr
    h = hoc()
    if not h:
        return bgr
    k_min = tong * muc(p.get("dm_min", 100))            # [PHN-06]
    k_van = tong * float(p.get("dm_van", 100)) / 100
    k_sang = tong * muc(p.get("dm_sang", 100))            # [PHN-06]
    k_deu = tong * muc(p.get("dm_deu", 100))            # [PHN-06]
    k_net = tong * float(p.get("dm_net", 100)) / 100
    k_mat = tong * float(p.get("dm_mat", 100)) / 100
    k_toc = tong * float(p.get("dm_toc", 100)) / 100
    k_than = tong * muc(p.get("dm_than", 100))            # [PHN-06]
    k_nhieu = tong * muc(p.get("dm_nhieu", 100))            # [PHN-06]
    k_van_toan_cuc[0] = k_van
    H, W = bgr.shape[:2]
    mats = [f for f in mats if max(f["box"][2], f["box"][3]) >= 40]
    if not mats:
        return bgr
    if phan_vung is not None and any(f.get("fp") is None for f in mats):
        try:
            mats = phan_vung(bgr, [dict(f) for f in mats])
        except Exception:                                   # noqa: BLE001
            pass
    out = bgr.copy()
    # ---- tông da: dồn vào bản đồ ½ cỡ (mượt) để nhiều người chồng nhau không bị cộng hai lần
    s2 = 0.5
    W2, H2 = max(1, int(W * s2)), max(1, int(H * s2))
    trong_so = np.zeros((H2, W2), np.float32)
    tu = np.zeros((H2, W2, 3), np.float32)
    mau_so = np.zeros((H2, W2), np.float32)
    da_mat_toan = np.zeros((H2, W2), np.float32)
    for f in mats:
        fw = float(max(f["box"][2], f["box"][3]))
        x0, y0, x1, y1 = _khung(f, W, H)
        if x1 - x0 < 16 or y1 - y0 < 16:
            continue
        n = _nhan(f, x0, y0, x1, y1)
        da_mat = np.isin(n, DA)
        if da_mat.sum() < 300:
            continue
        lab = cv2.cvtColor(out[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        da_m = _g(cv2.erode(da_mat.astype(np.uint8), np.ones((max(3, int(fw / 60)),) * 2, np.uint8)).astype(np.float32),
                  fw / 120)
        L0, a0, b0 = [float(np.median(lab[..., c][da_mat])) for c in range(3)]
        if _mo_hinh(out, lab, f, x0, y0, x1, y1, da_mat, da_m, fw, k_min):
            THONG_KE["mo_hinh"] = True
        else:
            _chi_tiet(lab, da_m, fw, h, k_min, k_van)      # không có mô hình: dùng đường cong đã học
        THONG_KE["da_ap"] += 1
        _deu_mau(lab, da_m, fw, h, k_deu)
        try:
            _net_mat_moi(lab, n, fw, h, k_net, k_mat)
            _toc_co(lab, n, fw, h, k_toc, k_sang)
        except Exception as e:                             # noqa: BLE001
            THONG_KE["loi_mat"] = str(e)
        rgb = np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1)
        out[y0:y1, x0:x1] = (rgb * 255 + 0.5).astype(np.uint8)
        dm2 = cv2.resize(da_m, ((x1 - x0) // 2 or 1, (y1 - y0) // 2 or 1), interpolation=cv2.INTER_AREA)
        sy, sx = slice(y0 // 2, y0 // 2 + dm2.shape[0]), slice(x0 // 2, x0 // 2 + dm2.shape[1])
        hh_, ww_ = da_mat_toan[sy, sx].shape
        da_mat_toan[sy, sx] = np.maximum(da_mat_toan[sy, sx], dm2[:hh_, :ww_])
        # trọng số tông: giống màu da người này + không phải mắt/môi/tóc + mờ dần ra xa mặt (cổ, vai vẫn nhận)
        lab2 = cv2.resize(lab, ((x1 - x0) // 2 or 1, (y1 - y0) // 2 or 1), interpolation=cv2.INTER_AREA)
        d = np.sqrt(((lab2[..., 1] - a0) / 7) ** 2 + ((lab2[..., 2] - b0) / 7) ** 2 + ((lab2[..., 0] - L0) / 28) ** 2)
        giong = np.clip(1.6 - d, 0, 1)
        n2 = cv2.resize(n, (lab2.shape[1], lab2.shape[0]), interpolation=cv2.INTER_NEAREST)
        giong[np.isin(n2, KHONG_DA)] = 0
        giong[n2 == 0] *= 0.3                            # "nền" của phân vùng mặt (có thể là vai / tay) – nhận ít
        cx, cy = (f["box"][0] + f["box"][2] / 2 - x0) / 2, (f["box"][1] + f["box"][3] * 0.9 - y0) / 2
        yy, xx = np.mgrid[0:lab2.shape[0], 0:lab2.shape[1]].astype(np.float32)
        r = np.sqrt(((xx - cx) / (0.75 * fw / 2)) ** 2 + ((yy - cy) / (1.5 * fw / 2)) ** 2)
        xa = np.exp(-np.maximum(r - 1, 0) ** 2 / (2 * 1.1 ** 2))
        wt = _g(giong * xa, fw / 2 / 40)
        ka, kb = h.get("keo_a") or {}, h.get("keo_b") or {}
        dich = np.array([float(h.get("sang", 0)) * k_sang,
                         (float(ka.get("dich", a0)) - a0) * float(ka.get("muc", 0)) * k_deu,
                         (float(kb.get("dich", b0)) - b0) * float(kb.get("muc", 0)) * k_deu], np.float32)
        X0, Y0 = x0 // 2, y0 // 2
        hh, ww = min(wt.shape[0], H2 - Y0), min(wt.shape[1], W2 - X0)
        wt = wt[:hh, :ww]
        sl = (slice(Y0, Y0 + hh), slice(X0, X0 + ww))
        trong_so[sl] = np.maximum(trong_so[sl], wt)
        tu[sl] += wt[..., None] * dich
        mau_so[sl] += wt
    dich = tu / np.maximum(mau_so, 1e-4)[..., None] * trong_so[..., None]
    # da thân (cổ, ngực, tay – phân vùng người liền mạch, không cắt theo khung mặt): Evoto sáng ~+4 ở mọi khoảng cách
    # (mặt +2,4). Lấy MAX với phần sáng từ mặt (không cộng hai lần ở cổ); bớt đỏ nhẹ.
    dt = h.get("da_than") or {}
    if da_than is not None and k_than > 0 and dt:
        try:
            m = da_than(W, H)                              # mặt nạ theo toạ độ ẢNH THẬT -> thu về ½ cỡ
            if m is not None and float(np.max(m)) > 0.05:
                m = cv2.resize(np.clip(m.astype(np.float32), 0, 1), (W2, H2), interpolation=cv2.INTER_AREA)
                # Evoto kéo da thân về gần da mặt: ΔL = hệ số·(L thân − L mặt) + chặn (đo TRƯỚC bước tông)
                L2 = cv2.cvtColor(cv2.resize(bgr, (W2, H2), interpolation=cv2.INTER_AREA).astype(np.float32) / 255,
                                  cv2.COLOR_BGR2LAB)[..., 0]
                than_m, mat_m = (m > 0.6) & (da_mat_toan < 0.2), da_mat_toan > 0.6
                if than_m.sum() > 200 and mat_m.sum() > 200:
                    dL = float(dt.get("he_so", 0)) * (float(np.median(L2[than_m])) - float(np.median(L2[mat_m]))) \
                        + float(dt.get("chan", dt.get("dL", 0)))
                else:
                    dL = float(dt.get("chan", dt.get("dL", 0)))
                dL = float(np.clip(dL, 0, float(dt.get("tran", 9.0))))
                THONG_KE["than_dL"] = round(dL, 2)
                m = _g(m, 2.0)
                dich[..., 0] = np.maximum(dich[..., 0], dL * k_than * m)
                dich[..., 1] += float(dt.get("da", 0)) * k_than * m * (1 - trong_so)
                THONG_KE["da_than"] = True
        except Exception as e:                             # noqa: BLE001
            THONG_KE["loi_than"] = str(e)
    co = np.abs(dich).max(-1) > 0.02
    if co.any():
        ys, xs = np.nonzero(co)
        y0, y1, x0, x1 = ys.min() * 2, min(H, ys.max() * 2 + 2), xs.min() * 2, min(W, xs.max() * 2 + 2)
        dl = cv2.resize(dich[ys.min():ys.max() + 1, xs.min():xs.max() + 1], (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
        lab = cv2.cvtColor(out[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        lab += dl
        lab[..., 0] = np.clip(lab[..., 0], 0, 100)
        out[y0:y1, x0:x1] = (np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1) * 255 + 0.5).astype(np.uint8)
    if k_nhieu > 0:                                       # khử nhiễu nhẹ toàn ảnh, trừ da mặt (Da mới đã lo)
        tru = cv2.resize(np.clip(da_mat_toan, 0, 1), (W, H), interpolation=cv2.INTER_LINEAR)
        out = khu_nhieu(out, h, k_nhieu, tru)
        THONG_KE["khu_nhieu"] = True
    return out
