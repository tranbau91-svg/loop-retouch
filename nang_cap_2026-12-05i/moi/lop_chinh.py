#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lop_chinh.py – các lớp chỉnh thêm của Loop Retouch, đặt lên trên lõi loi_chinh_anh (không sửa lõi):

  - MẶT NẠ CỤC BỘ: chỉnh tổng thể chạy trước (ghi nhớ), rồi mỗi mặt nạ (người / từng người / phông nền / cọ tô)
    áp thêm bộ thông số màu riêng của nó lên kết quả đó;
  - TẮT NHÓM (👁): nhóm thanh chỉnh bị tắt thì coi như ở giá trị gốc – cả lúc xem lẫn lúc xuất;
  - TỰ ĐỘNG = ÁP DỤNG: tìm giá trị cụ thể cho các thanh (nhiệt độ, sắc thái, phơi sáng…) sao cho ảnh giống
    kết quả của chế độ tự động trong lõi, để người dùng chỉnh tiếp từ đó;
  - ỐNG HÚT CÂN BẰNG TRẮNG: tìm nhiệt độ + sắc thái làm điểm vừa bấm thành trung tính;
  - PHỐI MÀU nhiều ảnh theo ảnh chuẩn (tổng thể hoặc riêng phông nền);
  - thông số chụp (EXIF) kể cả file RAW (ImageIO của macOS).

