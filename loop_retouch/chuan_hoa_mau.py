#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chuan_hoa_mau.py – ÁP MÀU MẪU THEO ĐÚNG CÁCH NGƯỜI CHỈNH ẢNH LÀM (3 bước).

  Bước 1 – CHUẨN HOÁ ẢNH GỐC VỀ ẢNH GỐC MẪU (trước khi áp màu):
      so ảnh gốc cần chỉnh với ảnh gốc đã dùng để học mẫu: lệch cân bằng trắng (màu của vùng trắng / xám trung
      tính, nếu ít vùng trung tính thì theo màu da), lệch sáng (da mặt + vùng trung), lệch tương phản / ánh sáng
      (đường phân bố độ sáng) và độ đậm màu. Đưa ảnh gốc cần chỉnh về giống ảnh gốc mẫu.
  Bước 2 – ÁP MÀU MẪU ĐỦ 100 %: bảng màu học từ cặp ảnh áp lên ảnh đã chuẩn hoá – giống hệt lúc học nên ra đúng
      màu mẫu (không giảm mức mẫu như cách cũ).
  Bước 3 – PHÂN TÍCH LẠI ẢNH ĐÃ ÁP & CHỈNH LỚP 2: so ảnh đã áp với ẢNH MẪU ĐÃ CHỈNH (da, vùng trắng, sáng, tương
      phản, độ tươi), chỗ nào còn lệch thì đặt các thanh chỉnh thường (phơi sáng, tương phản, vùng sáng / tối,
      nhiệt độ, sắc thái, độ tươi) – lớp 2 hiện rõ trên thanh để người dùng sửa tiếp.

Dữ liệu mẫu: CAI SAN/_mau_goc/<tên cài sẵn>.json: số đo ảnh gốc mẫu ("goc") và ảnh mẫu đã chỉnh ("chinh").
"""
import json
import os

import cv2
import numpy as np

PCT = (5, 25, 50, 75, 95)


def _lab(bgr):
    return cv2.cvtColor(bgr.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)


def _nho(bgr, canh=800):
    s = min(1.0, canh / max(bgr.shape[:2]))
    return (cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else bgr), s


def _da(lab, mats, s):
    """Màu da (L, a, b) trung vị 2 má, nặng theo cỡ mặt; None nếu không có mặt đo được."""
    import da_ai as dai
    v, w = [], []
    for f in mats or []:
        g = dict(f, box=tuple(x * s for x in f["box"]))
        if g["box"][2] < 8:
            continue
        m = dai.do_ma(lab, g)
        if m is not None:
            v.append(m)
            w.append(g["box"][2])
    if not v:
        return None
    v, w = np.array(v), np.array(w, float)
    return [float(np.average(v[:, i], weights=w)) for i in range(3)]


def thong_ke(bgr, mats=()):
    """Số đo một ảnh: trung tính (a, b, tỉ lệ), phân bố sáng, da, độ đậm màu."""
    x, s = _nho(bgr)
    lab = _lab(x)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    c = np.hypot(a, b)
    tt = (c < 9) & (L > 30) & (L < 93)
    return {"na": float(np.median(a[tt])) if tt.sum() > 50 else 0.0,
            "nb": float(np.median(b[tt])) if tt.sum() > 50 else 0.0,
            "nf": float(tt.mean()), "Lp": [float(v) for v in np.percentile(L, PCT)],
            "sac": float(c[c > 4].mean()) if (c > 4).any() else 0.0, "da": _da(lab, mats, s)}


def duong_mau(thu_muc, lut):
    """CAI SAN/_mau_goc/<tên>.json – thư mục con bắt đầu bằng '_' nên không bị liệt kê thành cài sẵn."""
    return os.path.join(thu_muc, "_mau_goc", os.path.splitext(os.path.basename(lut or ""))[0] + ".json")


_DOC = {}


def doc_mau(thu_muc, lut):
    f = duong_mau(thu_muc, lut)
    if not lut or not os.path.exists(f):
        return None
    k = (f, os.path.getmtime(f))
    if k not in _DOC:
        with open(f, encoding="utf-8") as fh:
            _DOC[k] = json.load(fh)
    return _DOC[k]


def ghi_mau(thu_muc, ten, goc, chinh, mats_goc=(), mats_chinh=()):
    d = {"goc": thong_ke(goc, mats_goc), "chinh": thong_ke(chinh, mats_chinh)}
    f = duong_mau(thu_muc, ten + ".cube")
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1)
    return d


# ---------------- bước 1 ----------------
def _Y(L):
    return ((np.asarray(L, float) + 16) / 116) ** 3


def _rgb_tu_ab(L, a, b):
    lab = np.array([[[L, a, b]]], np.float32)
    rgb = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)[0, 0].astype(float)
    rgb = np.clip(rgb, 1e-4, 1)
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def do_gan(t, m):
    """Độ giống cảnh 0..1 giữa 2 ảnh gốc (phân bố sáng + lượng vùng trung tính). Sảnh trắng vs sân khấu tối ~ 0."""
    a, b = np.array(t["Lp"]), np.array(m["Lp"])
    d = float(np.abs((a[1:] - a[2]) - (b[1:] - b[2])).mean())       # hình dạng phân bố (đã bỏ lệch phơi sáng)
    lech = abs(a[2] - b[2])                                          # lệch sáng quá xa (> ~1.5 EV) = cảnh khác
    return float(np.clip(1 - d / 12, 0, 1) * np.clip(1 - (lech - 20) / 20, 0, 1) *
                 np.clip(0.5 + 0.5 * min(t["nf"], m["nf"]) / max(m["nf"], 0.02), 0, 1))


def tinh_chuan_hoa(t, m, gan=1.0):
    """t: số đo ảnh gốc cần chỉnh, m: số đo ảnh gốc mẫu -> tham số chuẩn hoá + ghi chú.
    Cảnh càng khác mẫu (gan nhỏ) thì càng chỉ chỉnh nhẹ, giữ không khí ánh sáng của cảnh (sân khấu, đèn màu)."""
    ghi = []
    # cân bằng trắng: theo vùng trung tính (đủ nhiều ở cả 2 ảnh), không thì theo màu da (một nửa – da mỗi người khác)
    da, dm = t.get("da"), m.get("da")
    if t["nf"] > 0.01 and m["nf"] > 0.01:
        da_, db_ = m["na"] - t["na"], m["nb"] - t["nb"]
        nguon = "vùng trắng / xám"
    elif da and dm:
        da_, db_ = 0.5 * (dm[1] - da[1]), 0.5 * (dm[2] - da[2])
        nguon = "màu da"
    else:
        da_ = db_ = 0.0
        nguon = ""
    lim = 3 + 9 * gan
    da_, db_ = float(np.clip(da_, -lim, lim)), float(np.clip(db_, -lim, lim))
    g = _rgb_tu_ab(70, t["na"] + da_, t["nb"] + db_) / _rgb_tu_ab(70, t["na"], t["nb"])
    g = g / g[1]
    if nguon and (abs(da_) > 0.8 or abs(db_) > 0.8):
        ghi.append(f"cân trắng theo {nguon} (a {da_:+.1f}, b {db_:+.1f})")
    # sáng: da mặt (nặng hơn) + vùng trung
    Lt, Lm = t["Lp"][2], m["Lp"][2]
    ev = float(np.log2(_Y(Lm) / max(_Y(Lt), 1e-4)))
    if da and dm:                                         # cảnh khác: chỉ theo da (vùng trung của cảnh khác là khác)
        w = 0.65 + 0.35 * (1 - gan)
        ev = w * float(np.log2(_Y(dm[0]) / max(_Y(da[0]), 1e-4))) + (1 - w) * ev * gan
    else:
        ev *= gan
    ev = float(np.clip(ev, -(0.4 + 1.1 * gan), 0.4 + 1.1 * gan))
    if abs(ev) > 0.05:
        ghi.append(f"sáng {ev:+.2f} EV về ảnh gốc mẫu")
    sac = float(np.clip((m["sac"] / max(t["sac"], 1e-3)) ** (0.6 * gan), 0.85, 1.2)) if t["sac"] > 0 else 1.0
    return {"g": [float(v) for v in g], "ev": ev, "sac": sac, "Lp_m": m["Lp"]}, ghi


def _ap_tuyen_tinh(bgr, ch):
    f = bgr[..., ::-1].astype(np.float32) / 255
    lin = np.where(f <= 0.04045, f / 12.92, ((f + 0.055) / 1.055) ** 2.4)
    lin = lin * (np.array(ch["g"], np.float32) * np.float32(2 ** ch["ev"]))
    lin = np.clip(lin, 0, 1)
    srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    return srgb.astype(np.float32)


def ap_chuan_hoa(bgr, ch, muc=1.0):
    """Đưa ảnh gốc về giống ảnh gốc mẫu: cân trắng + sáng (tuyến tính), đường sáng tối, độ đậm màu."""
    if muc <= 0:
        return bgr
    c = dict(ch, g=[1 + (v - 1) * muc for v in ch["g"]], ev=ch["ev"] * muc, sac=1 + (ch["sac"] - 1) * muc)
    rgb = _ap_tuyen_tinh(bgr, c)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    if c.get("cong") is not None:
        x, y = c["cong"]
        lab[..., 0] = np.interp(lab[..., 0], x, np.array(x) + (np.array(y) - np.array(x)) * muc)
    if abs(c["sac"] - 1) > 0.005:
        lab[..., 1:] *= np.float32(c["sac"])
    out = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def tinh_va_cong(bgr, mats, m, muc_cong=0.6):
    """Bước 1 đủ: WB + sáng + độ đậm, rồi đo lại để khớp đường phân bố sáng (tương phản / ánh sáng) về ảnh gốc mẫu."""
    t = thong_ke(bgr, mats)
    gan = do_gan(t, m)
    ch, ghi = tinh_chuan_hoa(t, m, gan)
    ch["gan"] = gan
    muc_cong *= float(np.clip((gan - 0.3) / 0.5, 0, 1))         # cảnh khác: không ép tương phản theo mẫu
    if gan < 0.6:
        ghi.append(f"cảnh khác mẫu (giống {gan * 100:.0f} %) – giữ không khí ánh sáng, chỉ khớp nhẹ")
    x, _ = _nho(bgr)
    t2 = thong_ke(ap_chuan_hoa(x, ch))
    a = np.array([0.0] + t2["Lp"] + [100.0])
    b = np.array([0.0] + m["Lp"] + [100.0])
    b = a + (b - a) * muc_cong
    for i in range(1, len(b)):                                   # đơn điệu, độ dốc 0.6..1.6
        lo = b[i - 1] + 0.6 * (a[i] - a[i - 1])
        hi = b[i - 1] + 1.6 * (a[i] - a[i - 1])
        b[i] = float(np.clip(b[i], lo, hi))
    b[-1] = 100.0
    if np.abs(b - a).max() > 1.0:
        ch["cong"] = [a.tolist(), b.tolist()]
        ghi.append("khớp tương phản / ánh sáng về ảnh gốc mẫu")
    return ch, ghi, t


# ---------------- bước 3 ----------------
LOP2 = ("phoi_sang", "tuong_phan", "vung_sang", "vung_toi", "nhiet_do_k", "sac_thai", "do_tuoi")


def sai_lech(r, m, gan):
    """Khoảng cách 'như mắt người': da trước, vùng trắng, rồi sáng / tương phản, độ tươi. gan: độ giống cảnh 0..1.
    Cảnh khác (đèn màu sân khấu): màu da / trắng bị đèn nhuộm là đúng không khí -> so màu nhẹ, chủ yếu so sáng da."""
    e = 0.0
    if r.get("da") and m.get("da"):
        # sáng da ở cảnh khác: bước da từng người (đích da đã học) lo, không kéo cả cảnh tối lên cho bằng sảnh sáng
        e += 1.6 * (0.3 + 0.7 * gan) * abs(r["da"][0] - m["da"][0]) + (0.25 + 0.75 * gan) * (abs(r["da"][1] - m["da"][1]) + abs(r["da"][2] - m["da"][2]))
    if r["nf"] > 0.01 and m["nf"] > 0.01:
        e += 1.2 * (abs(r["na"] - m["na"]) + abs(r["nb"] - m["nb"])) * (0.4 + 0.6 * gan)
    w = np.array([0.5, 0.8, 1.0, 0.8, 0.6]) * (0.35 + 0.65 * gan)
    e += float((w * np.abs(np.array(r["Lp"]) - np.array(m["Lp"]))).sum()) * 0.6
    e += 0.4 * abs(r["sac"] - m["sac"]) * (0.3 + 0.7 * gan)
    return e


def lop_2(nho, mats_s, ts, m_chinh, ap_mau, do_tim, gan, so_vong=4):
    """Dò các thanh lớp 2 để ảnh đã áp giống ảnh mẫu đã chỉnh nhất. ap_mau(img, ts) -> ảnh sau bước màu."""
    def e(q):
        return sai_lech(thong_ke(ap_mau(nho, q), mats_s), m_chinh, gan) + 0.02 * (
            abs(q["phoi_sang"]) * 20 + abs(q["tuong_phan"]) * 0.2 + abs(q["vung_sang"]) * 0.15 +
            abs(q["vung_toi"]) * 0.15 + abs(q["nhiet_do_k"] - 5000) / 100 + abs(q["sac_thai"]) * 0.2 + abs(q["do_tuoi"]) * 0.15)
    khoa = [k for k in LOP2 if gan >= 0.5 or k not in ("nhiet_do_k", "sac_thai")]
    e0 = e(ts)
    q, e1 = do_tim(ts, khoa, e, so_vong)
    # lớp 2 chỉ là tinh chỉnh: giới hạn như người chỉnh tay (không lật màu cả ảnh)
    gh = {"phoi_sang": 0.5, "tuong_phan": 25, "vung_sang": 25, "vung_toi": 25, "nhiet_do_k": 600, "sac_thai": 12, "do_tuoi": 20}
    out = {}
    for k in khoa:
        if q[k] == ts.get(k):
            continue
        c = 5000 if k == "nhiet_do_k" else 0
        v = float(np.clip(q[k], c - gh[k], c + gh[k]))
        if gan < 0.5 and k == "tuong_phan":               # cảnh tối / đèn màu: không làm phẳng cho giống sảnh sáng
            v = max(v, -5.0)
        if gan < 0.5 and k == "phoi_sang":
            v = min(v, 0.3)
        out[k] = round(v, 2) if k == "phoi_sang" else round(v)
    if out:
        q = dict(ts, **out)
        e1 = e(q)
    return out, e0, e1


def nhan_xet(r, m):
    """Còn lệch chỗ nào so với ảnh mẫu đã chỉnh (để báo người dùng)."""
    ds = []
    if r.get("da") and m.get("da"):
        d = r["da"][0] - m["da"][0]
        if abs(d) > 2.5:
            ds.append(f"da {'sáng' if d > 0 else 'tối'} hơn mẫu {abs(d):.0f}")
        if abs(r["da"][1] - m["da"][1]) > 3:
            ds.append("da " + ("đỏ hơn" if r["da"][1] > m["da"][1] else "kém hồng hơn") + " mẫu")
    if r["nf"] > 0.01 and m["nf"] > 0.01 and np.hypot(r["na"] - m["na"], r["nb"] - m["nb"]) > 2.5:
        ds.append("vùng trắng lệch màu so với mẫu")
    d = r["Lp"][2] - m["Lp"][2]
    if abs(d) > 4:
        ds.append(f"cảnh {'sáng' if d > 0 else 'tối'} hơn mẫu {abs(d):.0f}")
    return ds or ["khớp mẫu"]