Không có gì ở đây là "AI tạo màu": tất cả là đo màu (Lab) rồi dò giá trị thanh trượt cho khớp.
Khi không có mặt nạ / không tắt nhóm nào, kết quả giống hệt lõi (kiểm thử hồi quy cài sẵn bảo đảm điều này).
"""
import copy
import threading
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

import loi_chinh_anh as ca

import xoa_thong_minh as xtm

try:
    import mat_na_ai as ma          # Apple Vision: mặt nạ người chính xác (không có thì dùng phân vùng cũ)
except Exception:  # pragma: no cover
    ma = None

_TL = threading.local()            # mats (khuôn mặt, phân vùng) của lần chỉnh đang chạy trong luồng này

# ===================== thông số =====================
# các thanh mặt nạ được chỉnh (đều là bước màu & sáng trong lõi -> áp bằng ca.mau_sac)
K_MAT_NA = ["nhiet_do_k", "sac_thai", "phoi_sang", "tuong_phan", "do_choi", "vung_sang", "vung_toi", "mau_trang",
            "mau_den", "ket_cau", "do_ro", "khu_suong", "do_tuoi", "bao_hoa"]
LOAI_MAT_NA = ("nguoi", "mot", "nen", "co")
# phạm vi trong mô hình phân vùng selfie multiclass: 1 tóc, 2 da thân, 3 da mặt, 4 quần áo, 5 phụ kiện
PHAM_VI = {"ca": (1, 2, 3, 4, 5), "da": (2, 3), "toc": (1,), "ao": (4,)}

_KHOA_NHOM = None


def khoa_nhom():
    """'Thẻ|Nhóm' -> các khoá thông số của nhóm đó (để 👁 tắt và ↺ đặt lại từng nhóm)."""
    global _KHOA_NHOM
    if _KHOA_NHOM is None:
        dac_biet = {"muc_do": ("lv_",), "duong_cong": ("duong_cong",), "hsl": ("hsl_",), "banh_xe": ("cg_",),
                    "chon_loc": ("sc_",)}
        kq = {}
        for t in ca.GIAO_DIEN:
            for s in t["sections"]:
                ks = []
                for it in s["items"]:
                    if it.get("t") == "cap_lr":
                        ks += [it["k1"], it["k2"]]
                    if it.get("k") and it.get("k") in ca.MAC_DINH and it.get("t") in ("slider", "bat", "chon", "chon_td"):
                        ks.append(it["k"])
                    for tien_to in dac_biet.get(it.get("t"), ()):
                        ks += [k for k in ca.MAC_DINH if k == tien_to or k.startswith(tien_to)]
                if s["title"] == "Màu mẫu":
                    ks.append("lut")              # tắt nhóm Màu mẫu = tạm bỏ bảng màu đã học
                if ks:
                    kq[t["tab"] + "|" + s["title"]] = sorted(set(ks))
        _KHOA_NHOM = kq
    return _KHOA_NHOM


def _so(v, md, lo=None, hi=None):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return md
    if not np.isfinite(v):
        return md
    if lo is not None:
        v = max(lo, min(hi, v))
    return v


def lam_sach_mat_na(ds):
    """Kiểm tra mặt nạ gửi từ giao diện / đọc từ phiên chỉnh; bỏ mục sai."""
    kq = []
    for m in (ds if isinstance(ds, list) else [])[:12]:
        if not isinstance(m, dict) or m.get("loai") not in LOAI_MAT_NA:
            continue
        ts_l = {}
        for k, v in (m.get("ts") or {}).items():
            if k in K_MAT_NA:
                ts_l[k] = _so(v, ca.MAC_DINH[k])
        co = []
        for n in (m.get("co") or [])[:400]:
            if not isinstance(n, dict):
                continue
            d = [[_so(a, 0, -1, 2), _so(b, 0, -1, 2)] for a, b in (n.get("d") or [])[:2000]
                 if isinstance(a, (int, float)) and isinstance(b, (int, float))]
            if d:
                co.append({"d": d, "r": _so(n.get("r"), 0.02, 0.001, 0.5), "xoa": 1 if n.get("xoa") else 0,
                           "cung": _so(n.get("cung"), 0.5, 0, 1)})
        kq.append({"id": str(m.get("id") or len(kq))[:40], "ten": str(m.get("ten") or "")[:60], "loai": m["loai"],
                   "mat": int(_so(m.get("mat"), -1)), "pham_vi": m.get("pham_vi") if m.get("pham_vi") in PHAM_VI else "ca",
                   "dao": 1 if m.get("dao") else 0, "mem": _so(m.get("mem"), 30, 0, 100),
                   "muc": _so(m.get("muc"), 100, 0, 100), "an": 1 if m.get("an") else 0, "co": co, "ts": ts_l})
    return kq


_doc_goc = ca.doc_tham_so


def doc_tham_so_mo_rong(d):
    """ca.doc_tham_so + giữ danh sách mặt nạ + áp 'tắt nhóm'."""
    p = _doc_goc(d)
    d = d if isinstance(d, dict) else {}
    mn = lam_sach_mat_na(d.get("mat_na"))
    if mn:
        p["mat_na"] = mn
    if d.get("cat_bo_qua"):
        p["cat_bo_qua"] = 1
    if d.get("xem_goc_hinh"):          # đang tô / bấm trên ảnh: xem đúng hình học ảnh gốc (không cắt, xoay, uốn dáng)
        p["xem_goc_hinh"] = 1
    xoa = xtm.lam_sach(d.get("xoa"))
    if xoa:
        p["xoa"] = xoa
    tn = [x for x in (d.get("tat_nhom") or []) if isinstance(x, str) and x in khoa_nhom()]
    if tn:
        for nhom in tn:
            for k in khoa_nhom()[nhom]:
                p[k] = copy.deepcopy(ca.MAC_DINH[k])
                for c in (p.get("nhom") or {}).values():
                    c.get("rieng", {}).pop(k, None)
        p["tat_nhom"] = tn
    return p


# ===================== mặt nạ =====================
def _mat_na_nguoi_cu(mats, W, H, loai, chi_so=-1):
    """Cách cũ: ghép phân vùng đầu-vai (seg) và cả thân (seg_than) của lõi (viền thô, cắt vuông ở khung)."""
    ds = mats if chi_so < 0 else ([mats[chi_so]] if 0 <= chi_so < len(mats) else [])
    m = np.zeros((H, W), np.float32)
    for khoa in ("seg", "seg_than"):
        m = np.maximum(m, ca._ghep_mat_na(ds, khoa, loai, W, H))
    return m


def _mat_na_nguoi(mats, W, H, loai, chi_so=-1):
    """Mặt nạ người 0..1. Có Apple Vision: vùng người chi tiết + chia đúng từng người (mat_na_ai);
    Da / Tóc / Quần áo = lớp của phân vùng selfie cắt theo viền người đó. Không có Vision: cách cũ."""
    anh = getattr(_TL, "goc", None)
    kq = None
    if ma is not None and anh is not None and mats:
        try:
            kq = ma.nguoi(anh, mats, ca._ghep_mat_na, W, H)
        except Exception as e:
            ma._LOI["nguoi"] = str(e)
    if kq is None:
        return _mat_na_nguoi_cu(mats, W, H, loai, chi_so)
    nhom, nhan = kq
    if chi_so >= 0:
        nguoi = nhom * cv2.GaussianBlur((nhan == chi_so).astype(np.float32), (0, 0), max(1.0, max(W, H) / 1600))
    else:
        nguoi = nhom
    if tuple(loai) == PHAM_VI["ca"]:
        return nguoi.astype(np.float32)
    phan = _mat_na_nguoi_cu(mats, W, H, loai, chi_so)
    return (phan * nguoi).astype(np.float32)


def _ve_co(co, W, H, them=None):
    """Nét cọ (toạ độ 0..1 theo ảnh) thêm / xoá lần lượt theo đúng thứ tự tô lên mặt nạ 'them'."""
    them = np.zeros((H, W), np.float32) if them is None else them.copy()
    canh = max(W, H)
    for n in co:
        lop = np.zeros((H, W), np.float32)
        r = max(1, int(round(n["r"] * canh)))
        pts = [(int(round(x * W)), int(round(y * H))) for x, y in n["d"]]
        for a, b in zip(pts, pts[1:] or pts):
            cv2.line(lop, a, b, 1.0, thickness=2 * r, lineType=cv2.LINE_AA)
        for a in pts[:1] + pts[-1:]:
            cv2.circle(lop, a, r, 1.0, -1, lineType=cv2.LINE_AA)
        if n["cung"] < 1:          # cọ mềm: viền nhoè theo độ mềm của nét
            s = r * (1 - n["cung"]) * 0.5
            if s > 0.5:
                lop = cv2.GaussianBlur(lop, (0, 0), s)
        them = them * (1 - lop) if n["xoa"] else np.maximum(them, lop)
    return them


def mat_na_anh(m, mats, W, H):
    """Một mặt nạ đã làm sạch -> mảng 0..1 (H, W). Phần cọ tô được cộng / trừ sau mặt nạ AI."""
    if m["loai"] == "nguoi":
        a = _mat_na_nguoi(mats, W, H, PHAM_VI[m["pham_vi"]])
    elif m["loai"] == "mot":
        a = _mat_na_nguoi(mats, W, H, PHAM_VI[m["pham_vi"]], m["mat"])
    elif m["loai"] == "nen":
        a = 1.0 - _mat_na_nguoi(mats, W, H, PHAM_VI["ca"])
    else:
        a = np.zeros((H, W), np.float32)
    if m["loai"] != "co" and m["mem"] > 0:          # làm mềm viền mặt nạ AI (phân vùng có răng cưa nhỏ)
        a = cv2.GaussianBlur(a, (0, 0), max(W, H) * 0.004 * m["mem"] / 30)
    if m["co"]:
        a = _ve_co(m["co"], W, H, a)
    if m["dao"]:
        a = 1.0 - a
    return np.clip(a * (m["muc"] / 100.0), 0, 1).astype(np.float32)


def ap_mat_na(out, ds, mats):
    """Chồng lần lượt từng mặt nạ: ảnh đã chỉnh tổng thể -> chỉnh riêng vùng mặt nạ -> trộn theo mặt nạ."""
    H, W = out.shape[:2]
    for m in ds:
        if m["an"] or not m["ts"]:
            continue
        lp = _doc_goc(m["ts"])
        moi, _ = _mau_sac_goc(out, lp)
        if moi is out:
            continue
        a = mat_na_anh(m, mats, W, H)
        if a.max() <= 0:
            continue
        a = a[..., None]
        out = (out.astype(np.float32) * (1 - a) + moi.astype(np.float32) * a + 0.5).clip(0, 255).astype(np.uint8)
    return out


_mau_sac_goc = ca.mau_sac


def mau_sac_lop(img, p):
    out, tt = _mau_sac_goc(img, p)
    pc = getattr(_TL, "pc", None)       # [MAU-09] phong cách học: sau màu tổng thể, TRƯỚC mặt nạ / da / cắt xoay
    if pc is not None:
        _TL.pc = None                   # chỉ áp 1 lần cho lần dựng này (các phép đo khác cũng gọi bước màu)
        try:
            out = pc(out)
        except Exception as e:
            _TL.loi_pc = str(e)
            tt = (tt + f" | Lỗi phong cách: {e}").strip(" |")
    ds = p.get("mat_na")
    if ds:
        out = ap_mat_na(out, ds, getattr(_TL, "mats", None) or [])
        tt = (tt + f" · {sum(1 for m in ds if not m['an'])} mặt nạ").strip(" ·")
    return out, tt


_lut_goc = ca._ap_lut3d
_LUONG_LUT = ThreadPoolExecutor(8)


def _lut_dai(f, lut, muc):
    """Đúng phép nội suy 3 chiều của lõi (cùng thứ tự cộng -> kết quả y hệt từng bit), nhưng lấy ô bảng màu bằng MỘT
    chỉ số phẳng (np.take) thay cho 3 chỉ số – nhanh gấp đôi."""
    N = lut.shape[0]
    L = lut.reshape(-1, 3)
    P = np.clip(f, 0, 1) * (N - 1)
    i0 = np.clip(P.astype(np.int32), 0, N - 2)
    t = P - i0
    goc = (i0[..., 0] * N + i0[..., 1]) * N + i0[..., 2]
    out = np.zeros_like(f)
    for dx in (0, 1):
        wx = t[..., 0] if dx else 1 - t[..., 0]
        for dy in (0, 1):
            wy = wx * (t[..., 1] if dy else 1 - t[..., 1])
            for dz in (0, 1):
                w = wy * (t[..., 2] if dz else 1 - t[..., 2])
                out += w[..., None] * np.take(L, goc + (dx * N + dy) * N + dz, axis=0)
    return out if muc == 1 else f + (out - f) * muc


def _ap_lut3d_an_toan(f, lut, muc=1.0):
    """Độ mạnh mẫu > 100% làm bảng màu ngoại suy ra vài giá trị âm -> lũy thừa 2,2 sinh NaN (điểm ảnh hỏng).
    Chặn giá trị âm; với độ mạnh ≤ 100% kết quả y hệt lõi.
    Áp bảng màu là bước chậm nhất khi xem (0,45 s ở 1800 px): chia dải cho 8 luồng (numpy nhả GIL) -> ~0,05 s."""
    if f.ndim != 3 or f.shape[0] < 128:
        return np.maximum(_lut_goc(f, lut, muc), 0)
    out = np.empty(f.shape, np.result_type(f.dtype, lut.dtype))
    h = f.shape[0]
    b = max(64, min(256, -(-h // 8)))            # dải ≤ 256 dòng: ảnh 24 MP không tốn thêm RAM

    def lam(y):
        out[y:y + b] = _lut_dai(f[y:y + b], lut, muc)
    list(_LUONG_LUT.map(lam, range(0, h, b)))
    return np.maximum(out, 0)


def lap_vao_loi():
    """Gắn các lớp vào lõi (gọi một lần lúc khởi động)."""
    ca.doc_tham_so = doc_tham_so_mo_rong
    ca.mau_sac = mau_sac_lop
    ca._ap_lut3d = _ap_lut3d_an_toan


def dat_mats(mats, goc=None):
    """mats + ảnh GỐC (chưa chỉnh màu) của lần chỉnh đang chạy trong luồng này – mặt nạ AI tính trên ảnh gốc."""
    _TL.mats = mats
    _TL.goc = goc


def lop_do_png(m, mats, W, H):
    """Ảnh PNG trong suốt: vùng mặt nạ tô đỏ (để thấy rõ đang chỉnh vùng nào)."""
    a = mat_na_anh(dict(m, muc=100), mats, W, H)
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., 2] = 235
    rgba[..., 1] = 40
    rgba[..., 0] = 50
    rgba[..., 3] = (a * 120).astype(np.uint8)
    return cv2.imencode(".png", rgba)[1].tobytes(), float(a.mean())


# ===================== dò giá trị thanh trượt =====================
BUOC = {"nhiet_do_k": (400, 100, 25), "sac_thai": (12, 4, 1), "phoi_sang": (0.3, 0.1, 0.05),
        "do_tuoi": (10, 3, 1), "bao_hoa": (10, 3, 1)}
BUOC_MD = (16, 5, 1)
K_WB = ["nhiet_do_k", "sac_thai"]
K_TONG = ["phoi_sang", "tuong_phan", "do_choi", "vung_sang", "vung_toi", "mau_trang", "mau_den"]


def _gioi_han(k):
    for t in ca.GIAO_DIEN:
        for s in t["sections"]:
            for it in s["items"]:
                if it.get("k") == k and it.get("t") == "slider":
                    return it["min"], it["max"]
    return -100, 100


def _lam_tron(k, v):
    if k == "nhiet_do_k":
        return float(round(v / 25) * 25)
    if k == "phoi_sang":
        return round(v * 20) / 20
    return float(round(v))


def do_tim(p0, khoa, sai_so, so_vong=8):
    """Dò mẫu (pattern search) trên các khoá 'khoa', bắt đầu từ p0; sai_so(p) -> số càng nhỏ càng tốt.
    Bước lớn được đi nhiều vòng (đi xa được khi ảnh lệch màu nhiều), bước nhỏ chỉ tinh chỉnh."""
    p = dict(p0)
    tot = sai_so(p)
    for cap in range(3):
        for _ in range(so_vong * 4 if cap == 0 else so_vong):
            doi = False
            for k in khoa:
                lo, hi = _gioi_han(k)
                b = BUOC.get(k, BUOC_MD)[cap]
                for huong in (1, -1):
                    v = _lam_tron(k, min(hi, max(lo, p[k] + huong * b)))
                    if v == p[k]:
                        continue
                    q = dict(p)
                    q[k] = v
                    e = sai_so(q)
                    if e < tot - 1e-6:
                        p, tot, doi = q, e, True
                        break
            if not doi:
                break
    return p, tot


def _lab(bgr):
    return cv2.cvtColor(bgr.astype(np.float32) / 255.0, cv2.COLOR_BGR2LAB)


def ap_dung_tu_dong(nho, p, nhom="tat_ca"):
    """Biến chế độ Tự động của lõi thành giá trị thanh trượt cụ thể.
    nhom: 'tat_ca' (cân trắng + tông + độ tươi), 'wb' (chỉ cân trắng), 'tong' (chỉ tông sáng)."""
    p = dict(p, che_do=0)
    dich = _lab(_mau_sac_goc(nho, dict(p, che_do=1))[0])
    w = {"tat_ca": (1, 1, 1), "wb": (0, 1, 1), "tong": (1, 0.15, 0.15)}[nhom]
    khoa = {"tat_ca": K_WB + K_TONG, "wb": K_WB, "tong": K_TONG}[nhom]
    if nhom == "tat_ca":
        p["do_tuoi"] = min(100.0, p["do_tuoi"] + 10)      # tự động của lõi = độ tươi +10 đúng như thanh độ tươi

    def sai_so(q):
        lab = _lab(_mau_sac_goc(nho, q)[0])
        d = np.abs(lab - dich).mean(axis=(0, 1))
        return float(w[0] * d[0] + w[1] * d[1] + w[2] * d[2])
    e0 = sai_so(p)
    q, e = do_tim(p, khoa, sai_so)
    return {k: q[k] for k in khoa + (["do_tuoi"] if nhom == "tat_ca" else [])}, round(e0, 2), round(e, 2)


def ong_hut_trang(nho, p, x, y, ban_kinh=3, nen=None):
    """Tìm nhiệt độ + sắc thái để điểm (x, y) (0..1) thành trung tính (a* = b* = 0).
    nen: ảnh nền đã chỉnh tổng thể khi dùng ống hút trong mặt nạ (p là thông số riêng của mặt nạ)."""
    H, W = nho.shape[:2]
    cx, cy = int(min(W - 1, max(0, x * W))), int(min(H - 1, max(0, y * H)))
    y0, y1, x0, x1 = max(0, cy - ban_kinh), cy + ban_kinh + 1, max(0, cx - ban_kinh), cx + ban_kinh + 1
    goc = nho if nen is None else nen
    vung_goc = goc[y0:y1, x0:x1]
    L = float(_lab(vung_goc)[..., 0].mean())
    if L < 8 or L > 98:
        return None, "Điểm chọn quá tối hoặc cháy sáng – hãy bấm vào vùng trắng / xám có chi tiết."

    def sai_so(q):
        o = _mau_sac_goc(goc, q)[0][y0:y1, x0:x1]
        lab = _lab(o).mean(axis=(0, 1))
        return float(lab[1] ** 2 + lab[2] ** 2)
    q, e = do_tim(dict(p, che_do=0) if nen is None else dict(p), K_WB, sai_so)
    return {k: q[k] for k in K_WB}, f"Đã cân trắng theo điểm chọn (sai lệch màu còn {np.sqrt(e):.1f})"


# ===================== phối màu nhiều ảnh =====================
def thong_ke(bgr, mn=None):
    lab = _lab(bgr).reshape(-1, 3)
    if mn is not None:
        w = mn.reshape(-1) > 0.5
        if w.sum() < 200:
            return None
        lab = lab[w]
    return np.concatenate([lab.mean(axis=0), lab.std(axis=0)])


def _kc_thong_ke(a, b):
    # trung bình L a b quan trọng nhất; độ lệch (tương phản / độ rực) nhẹ hơn
    return float(np.abs(a[:3] - b[:3]).sum() + 0.5 * np.abs(a[3:] - b[3:]).sum())


K_PHOI = ["nhiet_do_k", "sac_thai", "phoi_sang", "tuong_phan", "bao_hoa"]


def phoi_tong_the(nho, p, chuan):
    """Dò thông số tổng thể của ảnh đích để thống kê màu khớp ảnh chuẩn (chuan = thong_ke của ảnh chuẩn)."""
    p = dict(p)

    def sai_so(q):
        return _kc_thong_ke(thong_ke(mau_sac_lop(nho, q)[0]), chuan)
    e0 = sai_so(p)
    q, e = do_tim(p, K_PHOI, sai_so)
    return {k: q[k] for k in K_PHOI}, round(e0, 2), round(e, 2)


def phoi_phong_nen(nho, p, mats, chuan_nen):
    """Phông nền của ảnh đích -> mặt nạ 'Phối phông nền' với thông số riêng khớp phông nền ảnh chuẩn."""
    H, W = nho.shape[:2]
    dat_mats(mats, nho)
    nen_anh = mau_sac_lop(nho, p)[0]            # kết quả hiện tại (tổng thể + mặt nạ khác)
    m_nen = 1.0 - _mat_na_nguoi(mats, W, H, PHAM_VI["ca"])
    if thong_ke(nen_anh, m_nen) is None:
        return None, "Ảnh không có đủ vùng phông nền (hoặc chưa nhận diện được người)."
    base = _doc_goc({})

    def sai_so(q):
        o = _mau_sac_goc(nen_anh, q)[0]
        return _kc_thong_ke(thong_ke(o, m_nen), chuan_nen)
    q, e = do_tim(base, ["nhiet_do_k", "sac_thai", "phoi_sang", "bao_hoa"], sai_so)
    return {k: q[k] for k in ["nhiet_do_k", "sac_thai", "phoi_sang", "bao_hoa"] if q[k] != base[k]}, round(e, 2)


# ===================== thông số chụp =====================
def exif(duong):
    """ISO, tiêu cự, khẩu độ, tốc độ, máy ảnh. Dùng ImageIO của macOS (đọc được RAW), không có thì dùng Pillow."""
    kq = {}
    try:
        from Foundation import NSURL
        from Quartz import CGImageSourceCopyPropertiesAtIndex, CGImageSourceCreateWithURL
        src = CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(duong), None)
        pr = CGImageSourceCopyPropertiesAtIndex(src, 0, None) if src else None
        if pr:
            ex, tf = pr.get("{Exif}") or {}, pr.get("{TIFF}") or {}
            iso = ex.get("ISOSpeedRatings")
            kq = {"iso": int(iso[0]) if iso else None, "tieu_cu": ex.get("FocalLength"), "khau": ex.get("FNumber"),
                  "toc_do": ex.get("ExposureTime"), "may": tf.get("Model"), "ngay": ex.get("DateTimeOriginal")}
    except Exception:
        kq = {}
    kq = {k: v for k, v in kq.items() if v is not None}
    if len(kq) < 5:              # ImageIO bỏ qua vài kiểu ghi thẻ -> bổ sung từ Pillow (đọc được JPEG / TIFF)
        q = kq
        try:
            from PIL import Image
            with Image.open(duong) as im:
                e = im.getexif()
                ex = e.get_ifd(0x8769)
                iso = ex.get(0x8827)
                kq = {"iso": int(iso[0] if isinstance(iso, tuple) else iso) if iso else None,
                      "tieu_cu": float(ex[0x920A]) if 0x920A in ex else None,
                      "khau": float(ex[0x829D]) if 0x829D in ex else None,
                      "toc_do": float(ex[0x829A]) if 0x829A in ex else None,
                      "may": e.get(0x0110), "ngay": ex.get(0x9003)}
        except Exception:
            kq = {}
        kq = dict({k: v for k, v in kq.items() if v is not None}, **q)
    kq = {k: (float(v) if isinstance(v, (int, float)) and k != "iso" else v) for k, v in kq.items() if v is not None}
    if "toc_do" in kq:
        t = kq["toc_do"]
        kq["toc_do_chu"] = f"1/{round(1 / t)} s" if 0 < t < 0.5 else f"{t:g} s"
    return kq
