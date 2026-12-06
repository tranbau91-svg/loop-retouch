#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
loi_chinh_anh.py - LÕI XỬ LÝ ẢNH của Loop Retouch (bản sao độc lập, sao chép từ chinh_anh.py ngày 26/10/2026 để
học tính năng; không liên kết và không ghi gì vào thư mục /Volumes/SAMSUNG DO/2 CONG CU SU KIEN/IN LAY LIEN).

chinh_anh.py - Phần mềm chỉnh ảnh kiểu Evoto / Lightroom (histogram, cơ bản, đường cong, HSL, phân loại màu...),
chạy trên Mac qua trình duyệt.

Chạy:  python3 chinh_anh.py   -> trình duyệt tự mở http://localhost:8765
Cần:   pip3 install "opencv-contrib-python<5" numpy mediapipe
       (không có mediapipe vẫn chạy, nhưng tắt các thanh Khuôn mặt / Mắt & Răng / Quầng thâm)
"""
import os, sys, urllib.request
import numpy as np
import lut_min  # [EVO-07]
import cv2

# ===================== GIAO DIỆN & THÔNG SỐ =====================
# Mỗi thẻ (tab) gồm các mục (section); mỗi mục gồm các điều khiển. Từ đây tạo luôn bảng giá trị mặc định.
def _s(k, nhan, mn, mx, md=0, buoc=1, dv="", lm=False, nen=None):
    return {"t": "slider", "k": k, "nhan": nhan, "min": mn, "max": mx, "md": md, "buoc": buoc, "dv": dv, "lm": lm, "nen": nen}


_NEN_K = "linear-gradient(90deg,#3b7bd9,#cfd8e6,#e8c46a)"
_NEN_TINT = "linear-gradient(90deg,#3fae4a,#d6d6d6,#c845c8)"
MAU_HSL = [("do", "Đỏ", 0), ("cam", "Cam", 30), ("vang", "Vàng", 60), ("la", "Xanh lá", 120),
           ("ngoc", "Xanh lá nhạt", 180), ("lam", "Xanh dương", 225), ("tim", "Tím", 270), ("hong", "Hồng sẫm", 315)]
MAU_CHON_LOC = [("do", "Đỏ", "#e5484d"), ("vang", "Vàng", "#f5d33f"), ("la", "Xanh lá", "#2fb35b"),
                ("ngoc", "Xanh lơ", "#36cfd9"), ("lam", "Xanh dương", "#3b82f6"), ("hong", "Hồng sẫm", "#d946ef"),
                ("trang", "Trắng", "#ffffff"), ("trung", "Trung tính", "#6b7280"), ("den", "Đen", "#000000")]
KENH = ["rgb", "r", "g", "b"]

GIAO_DIEN = [
    {"tab": "Màu sắc", "sections": [
        {"title": "Màu mẫu", "items": [
            {"t": "ghi", "id": "mauInfo"},
            _s("hoc_muc", "Độ mạnh của mẫu", 0, 200, 100),
            _s("lut_min", "Mịn chỗ gãy của bảng màu (da)", 0, 100, 100),   # [EVO-07]
            {"t": "bat", "k": "hoc_can_sang", "nhan": "Tự cân sáng ảnh về giống ảnh mẫu trước khi áp", "md": 1}]},
        {"title": "Cơ bản", "items": [
            {"t": "chon", "k": "che_do", "nhan": "Tùy chỉnh", "chon": ["Gốc ảnh", "Tự động"], "md": 0},
            {"t": "ghi", "id": "tomTat"},
            _s("nhiet_do_k", "Nhiệt độ màu (5000 = giữ nguyên)", 2000, 12000, 5000, 50, "K", nen=_NEN_K),
            _s("sac_thai", "Sắc thái", -150, 150, 0, 1, nen=_NEN_TINT),
            _s("phoi_sang", "Phơi sáng", -5, 5, 0, 0.05, " EV"),
            _s("tuong_phan", "Tương phản", -100, 100),
            _s("do_choi", "Độ chói", -100, 100),
            _s("vung_sang", "Vùng sáng", -100, 100),
            _s("vung_toi", "Vùng tối", -100, 100),
            _s("mau_trang", "Trắng", -100, 100),
            _s("mau_den", "Đen", -100, 100),
            _s("hdr_ai", "AI cân sáng cục bộ (HDR: nâng vùng tối, giữ trắng & tương phản)", 0, 100, 0)]},
        {"title": "Ưu tiên", "items": [
            _s("ket_cau", "Kết cấu", -100, 100),
            _s("do_ro", "Độ nét (độ rõ)", -100, 100),
            _s("khu_suong", "Khử sương mù", -100, 100),
            _s("do_tuoi", "Độ tươi", -100, 100),
            _s("bao_hoa", "Độ bão hoà", -100, 100)]},
        {"title": "Mức độ (Levels)", "items": [{"t": "muc_do"}]},
        {"title": "Đường cong", "items": [
            {"t": "duong_cong"},
            _s("dc_sang", "Vùng sáng", -100, 100),
            _s("dc_mau_sang", "Chỉnh màu sáng", -100, 100),
            _s("dc_mau_toi", "Chỉnh màu tối", -100, 100),
            _s("dc_toi", "Vùng tối", -100, 100)]},
        {"title": "HSL", "items": [{"t": "hsl"}]},
        {"title": "Phân loại màu sắc", "items": [
            {"t": "banh_xe"},
            _s("cg_tron", "Pha trộn", 0, 100, 50),
            _s("cg_can", "Cân bằng", -100, 100)]},
        {"title": "Màu sắc chọn lọc", "items": [{"t": "chon_loc"}]},
        {"title": "Hiệu chỉnh màu", "items": [
            {"t": "nho", "nhan": "Đỏ cơ bản"},
            _s("cal_do_h", "Hue", -100, 100, nen="linear-gradient(90deg,#d946ef,#ef4444,#f97316)"),
            _s("cal_do_s", "Độ bão hoà", -100, 100, nen="linear-gradient(90deg,#b0a0a0,#ef4444)"),
            {"t": "nho", "nhan": "Xanh lá cơ bản"},
            _s("cal_la_h", "Hue", -100, 100, nen="linear-gradient(90deg,#eab308,#22c55e,#22d3ee)"),
            _s("cal_la_s", "Độ bão hoà", -100, 100, nen="linear-gradient(90deg,#9aa59a,#16a34a)"),
            {"t": "nho", "nhan": "Xanh lam cơ bản"},
            _s("cal_lam_h", "Hue", -100, 100, nen="linear-gradient(90deg,#22d3ee,#3b82f6,#8b5cf6)"),
            _s("cal_lam_s", "Độ bão hoà", -100, 100, nen="linear-gradient(90deg,#9a9fb0,#2563eb)")]},
    ]},
    {"tab": "Học màu", "sections": [{"title": "Học màu từ ảnh mẫu", "items": [{"t": "hoc_mau"}]}]},
    {"tab": "Chi tiết", "sections": [
        {"title": "Chi tiết", "items": [
            _s("kn_canh", "Khử nhiễu giữ cạnh (làm sạch hạt sạn)", 0, 100, 0),
            {"t": "bat", "k": "khu_nhieu_nc", "nhan": "Khử nhiễu màu nâng cao (chậm hơn)", "md": 0},
            _s("do_sac_net", "Độ sắc nét", 0, 150, 0),
            _s("net_ban_kinh", "Bán kính làm nét", 0.5, 3, 1.0, 0.1, " px"),
            _s("net_nguong", "Mặt nạ làm nét (chỉ làm nét viền rõ, bỏ qua da & vùng phẳng)", 0, 100, 0),
            _s("khu_nhieu_hat", "Khử nhiễu hạt", 0, 100, 0),
            _s("giam_nhieu_mau", "Giảm nhiễu màu", 0, 100, 0)]},
        {"title": "Máy in & xuất file", "items": [{"t": "may_in"}]},
        {"title": "Nhiễu hạt", "items": [_s("nhieu_hat", "Tổng thể độ trong của nhiễu hạt", 0, 100, 0)]},
        {"title": "Hiệu chỉnh ống kính", "items": [
            {"t": "ghi", "text": "Chỉnh tay. Chưa có hồ sơ ống kính tự động (cần thư viện lensfun)."},
            _s("meo_hinh", "Hiệu chỉnh méo hình", -100, 100),
            _s("lam_sang_goc", "Bù tối góc ống kính", -100, 100)]},
    ]},
    {"tab": "Nhận diện", "sections": [{"title": "Nhận diện người", "items": [{"t": "nhan_dien"}]}]},
    {"tab": "Da", "sections": [{"title": "Da", "items": [
        _s("xoa_mun", "Xóa mụn, đốm", 0, 100, 0), _s("min_da", "Mịn da", 0, 100, 0),
        _s("xoa_nhan_da", "Xoá nếp nhăn (đuôi mắt, trán, dưới mắt)", 0, 100, 0),
        _s("da_evoto", "AI da kiểu EVOTO (lọc nhiễu giữ vân, nét mắt, mi, mày, môi)", 0, 100, 0),
        _s("van_da", "Giữ vân da", 0, 100, 55), _s("dong_bo_da", "Đồng bộ tông da", 0, 100, 0),
        _s("sang_mat", "Cân sáng mặt (tự động)", 0, 100, 0), _s("sang_da", "Da sáng", -100, 100),
        _s("hong_da", "Da hồng hào", -100, 100), _s("bong_dau", "Giảm bóng dầu", 0, 100, 0),
        _s("quang_tham", "Quầng thâm", 0, 100, 0, lm=True), _s("bong_mat", "Bọng mắt", 0, 100, 0, lm=True),
        _s("khoi_sang", "Tạo khối – vùng sáng (trán, sống mũi, gò má, cằm)", 0, 100, 0, lm=True),
        _s("khoi_toi", "Tạo khối – vùng tối (viền hàm, dưới gò má, thái dương)", 0, 100, 0, lm=True),
        _s("da_than", "Mịn da cổ, vai, tay (cần phân vùng)", 0, 100, 0)]},
        {"title": "Tóc (cần phân vùng)", "items": [
            _s("toc_muot", "Mượt tóc", 0, 100, 0), _s("toc_dam", "Tóc đậm & có độ bóng", 0, 100, 0),
            _s("che_hoi", "Che chân tóc thưa / da đầu lộ", 0, 100, 0, lm=True),
            {"t": "ghi", "text": "Phủ màu tóc lân cận lên chỗ da đầu lộ ra (tóc thưa, đỉnh đầu, chân tóc). Không mọc thêm tóc cho đầu hói hoàn toàn."}]},
        {"title": "AI phục hồi khuôn mặt (thử nghiệm)", "items": [
            {"t": "ai_gfpgan"},
            _s("phuc_hoi", "Mức phục hồi khuôn mặt (GFPGAN)", 0, 100, 0, lm=True)]}]},
    {"tab": "Khuôn mặt", "sections": [{"title": "Khuôn mặt", "items": [
        _s("thon_mat", "Thon mặt", -100, 100, lm=True), _s("v_line", "Gọt cằm V-line", -100, 100, lm=True),
        _s("dai_cam", "Độ dài cằm", -100, 100, lm=True), _s("mat_to", "Mắt to", -100, 100, lm=True),
        _s("thon_mui", "Thon mũi", -100, 100, lm=True), _s("co_mieng", "Cỡ miệng", -100, 100, lm=True),
        {"t": "ghi", "text": "Áp dụng cho tất cả khuôn mặt trong ảnh. Nên chỉnh nhẹ (±30) để giữ tự nhiên."}]}]},
    {"tab": "Mắt & Răng", "sections": [{"title": "Mắt & Răng", "items": [
        _s("mat_sang", "Sáng mắt", 0, 100, 0, lm=True), _s("trang_mat", "Lòng trắng / bớt gân đỏ", 0, 100, 0, lm=True),
        _s("net_mat", "Làm nét mắt", 0, 100, 0, lm=True), _s("trang_rang", "Trắng răng", 0, 100, 0, lm=True),
        _s("mi_dam", "Mi & viền mắt đậm", 0, 100, 0, lm=True), _s("trong_den", "Tròng đen rõ", 0, 100, 0, lm=True),
        {"t": "nho", "nhan": "Môi"},
        _s("mau_moi", "Độ đậm màu môi", -100, 100, 0, lm=True), _s("moi_do", "Môi đỏ hồng hơn", 0, 100, 0, lm=True),
        _s("vien_moi", "Viền môi rõ", 0, 100, 0, lm=True)]}]},
    {"tab": "Dáng", "sections": [{"title": "Dáng người", "items": [
        _s("keo_chan", "Kéo chân", 0, 12, 0, 0.5, "%"), _s("thon_nguoi", "Thon người", 0, 100, 0),
        {"t": "nho", "nhan": "Quần áo (cần phân vùng)"},
        _s("xoa_nhan", "Xoá nhăn quần áo", 0, 100, 0),
        {"t": "bat", "k": "xoa_nhan_bo_trang", "nhan": "Giữ nguyên nếp váy cưới & đồ trắng", "md": 1},
        {"t": "ghi", "text": "Làm phẳng nếp nhăn mềm trên vải, giữ đường may, hoa văn, vân vải. Nếp gấp lớn của váy cưới vẫn được giữ."},
        {"t": "ghi", "text": "Thon người dùng cho ảnh đứng toàn thân. Ảnh nhóm đông nên để dưới 40."}]}]},
    {"tab": "Cắt & Xoay", "sections": [{"title": "Cắt & Xoay", "items": [
        {"t": "ghi", "id": "goiYXoay"},
        _s("xoay", "Xoay", -15, 15, 0, 0.1, "°"), _s("phong", "Phóng to", 100, 200, 100, 1, "%"),
        _s("dich_ngang", "Dịch khung ngang", -100, 100), _s("dich_doc", "Dịch khung dọc", -100, 100)]}]},
]


def _tao_mac_dinh():
    md = {}
    for tab in GIAO_DIEN:
        for sec in tab["sections"]:
            for it in sec["items"]:
                if "k" in it:
                    md[it["k"]] = it["md"]
    for ch in KENH:                                   # Mức độ: vào đen / trung tính / vào trắng / ra đen / ra trắng
        md.update({f"lv_{ch}_den": 0, f"lv_{ch}_trung": 0, f"lv_{ch}_trang": 255,
                   f"lv_{ch}_ra_den": 0, f"lv_{ch}_ra_trang": 255})
    md["duong_cong"] = {ch: [[0, 0], [255, 255]] for ch in KENH}
    for k, _, _ in MAU_HSL:
        md.update({f"hsl_h_{k}": 0, f"hsl_s_{k}": 0, f"hsl_l_{k}": 0})
    for k, _, _ in MAU_CHON_LOC:
        md.update({f"sc_{k}_c": 0, f"sc_{k}_m": 0, f"sc_{k}_y": 0, f"sc_{k}_k": 0})
    for v in ("toi", "trung", "sang"):
        md.update({f"cg_{v}_h": 0, f"cg_{v}_s": 0, f"cg_{v}_l": 0})
    md.update({"lut": "", "hoc_L_goc": 0, "hoc_bu_goc": 0, "hoc_d1": 0, "hoc_d2": 0, "hoc_d3": 0, "hoc_d4": 0})
    return md


MAC_DINH = _tao_mac_dinh()
CANH_DAI_IN = 2100

# ---- Nhóm khuôn mặt: mỗi nhóm có thể chỉnh da / khuôn mặt / mắt răng ở mức khác nhau ----
NHOM_MAT = [("tat_ca", "Tất cả"), ("co_dau", "Cô dâu"), ("chu_re", "Chú rể"), ("co_dau_chu_re", "Cô dâu & chú rể"),
            ("bo_me", "Bố mẹ hai bên"),
            ("nu", "Nữ"), ("nam", "Nam"), ("tre_em", "Trẻ em"), ("nu_lon", "Nữ lớn tuổi"), ("nam_lon", "Nam lớn tuổi")]
VAI = [("co_dau", "Cô dâu", "co_dau"), ("chu_re", "Chú rể", "chu_re"), ("cap_doi", "Cô dâu & chú rể", "co_dau_chu_re"),
       ("bo_me_co_dau", "Bố mẹ cô dâu", "bo_me"), ("bo_me_chu_re", "Bố mẹ chú rể", "bo_me"),
       ("bo_co_dau", "Bố cô dâu", "bo_me"), ("me_co_dau", "Mẹ cô dâu", "bo_me"),
       ("bo_chu_re", "Bố chú rể", "bo_me"), ("me_chu_re", "Mẹ chú rể", "bo_me")]
NHOM_CUA_VAI = {k: g for k, _, g in VAI}
TAB_MAT = ["Da", "Khuôn mặt", "Mắt & Răng"]
K_MAT = [it["k"] for t in GIAO_DIEN if t["tab"] in TAB_MAT for s in t["sections"] for it in s["items"] if "k" in it]
KHONG_NHAN_TONG = {"van_da"}          # "giữ vân da" không bị thanh trượt tổng làm giảm
MAC_DINH["nhom"] = {}


def nhom_cua_mat(p, f):
    """Nhóm áp dụng cho 1 khuôn mặt: vai đã đăng ký (cô dâu, chú rể, bố mẹ) -> nhóm gán tay -> Tất cả.
    Chỉ dùng nhóm nào đã được chỉnh riêng; chưa chỉnh thì theo Tất cả."""
    nhom = p.get("nhom") or {}
    for g in (NHOM_CUA_VAI.get(f.get("vai") or ""), f.get("nhom") or ""):
        if g and g in nhom and g != "tat_ca":
            return g
    return "tat_ca"


def tham_so_mat(p, f):
    nhom = p.get("nhom") or {}
    if not nhom:
        return p
    g = nhom_cua_mat(p, f)
    cfg = nhom.get(g) or {}
    rieng, tong = cfg.get("rieng") or {}, float(cfg.get("tong", 100)) / 100
    q = dict(p)
    for k in K_MAT:
        v = float(rieng.get(k, p[k]))
        q[k] = v if k in KHONG_NHAN_TONG else v * tong
    return q


# ---- Chỉ số điểm MediaPipe Face Mesh ----
OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
        148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
MAT_TRAI = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
MAT_PHAI = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]
MAY_TRAI = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
MAY_PHAI = [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
MOI_NGOAI = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
MOI_TRONG = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191]
GO_MA_TRAI = [132, 58, 172, 136, 150]
GO_MA_PHAI = [361, 288, 397, 365, 379]
HAM_TRAI = [172, 136, 150, 149, 176]
HAM_PHAI = [397, 365, 379, 378, 400]
CAM = [152, 148, 377, 176, 400]


def smoothstep(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def thu_nho(img, canh):
    h, w = img.shape[:2]
    s = canh / max(h, w)
    return cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else img


# ===================== NHẬN DIỆN MẶT =====================
try:
    _H1 = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    _H2 = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml")
except Exception:
    _H1 = _H2 = None


def mau_da(bgr):
    ycc = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    return cv2.bitwise_and(cv2.inRange(ycc, (40, 135, 85), (255, 175, 130)),
                           cv2.inRange(hsv, (0, 25, 50), (25, 200, 255)))


def tim_mat_haar(img):
    if _H1 is None:
        return []
    g = cv2.equalizeHist(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    a = _H1.detectMultiScale(g, 1.06, 5, minSize=(30, 30))
    b = _H2.detectMultiScale(g, 1.06, 3, minSize=(30, 30))
    kq = []
    for (x, y, w, h) in a:
        if not any(abs((x + w / 2) - (bx + bw / 2)) < w * 0.4 and abs((y + h / 2) - (by + bh / 2)) < h * 0.4
                   for bx, by, bw, bh in b):
            continue
        crop = img[y:y + h, x:x + w]
        xam = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        if mau_da(crop).mean() / 255 > 0.25 and xam.std() > 22 and (xam < 0.55 * xam.mean()).mean() > 0.04:
            kq.append({"box": [float(x), float(y), float(w), float(h)], "lm": None})
    if kq:
        med = np.median([f["box"][2] for f in kq])
        kq = [f for f in kq if 0.55 * med < f["box"][2] < 1.8 * med]
    return kq


MODEL = "face_landmarker.task"
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_landmarker/"
             "face_landmarker/float16/1/face_landmarker.task")
_LM = {"ok": None, "loi": "", "ghi": ""}


def _bo_landmarker(thu_muc):
    if _LM["ok"] is False:
        return None
    if _LM["ok"]:
        return _LM["mp"], _LM["lm"]
    try:
        import mediapipe as mp
        from mediapipe.tasks import python as mpp
        from mediapipe.tasks.python import vision
        path = os.path.join(thu_muc, MODEL)
        if not os.path.exists(path):
            print("Đang tải model nhận diện khuôn mặt (1 lần)...")
            try:
                urllib.request.urlretrieve(MODEL_URL, path)
            except Exception:
                import subprocess   # Python trên Mac hay lỗi chứng chỉ SSL -> dùng curl của hệ thống
                subprocess.run(["curl", "-fsSL", "-o", path, MODEL_URL], check=True, timeout=120)
        opt = vision.FaceLandmarkerOptions(
            base_options=mpp.BaseOptions(model_asset_path=path),
            running_mode=vision.RunningMode.IMAGE, num_faces=20,
            min_face_detection_confidence=0.5, min_face_presence_confidence=0.5)
        _LM.update(ok=True, mp=mp, lm=vision.FaceLandmarker.create_from_options(opt))
        return _LM["mp"], _LM["lm"]
    except Exception as e:
        ly_do = f"{type(e).__name__}: {e}"
        if isinstance(e, ImportError):
            ly_do = "chưa cài mediapipe cho Python này (" + sys.executable + ")"
        print("Không dùng được MediaPipe, chuyển sang nhận diện cơ bản:", ly_do)
        _LM["ok"] = False
        _LM["loi"] = ly_do
        try:
            p = os.path.join(thu_muc, MODEL)
            if os.path.exists(p) and os.path.getsize(p) < 100_000:
                os.remove(p)   # file tải dở
        except Exception:
            pass
        return None


def _mp_tren_vung(mp, lmk, rgb, x0, y0, x1, y1, co=480, blend=False):
    """Chạy MediaPipe trên 1 vùng, phóng vùng về ~480px để mặt đủ lớn cho bộ nhận diện."""
    crop = rgb[y0:y1, x0:x1]
    ch, cw = crop.shape[:2]
    if ch < 8 or cw < 8:
        return []
    s = co / max(ch, cw)
    nho = cv2.resize(crop, (max(1, round(cw * s)), max(1, round(ch * s))),
                     interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    with KHOA_AI:
        res = lmk.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(nho)))
    kq = []
    for i, lm in enumerate(res.face_landmarks):
        pts = np.array([[p.x * cw + x0, p.y * ch + y0] for p in lm], np.float32)
        bs = None
        if blend and getattr(res, "face_blendshapes", None):
            bs = {c.category_name: c.score for c in res.face_blendshapes[i]}
        kq.append((pts, bs))
    return kq


def tim_mat(img, thu_muc):
    """Trả về [{'box':[x,y,w,h], 'lm': np.array(N,2) hoặc None}] theo toạ độ img.
    Bộ nhận diện của MediaPipe chỉ bắt được mặt khá lớn trong khung, nên mặt nhỏ trong ảnh nhóm
    được tìm trước bằng Haar, rồi cắt riêng từng vùng mặt, phóng to và cho MediaPipe đặt điểm."""
    haar = []
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import vision_mat     # Apple Vision chia ô: tìm đủ mặt nhỏ trong ảnh nhóm
        if vision_mat.CO_VISION:
            haar = [{"box": f["box"], "lm": None} for f in vision_mat.tim_mat(img)]
    except Exception:
        haar = []
    if not haar:
        haar = tim_mat_haar(img)
    bo = _bo_landmarker(thu_muc)
    _LM["ghi"] = ""
    if bo is None:
        return haar
    mp, lmk = bo
    H, W = img.shape[:2]
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    tim_duoc = []
    con_lai = []
    for f in haar:
        x, y, w, h = f["box"]
        cx, cy, canh = x + w / 2, y + h / 2, 3.0 * max(w, h)
        x0, y0 = int(max(0, cx - canh / 2)), int(max(0, cy - canh / 2))
        x1, y1 = int(min(W, cx + canh / 2)), int(min(H, cy + canh / 2))
        ung = _mp_tren_vung(mp, lmk, rgb, x0, y0, x1, y1)
        if ung:
            pts = min((u[0] for u in ung), key=lambda p: np.hypot(*(p.mean(0) - [cx, cy])))
            if np.hypot(*(pts.mean(0) - [cx, cy])) < max(w, h):
                tim_duoc.append(pts)
                continue
        con_lai.append(f)
    tim_duoc += [u[0] for u in _mp_tren_vung(mp, lmk, rgb, 0, 0, W, H, co=1280)]   # ảnh cận mặt
    tat_ca = []
    for pts in tim_duoc:
        mn, mx = pts.min(0), pts.max(0)
        tat_ca.append({"box": [float(mn[0]), float(mn[1]), float(mx[0] - mn[0]), float(mx[1] - mn[1])], "lm": pts})
    tat_ca.sort(key=lambda f: -f["box"][2])
    giu = []
    for f in tat_ca + con_lai:      # mặt Haar không đặt được điểm vẫn giữ (chỉnh da, màu)
        cx, cy = f["box"][0] + f["box"][2] / 2, f["box"][1] + f["box"][3] / 2
        if all(np.hypot(cx - g["box"][0] - g["box"][2] / 2, cy - g["box"][1] - g["box"][3] / 2)
               > 0.5 * max(f["box"][2], g["box"][2]) for g in giu):
            giu.append(f)
    if not any(f["lm"] is not None for f in giu):
        _LM["ghi"] = f"MediaPipe đã chạy nhưng không đặt được điểm cho mặt nào (Haar tìm thấy {len(haar)} mặt)"
    return _mat_huu_han(_loc_mat_gia(img, giu, thu_muc))


def _mat_huu_han(mats):
    """Bỏ khung mặt có giá trị NaN / vô cực (bộ đặt điểm đôi khi trả về điểm hỏng) – một khung hỏng từng làm cả bước
    học ảnh lỗi "cannot convert float NaN to integer"; điểm mốc hỏng thì bỏ điểm mốc, giữ khung."""
    kq = []
    for f in mats or []:
        try:
            if not np.all(np.isfinite(np.asarray(f["box"], dtype=np.float64))):
                continue
            if f.get("lm") is not None and not np.all(np.isfinite(np.asarray(f["lm"], dtype=np.float64))):
                f = dict(f, lm=None)
        except (TypeError, ValueError, KeyError):
            continue
        kq.append(f)
    return kq


_YN = {}
# Các mô hình nhận diện mặt (YuNet, SFace, MediaPipe) là đối tượng dùng chung, KHÔNG an toàn khi 2 luồng gọi cùng lúc:
# học màu Evoto chạy nền + dựng ảnh xem trước cùng tìm mặt -> Loop Retouch sập (SIGSEGV trong FaceDetectorYN.detect,
# 02/12/2026). Mọi lần gọi mô hình đi qua khoá này.
import threading as _th
KHOA_AI = _th.RLock()


def _diem_yunet(img, box, thu_muc):
    """Điểm tin cậy YuNet (0..1) cho đúng vùng mặt này (cắt quanh mặt, đưa về ~160 px); 0 nếu không thấy."""
    if "det" not in _YN:
        try:
            _YN["det"] = cv2.FaceDetectorYN.create(_tim_model(thu_muc, YUNET), "", (320, 320), 0.3, 0.3, 20)
        except Exception:
            _YN["det"] = None
    det = _YN["det"]
    if det is None:
        return 1.0                                     # không có YuNet -> không dùng tiêu chí này
    H, W = img.shape[:2]
    x, y, w, h = box
    c = max(w, h, 1)
    cx, cy = x + w / 2, y + h / 2
    x0, y0 = int(max(0, cx - c * 1.2)), int(max(0, cy - c * 1.2))
    x1, y1 = int(min(W, cx + c * 1.2)), int(min(H, cy + c * 1.2))
    if x1 - x0 < 10 or y1 - y0 < 10:
        return 0.0
    s = 160 / c
    crop = cv2.resize(img[y0:y1, x0:x1], None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)
    with KHOA_AI:                                      # YuNet dùng chung: 2 luồng cùng detect -> sập (SIGSEGV)
        det.setInputSize((crop.shape[1], crop.shape[0]))
        _, fs = det.detect(crop)
    if fs is None:
        return 0.0
    gx, gy = (cx - x0) * s, (cy - y0) * s
    ok = [r for r in fs if np.hypot(r[0] + r[2] / 2 - gx, r[1] + r[3] / 2 - gy) < 80]
    return float(max(r[14] for r in ok)) if ok else 0.0


def _ti_le_da(img, box):
    """Tỉ lệ điểm có màu da (YCrCb) ở phần giữa khung mặt."""
    x, y, w, h = (int(round(v)) for v in box)
    c = img[max(0, y + h // 5):max(0, y + h * 4 // 5), max(0, x + w // 5):max(0, x + w * 4 // 5)]
    if c.size == 0:
        return 0.0
    ycc = cv2.cvtColor(c, cv2.COLOR_BGR2YCrCb)
    cr, cb = ycc[..., 1].astype(np.int16), ycc[..., 2].astype(np.int16)
    return float(((cr > 135) & (cr < 180) & (cb > 85) & (cb < 135)).mean())


def _loc_mat_gia(img, mats, thu_muc):
    """Bỏ 'mặt' nhận nhầm (tựa ghế mờ, hoa văn, bàn tay…): Apple Vision và cả MediaPipe có thể bị lừa.
    Bỏ khi (ít màu da < 0.5 VÀ YuNet < 0.9) hoặc (không đặt được điểm mốc VÀ YuNet < 0.6). Mặt thật dưới đèn màu
    vẫn được YuNet xác nhận cao nên không bị bỏ; bỏ nhầm mặt rất nhỏ ở hậu cảnh chỉ khiến mặt đó không được làm đẹp."""
    giu, bo = [], []
    for f in mats:
        yn = _diem_yunet(img, f["box"], thu_muc)
        da = _ti_le_da(img, f["box"])
        if (da < 0.5 and yn < 0.9) or (f["lm"] is None and yn < 0.6):
            bo.append(f)
        else:
            giu.append(f)
    if bo:
        _LM["ghi"] = (_LM.get("ghi", "") + f" Bỏ {len(bo)} mặt nhận nhầm.").strip()
    return giu


def doi_ty_le(mats, s):
    kq = []
    for f in mats:
        g = {k: v for k, v in f.items() if k not in ("box", "lm", "seg", "seg_than", "fp")}  # giữ vai, nhóm, đặc trưng mặt
        g.update(box=[v * s for v in f["box"]], lm=None if f["lm"] is None else f["lm"] * s)
        for kk in ("seg", "seg_than", "fp"):     # fp = phân vùng khuôn mặt chi tiết (mat_na_ai)
            if f.get(kk) is not None:
                x0, y0, x1, y1, m = f[kk]
                g[kk] = (x0 * s, y0 * s, x1 * s, y1 * s, m)
        kq.append(g)
    return kq


# ===================== NHẬN DIỆN NGƯỜI (cô dâu, chú rể, bố mẹ...) =====================
# Dùng 2 model mở của OpenCV Zoo: YuNet (tìm mặt, MIT) + SFace (đặc trưng khuôn mặt, Apache 2.0).
YUNET = ("face_detection_yunet_2023mar.onnx", "yunet",
         "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx")
SFACE = ("face_recognition_sface_2021dec.onnx", "sface",
         "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx")
NGUONG_GIONG = 0.363                  # độ giống (cosine) để coi là cùng một người - ngưỡng khuyến nghị của SFace
_NHAN = {"ok": None, "loi": ""}


def _tim_model(thu_muc, mo_ta):
    ten, tu_khoa, url = mo_ta
    duong = os.path.join(thu_muc, ten)
    if os.path.exists(duong) and os.path.getsize(duong) > 100_000:
        return duong
    for f in os.listdir(thu_muc):                       # model đã có sẵn từ script in đám cưới cũ
        if f.lower().endswith(".onnx") and tu_khoa in f.lower():
            return os.path.join(thu_muc, f)
    import subprocess
    subprocess.run(["curl", "-fsSL", "-o", duong, url], check=True, timeout=180)
    if os.path.getsize(duong) < 100_000:
        raise RuntimeError("tải model %s không trọn vẹn" % ten)
    return duong


def _bo_nhan_nguoi(thu_muc):
    if _NHAN["ok"] is False:
        return None
    if _NHAN["ok"]:
        return _NHAN["det"], _NHAN["rec"]
    try:
        det = cv2.FaceDetectorYN.create(_tim_model(thu_muc, YUNET), "", (320, 320), 0.6, 0.3, 20)
        rec = cv2.FaceRecognizerSF.create(_tim_model(thu_muc, SFACE), "")
        _NHAN.update(ok=True, det=det, rec=rec)
        return det, rec
    except Exception as e:
        _NHAN.update(ok=False, loi=f"{type(e).__name__}: {e}")
        print("Không bật được nhận diện người:", _NHAN["loi"])
        return None


def dac_trung_mat(img, box, bo):
    """Vector 128 số đặc trưng cho khuôn mặt (đã chuẩn hoá) hoặc None."""
    det, rec = bo
    H, W = img.shape[:2]
    x, y, w, h = box
    c = max(w, h)
    cx, cy = x + w / 2, y + h / 2
    x0, y0 = int(max(0, cx - c * 1.2)), int(max(0, cy - c * 1.2))
    x1, y1 = int(min(W, cx + c * 1.2)), int(min(H, cy + c * 1.2))
    if x1 - x0 < 10 or y1 - y0 < 10:
        return None
    s = 160 / max(c, 1)
    crop = cv2.resize(img[y0:y1, x0:x1], None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)
    with KHOA_AI:
        det.setInputSize((crop.shape[1], crop.shape[0]))
        _, faces = det.detect(crop)
        if faces is None or len(faces) == 0:
            return None
        gx, gy = crop.shape[1] / 2, crop.shape[0] / 2
        tot = min(faces, key=lambda r: np.hypot(r[0] + r[2] / 2 - gx, r[1] + r[3] / 2 - gy))
        v = rec.feature(rec.alignCrop(crop, tot)).flatten().astype(np.float32)
    return v / (np.linalg.norm(v) + 1e-9)


# ---- Thư mục NHẬN DIỆN: đầu buổi chụp, bỏ ảnh cô dâu, chú rể, bố mẹ vào đúng thư mục con ----
THU_MUC_NHAN_DIEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "NHAN DIEN")   # riêng của Loop Retouch
THU_MUC_CON_ND = ["CO DAU", "CHU RE", "CO DAU CHU RE", "BO ME CO DAU", "BO ME CHU RE"]
SO_MAT_CUA_VAI = {"co_dau": 1, "chu_re": 1, "cap_doi": 2, "bo_me_co_dau": 2, "bo_me_chu_re": 2,
                  "bo_co_dau": 1, "me_co_dau": 1, "bo_chu_re": 1, "me_chu_re": 1}
_ND = {"luc": 0.0, "dk": {}, "dem": {}}


def _khong_dau(t):
    import unicodedata
    t = unicodedata.normalize("NFD", t.replace("đ", "d").replace("Đ", "D"))
    return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").upper().replace("_", " ").split())


def vai_tu_ten_thu_muc(ten):
    t = _khong_dau(ten)
    bo_me = "BO ME" in t or "BA ME" in t or "PHU HUYNH" in t
    if "CO DAU" in t and "CHU RE" in t and not bo_me:
        return "cap_doi"
    if bo_me and "CO DAU" in t:
        return "bo_me_co_dau"
    if bo_me and "CHU RE" in t:
        return "bo_me_chu_re"
    if "CO DAU" in t:
        return "co_dau"
    if "CHU RE" in t:
        return "chu_re"
    return None


def tao_thu_muc_nhan_dien():
    if os.path.isdir(os.path.dirname(THU_MUC_NHAN_DIEN)):
        for c in THU_MUC_CON_ND:
            os.makedirs(os.path.join(THU_MUC_NHAN_DIEN, c), exist_ok=True)


def dang_ky_tu_thu_muc(thu_muc_model, ep=False):
    """Đọc ảnh trong các thư mục con của NHAN DIEN -> đặc trưng khuôn mặt từng vai.
    Mỗi ảnh lấy 1 mặt lớn nhất (thư mục 1 người) hoặc 2 mặt lớn nhất (cặp đôi, bố mẹ). Có lưu đệm, quét lại tối đa 20 giây/lần."""
    if not ep and time.time() - _ND["luc"] < 20:
        return _ND["dk"]
    _ND["luc"] = time.time()
    if not os.path.isdir(THU_MUC_NHAN_DIEN):
        _ND.update(dk={}, dem={})
        return {}
    bo = _bo_nhan_nguoi(thu_muc_model)
    tep_dem = os.path.join(THU_MUC_NHAN_DIEN, ".dac_trung.json")
    try:
        with open(tep_dem, encoding="utf-8") as fh:
            dem_cu = json.load(fh)
    except Exception:
        dem_cu = {}
    dem_moi, dk, so = {}, {}, {}
    for con in sorted(os.listdir(THU_MUC_NHAN_DIEN)):
        tm = os.path.join(THU_MUC_NHAN_DIEN, con)
        vai = vai_tu_ten_thu_muc(con)
        if not vai or not os.path.isdir(tm):
            continue
        so[con] = 0
        for f in sorted(os.listdir(tm)):
            if f.startswith(".") or os.path.splitext(f)[1].lower() not in (".jpg", ".jpeg", ".png", ".rw2", ".cr2", ".cr3", ".nef", ".arw", ".dng", ".raf", ".heic"):
                continue
            duong = os.path.join(tm, f)
            khoa = f"{duong}|{os.path.getmtime(duong):.0f}"
            ds = dem_cu.get(khoa)
            if ds is None and bo is not None:
                ds = []
                try:
                    with open(duong, "rb") as fh:
                        img = doc_anh_bytes(fh.read(), f)
                    img = thu_nho(img, 2900)
                    mats = sorted(tim_mat(img, thu_muc_model), key=lambda m: -m["box"][2] * m["box"][3])
                    for m in mats[:SO_MAT_CUA_VAI.get(vai, 1)]:
                        e = dac_trung_mat(img, m["box"], bo)
                        if e is not None:
                            ds.append([float(x) for x in e])
                except Exception as e:
                    print("Không đọc được ảnh nhận diện", f, e)
            if ds:
                dem_moi[khoa] = ds
                dk.setdefault(vai, []).extend(ds)
                so[con] += 1
    try:
        with open(tep_dem, "w", encoding="utf-8") as fh:
            json.dump(dem_moi, fh)
    except Exception:
        pass
    _ND.update(dk=dk, dem=so)
    return dk


def tep_dang_ky():
    return os.path.join(THU_MUC_GOC, "NGUOI QUAN TRONG.json")


def doc_dang_ky():
    try:
        with open(tep_dang_ky(), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d.get("vai"), dict) else {"vai": {}}
    except Exception:
        return {"vai": {}}


def luu_dang_ky(d):
    with open(tep_dang_ky(), "w", encoding="utf-8") as fh:
        json.dump(d, fh)


def nhan_dien_vai(img, mats, thu_muc):
    """Gắn 'vai' (cô dâu, chú rể, cặp đôi, bố mẹ...) cho các mặt giống người đã đăng ký
    (đăng ký bằng tay trong phần mềm + ảnh trong thư mục NHAN DIEN). mats theo toạ độ img."""
    bo = _bo_nhan_nguoi(thu_muc)
    if bo is None:
        return mats
    dk = {k: list(v) for k, v in doc_dang_ky()["vai"].items()}
    for k, v in dang_ky_tu_thu_muc(thu_muc).items():
        dk.setdefault(k, []).extend(v)
    if not dk:
        return mats
    for f in mats:
        if f.get("emb") is None:
            try:
                f["emb"] = dac_trung_mat(img, f["box"], bo)
            except Exception:
                f["emb"] = None
        f.setdefault("vai", "")
        f.setdefault("vai_diem", 0.0)
    # vai riêng (cô dâu, chú rể...) xét sau vai chung (cặp đôi) để được ưu tiên ghi đè
    for vai in sorted(dk, key=lambda v: v == "cap_doi", reverse=True):
        mau = np.array(dk[vai], np.float32)
        ung = []
        for i, f in enumerate(mats):
            if f["emb"] is not None:
                d = float((mau @ f["emb"]).max())
                if d > NGUONG_GIONG:
                    ung.append((d, i))
        for d, i in sorted(ung, reverse=True)[:SO_MAT_CUA_VAI.get(vai, 1)]:
            f = mats[i]
            if d > f["vai_diem"] or (f["vai"] == "cap_doi" and vai in ("co_dau", "chu_re")):
                f["vai"], f["vai_diem"] = vai, d
    return mats
    for f in mats:
        if f.get("emb") is None:
            try:
                f["emb"] = dac_trung_mat(img, f["box"], bo)
            except Exception:
                f["emb"] = None
        f.setdefault("vai", "")
    for vai, ds in doc_dang_ky()["vai"].items():
        if not ds:
            continue
        mau = np.array(ds, np.float32)
        tot, diem_tot = None, NGUONG_GIONG
        for i, f in enumerate(mats):
            if f["emb"] is None:
                continue
            d = float((mau @ f["emb"]).max())
            if d > diem_tot and d > f.get("vai_diem", 0):
                tot, diem_tot = i, d
        if tot is not None:
            mats[tot]["vai"], mats[tot]["vai_diem"] = vai, diem_tot
    return mats


# ===================== PHÂN VÙNG TÓC / DA / QUẦN ÁO =====================
# Mô hình "selfie multiclass" của MediaPipe (Apache 2.0): 0 nền, 1 tóc, 2 da người, 3 da mặt, 4 quần áo, 5 phụ kiện
SEG_MODEL = ("selfie_multiclass_256x256.tflite", "selfie_multiclass",
             "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite")
_SEG = {"ok": None, "loi": ""}


def _bo_phan_vung(thu_muc):
    if _SEG["ok"] is False:
        return None
    if _SEG["ok"]:
        return _SEG["mp"], _SEG["seg"]
    try:
        import mediapipe as mp
        from mediapipe.tasks import python as mpp
        from mediapipe.tasks.python import vision
        duong = _tim_model(thu_muc, SEG_MODEL)
        opt = vision.ImageSegmenterOptions(base_options=mpp.BaseOptions(model_asset_path=duong),
                                           running_mode=vision.RunningMode.IMAGE,
                                           output_category_mask=True, output_confidence_masks=False)
        _SEG.update(ok=True, mp=mp, seg=vision.ImageSegmenter.create_from_options(opt), opt=opt, vision=vision)
        return _SEG["mp"], _SEG["seg"]
    except Exception as e:
        _SEG.update(ok=False, loi=f"{type(e).__name__}: {e}")
        print("Không bật được phân vùng tóc/da:", _SEG["loi"])
        return None


SO_LUONG_PHAN_VUNG = 4     # ảnh nhóm 17 người: 4 luồng nhanh gấp ~3 lần, mặt nạ ra y hệt chạy lần lượt


def _phan_vung_song_song(mp, cac_anh):
    """Phân vùng nhiều ô ảnh cùng lúc. Mỗi luồng giữ bộ phân vùng riêng (một bộ không dùng chung được giữa
    các luồng). Trả về danh sách mặt nạ loại (uint8), hoặc Exception ở ô bị lỗi."""
    import queue
    from concurrent.futures import ThreadPoolExecutor
    if not cac_anh:
        return []
    so = min(SO_LUONG_PHAN_VUNG, len(cac_anh))
    kho = _SEG.setdefault("kho", [_SEG["seg"]])
    while len(kho) < so:
        kho.append(_SEG["vision"].ImageSegmenter.create_from_options(_SEG["opt"]))
    cho = queue.Queue()
    for s in kho[:so]:
        cho.put(s)

    def mot(crop):
        s = cho.get()
        try:
            r = s.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(crop)))
            return r.category_mask.numpy_view().copy().astype(np.uint8)
        except Exception as e:
            return e
        finally:
            cho.put(s)

    if so == 1:
        return [mot(c) for c in cac_anh]
    with ThreadPoolExecutor(so) as ex:
        return list(ex.map(mot, cac_anh))


def phan_vung_nguoi(img, mats, thu_muc):
    """Với mỗi khuôn mặt: cắt vùng đầu + vai, cho mô hình phân vùng -> f['seg'] = (x0,y0,x1,y1, mặt nạ loại)."""
    bo = _bo_phan_vung(thu_muc)
    if bo is None:
        return mats
    mp, seg = bo
    H, W = img.shape[:2]
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    viec = []                  # (mặt, khung, ô ảnh)
    for f in mats:
        try:
            x, y, w, h = f["box"]
            c = 3.4 * max(w, h)
            cx, cy = x + w / 2, y + h / 2 + 0.6 * h
            x0, y0 = int(max(0, cx - c / 2)), int(max(0, cy - c / 2))
            x1, y1 = int(min(W, cx + c / 2)), int(min(H, cy + c / 2))
            if x1 - x0 < 16 or y1 - y0 < 16:
                continue
            crop = rgb[y0:y1, x0:x1]
            s = 512 / max(crop.shape[:2])
            if s > 1:          # mặt nhỏ trong ảnh nhóm: phóng to trước cho mô hình nhìn rõ
                crop = cv2.resize(crop, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
            viec.append((f, (x0, y0, x1, y1), crop))
        except Exception as e:
            print("Lỗi phân vùng 1 người:", e)
    for (f, khung, _), m in zip(viec, _phan_vung_song_song(mp, [v[2] for v in viec])):
        if isinstance(m, Exception):
            print("Lỗi phân vùng 1 người:", m)
        else:
            f["seg"] = (*khung, m)
    return mats


def _mat_na_phan_vung(f, X0, Y0, X1, Y1, loai):
    """Mặt nạ 0..1 (float) của các loại trong 'loai' cho vùng ảnh [Y0:Y1, X0:X1], hoặc None nếu chưa phân vùng."""
    sg = f.get("seg")
    if sg is None:
        return None
    x0, y0, x1, y1, m = sg
    rong, cao = int(round(x1 - x0)), int(round(y1 - y0))
    if rong < 2 or cao < 2:
        return None
    mm = np.isin(cv2.resize(m, (rong, cao), interpolation=cv2.INTER_NEAREST), loai).astype(np.float32)
    out = np.zeros((Y1 - Y0, X1 - X0), np.float32)
    ax0, ay0 = max(X0, int(x0)), max(Y0, int(y0))
    ax1, ay1 = min(X1, int(x0) + rong), min(Y1, int(y0) + cao)
    if ax1 <= ax0 or ay1 <= ay0:
        return out
    out[ay0 - Y0:ay1 - Y0, ax0 - X0:ax1 - X0] = mm[ay0 - int(y0):ay1 - int(y0), ax0 - int(x0):ax1 - int(x0)]
    return out


def toc_va_da_than(out, mats, p_chung):
    """Mượt tóc, tóc đậm bóng, mịn da cổ/vai/tay - dựa trên phân vùng của từng người."""
    if not any(tham_so_mat(p_chung, f).get(k) for f in mats for k in ("toc_muot", "toc_dam", "da_than")):
        return out
    H, W = out.shape[:2]
    for f in mats:
        p = tham_so_mat(p_chung, f)
        if not (p.get("toc_muot") or p.get("toc_dam") or p.get("da_than")) or f.get("seg") is None:
            continue
        x0, y0, x1, y1, _ = f["seg"]
        x0, y0, x1, y1 = int(max(0, x0)), int(max(0, y0)), int(min(W, x1)), int(min(H, y1))
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue
        fw = f["box"][2]
        roi = out[y0:y1, x0:x1]
        lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
        toc = _mat_na_phan_vung(f, x0, y0, x1, y1, (1,))
        toc = cv2.GaussianBlur(toc, (0, 0), max(0.8, fw * 0.015))
        if p.get("toc_muot"):
            d = max(5, int(fw / 12)) | 1
            muot = cv2.cvtColor(cv2.bilateralFilter(roi, d, 18, max(2.0, fw / 16)), cv2.COLOR_BGR2LAB).astype(np.float32)
            k = (p["toc_muot"] / 100 * toc)[..., None]
            lab = lab * (1 - k) + muot * k
        if p.get("toc_dam"):
            v = p["toc_dam"] / 100
            L = lab[..., 0]
            mo = cv2.GaussianBlur(L, (0, 0), max(1.0, fw / 14))
            L2 = L * (1 - 0.14 * v) + (L - mo) * 0.6 * v           # đậm hơn + nổi sợi / ánh bóng
            lab[..., 0] = L * (1 - toc) + L2 * toc
            lab[..., 1] = 128 + (lab[..., 1] - 128) * (1 - 0.3 * v * toc)   # bớt ám màu lạ trên tóc
            lab[..., 2] = 128 + (lab[..., 2] - 128) * (1 - 0.3 * v * toc)
        if p.get("da_than"):
            da = cv2.GaussianBlur(_mat_na_phan_vung(f, x0, y0, x1, y1, (2,)), (0, 0), max(0.8, fw * 0.02))
            bgr = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
            d = max(5, int(fw / 14)) | 1
            muot = cv2.bilateralFilter(bgr, d, 22, max(2.0, fw / 12)).astype(np.float32)
            van = bgr.astype(np.float32) - cv2.GaussianBlur(bgr, (0, 0), max(0.8, fw / 150)).astype(np.float32)
            kq = muot + 0.45 * van
            k = (p["da_than"] / 100 * da)[..., None]
            lab = cv2.cvtColor(np.clip(bgr * (1 - k) + kq * k, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
        out[y0:y1, x0:x1] = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    return out


def phan_vung_than(img, mats, thu_muc):
    """Phân vùng cả thân người (từ đầu xuống chân) để lấy mặt nạ QUẦN ÁO -> f['seg_than']."""
    bo = _bo_phan_vung(thu_muc)
    if bo is None:
        return mats
    mp, seg = bo
    H, W = img.shape[:2]
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    viec = []                  # (mặt, khung, ô ảnh)
    for f in mats:
        try:
            x, y, w, h = f["box"]
            c = max(w, h)
            cx, cy = x + w / 2, y + h / 2
            x0, y0 = int(max(0, cx - 2.2 * c)), int(max(0, cy - 1.2 * c))
            x1, y1 = int(min(W, cx + 2.2 * c)), int(min(H, cy + 9.0 * c))
            if x1 - x0 < 16 or y1 - y0 < 16:
                continue
            crop = rgb[y0:y1, x0:x1]
            s = 768 / max(crop.shape[:2])
            crop = cv2.resize(crop, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)
            viec.append((f, (x0, y0, x1, y1), crop))
        except Exception as e:
            print("Lỗi phân vùng thân:", e)
    for (f, khung, _), m in zip(viec, _phan_vung_song_song(mp, [v[2] for v in viec])):
        if isinstance(m, Exception):
            print("Lỗi phân vùng thân:", m)
        else:
            f["seg_than"] = (*khung, m)
    return mats


def _ghep_mat_na(mats, khoa, loai, W, H):
    """Gộp mặt nạ một loại (vd quần áo = 4) của mọi người thành 1 mặt nạ cả ảnh (0..1)."""
    toan = np.zeros((H, W), np.float32)
    for f in mats:
        sg = f.get(khoa)
        if sg is None:
            continue
        x0, y0, x1, y1, m = sg
        X0, Y0, X1, Y1 = int(max(0, x0)), int(max(0, y0)), int(min(W, x1)), int(min(H, y1))
        if X1 - X0 < 2 or Y1 - Y0 < 2:
            continue
        g = dict(f)
        g["seg"] = sg
        toan[Y0:Y1, X0:X1] = np.maximum(toan[Y0:Y1, X0:X1], _mat_na_phan_vung(g, X0, Y0, X1, Y1, loai))
    return toan


def xoa_nhan_ao(out, mats, p):
    """Xoá nếp nhăn quần áo: làm phẳng các mảng sáng-tối mềm (nếp nhăn) trên vải,
    giữ nguyên đường may, viền, hoa văn sắc nét và vân vải nhỏ."""
    v = p.get("xoa_nhan", 0)
    if not v or not any(f.get("seg_than") is not None for f in mats):
        return out
    H, W = out.shape[:2]
    ao = _ghep_mat_na(mats, "seg_than", (4,), W, H)
    if ao.max() <= 0:
        return out
    ys, xs = np.nonzero(ao > 0.01)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    fw = float(np.median([f["box"][2] for f in mats]))
    roi = out[y0:y1, x0:x1]
    lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[..., 0]
    try:
        gf = cv2.ximgproc.guidedFilter
        nen = gf(L, L, max(2, int(fw * 0.45)), 12.0 ** 2)          # bỏ các mảng nếp nhăn mềm, giữ viền sắc
        min_ = gf(L, L, max(1, int(fw * 0.035)), 4.0 ** 2)
    except Exception:
        nen = cv2.bilateralFilter(L, 9, 12, fw * 0.3)
        min_ = cv2.GaussianBlur(L, (0, 0), max(0.8, fw * 0.03))
    moi = nen + 0.9 * (L - min_)                                    # cộng lại vân vải nhỏ
    m = cv2.GaussianBlur(ao[y0:y1, x0:x1], (0, 0), max(1.0, fw * 0.03)) * (v / 100)
    if int(p.get("xoa_nhan_bo_trang", 1)):
        # váy cưới, vest trắng: nếp vải chính là phom dáng -> gần như không đụng tới
        sang = cv2.GaussianBlur(L, (0, 0), max(1.0, fw * 0.1))
        m *= 1 - np.clip((sang - 165) / 45, 0, 1) * 0.9
    lab[..., 0] = L + (moi - L) * m
    out = out.copy()
    out[y0:y1, x0:x1] = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    return out


def che_hoi(out, mats, p_chung):
    """Che chân tóc thưa / da đầu lộ: phủ màu tóc lân cận lên chỗ da đầu sáng lộ ra ở đỉnh đầu, chân tóc."""
    if not any(tham_so_mat(p_chung, f).get("che_hoi") for f in mats):
        return out
    H, W = out.shape[:2]
    out = out.copy()
    for f in mats:
        p = tham_so_mat(p_chung, f)
        v = p.get("che_hoi", 0) / 100
        lm = f.get("lm")
        if not v or lm is None:
            continue
        fw = float(np.linalg.norm(lm[454] - lm[234]))
        fh = float(np.linalg.norm(lm[152] - lm[10]))
        dinh = lm[10]
        x0, x1 = int(max(0, lm[234][0] - 0.25 * fw)), int(min(W, lm[454][0] + 0.25 * fw))
        y0, y1 = int(max(0, dinh[1] - 0.75 * fh)), int(min(H, dinh[1] + 0.2 * fh))
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue
        roi = out[y0:y1, x0:x1]
        lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
        h, w = lab.shape[:2]
        dau = np.zeros((h, w), np.float32)                       # vùng đỉnh đầu (nửa trên hình bầu dục)
        cv2.ellipse(dau, (int((lm[234][0] + lm[454][0]) / 2 - x0), int(dinh[1] - y0 + 0.1 * fh)),
                    (int(0.62 * fw), int(0.8 * fh)), 0, 180, 360, 1, -1)
        mat = np.zeros((h, w), np.float32)                       # trừ khuôn mặt (trán) ra
        _poly(mat, lm[OVAL] - [x0, y0])
        dau = np.clip(dau - cv2.dilate(mat, np.ones((3, 3), np.uint8)), 0, 1)
        toc = _mat_na_phan_vung(f, x0, y0, x1, y1, (1,))
        da_dau = _mat_na_phan_vung(f, x0, y0, x1, y1, (2, 3))
        L = lab[..., 0]
        if toc is not None and (toc * dau).sum() > 10:
            Lt = float(np.median(L[(toc * dau) > 0.5])) if ((toc * dau) > 0.5).any() else float(np.percentile(L[dau > 0.5], 30))
        else:
            Lt = float(np.percentile(L[dau > 0.5], 30)) if (dau > 0.5).any() else float(L.min())
            toc = (L < Lt + 12).astype(np.float32)
        # chỗ lộ da đầu: sáng hơn màu tóc rõ rệt (và/hoặc mô hình phân vùng báo là da)
        lo = np.clip((L - Lt - 12) / 25, 0, 1)
        if da_dau is not None:
            lo = np.maximum(lo, da_dau)
        lo = cv2.GaussianBlur(lo * dau, (0, 0), max(0.8, fw * 0.03))
        # màu tóc lân cận (nội suy từ các điểm tóc xung quanh)
        wt = cv2.GaussianBlur(toc * dau + 1e-4, (0, 0), max(1.0, fw * 0.18))
        mau_toc = np.stack([cv2.GaussianBlur(lab[..., c] * toc * dau, (0, 0), max(1.0, fw * 0.18)) / wt for c in range(3)], -1)
        tt = mau_toc[..., 0] + 0.35 * (L - cv2.GaussianBlur(L, (0, 0), max(0.6, fw * 0.01)))   # giữ chút sợi tóc
        moi = np.stack([tt, mau_toc[..., 1], mau_toc[..., 2]], -1)
        k = (lo * v)[..., None]
        lab = lab * (1 - k) + moi * k
        out[y0:y1, x0:x1] = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    return out


# ===================== AI PHỤC HỒI KHUÔN MẶT (GFPGAN, thử nghiệm) =====================
GFP_TEN = "GFPGANv1.4.onnx"
GFP_URL = "https://huggingface.co/datasets/Gourieff/ReActor/resolve/main/models/facerestore_models/GFPGANv1.4.onnx"
_GFP = {"ok": None, "loi": "", "dang_tai": False}
_MAU_FFHQ = np.float32([[192.98138, 239.94708], [318.90277, 240.1936], [256.63416, 314.01935],
                        [201.26117, 371.41043], [313.08905, 371.15118]])


def _bo_gfpgan(thu_muc):
    if _GFP["ok"]:
        return _GFP["sess"]
    duong = os.path.join(thu_muc, GFP_TEN)
    if not os.path.exists(duong) or os.path.getsize(duong) < 100_000_000:
        _GFP["loi"] = "chưa có file model " + GFP_TEN + " (bấm 'Tải model AI')"
        return None
    try:
        import onnxruntime as ort
        sess = None
        if "CoreMLExecutionProvider" in ort.get_available_providers():
            # MLProgram chạy trên GPU / Neural Engine: nhanh gấp ~3 lần CPU (M1 Pro: 0,47 s so với 1,3 s một mặt)
            # và ra kết quả trùng CPU. Định dạng mặc định (NeuralNetwork) vừa không nhanh hơn CPU vừa lệch kết quả.
            coreml = {"ModelFormat": "MLProgram", "MLComputeUnits": "ALL", "RequireStaticInputShapes": "1"}
            try:
                sess = ort.InferenceSession(duong, providers=[("CoreMLExecutionProvider", coreml),
                                                              "CPUExecutionProvider"])
            except Exception:
                sess = None
        if sess is None:
            sess = ort.InferenceSession(duong, providers=["CPUExecutionProvider"])
        _GFP.update(ok=True, sess=sess, loi="")
        return sess
    except ImportError:
        _GFP["loi"] = "chưa cài onnxruntime - chạy lại CAI DAT.command"
    except Exception as e:
        _GFP["loi"] = f"{type(e).__name__}: {e}"
    return None


def tai_gfpgan(thu_muc):
    """Tải model GFPGAN (khoảng 340MB) ở luồng riêng."""
    if _GFP["dang_tai"]:
        return
    def chay():
        _GFP["dang_tai"] = True
        tam = os.path.join(thu_muc, GFP_TEN + ".part")
        try:
            import subprocess
            subprocess.run(["curl", "-fsSL", "-o", tam, GFP_URL], check=True, timeout=3600)
            os.replace(tam, os.path.join(thu_muc, GFP_TEN))
            _GFP["loi"] = ""
        except Exception as e:
            _GFP["loi"] = f"tải lỗi: {e}"
        _GFP["dang_tai"] = False
    threading.Thread(target=chay, daemon=True).start()


def phuc_hoi_mat(out, mats, p_chung, thu_muc):
    """Đưa từng khuôn mặt qua GFPGAN rồi trộn lại theo thanh 'Mức phục hồi'."""
    if not any(tham_so_mat(p_chung, f).get("phuc_hoi") for f in mats):
        return out
    sess = _bo_gfpgan(thu_muc)
    if sess is None:
        return out
    ten_vao = sess.get_inputs()[0].name
    H, W = out.shape[:2]
    toi_da = int(p_chung.get("gfp_toi_da", 0) or 0)
    if toi_da > 0 and len(mats) > toi_da:              # ảnh nhóm đông: ưu tiên cô dâu, chú rể, rồi mặt lớn nhất
        uu = sorted(mats, key=lambda f: (0 if (f.get("vai") in ("co_dau", "chu_re")) else 1, -f["box"][2]))
        mats = uu[:toi_da]
    for f in mats:
        p = tham_so_mat(p_chung, f)
        v = p.get("phuc_hoi", 0) / 100
        lm = f.get("lm")
        if not v or lm is None:
            continue
        if f["box"][2] > 0.075 * max(H, W):      # mặt đã đủ lớn & rõ: AI không giúp thêm mà dễ làm khác người
            continue
        if f["box"][2] < 48:                      # ở cỡ đang vẽ (xem trước vừa màn hình) mặt quá nhỏ: không thấy được tác dụng
            continue                              # -> bỏ qua cho xem nhanh; phóng 100 % / xuất ảnh gốc thì mặt đủ lớn, AI chạy
        nam = np.float32([lm[MAT_TRAI].mean(0), lm[MAT_PHAI].mean(0), lm[1], lm[61], lm[291]])
        M, _ = cv2.estimateAffinePartial2D(nam, _MAU_FFHQ, method=cv2.LMEDS)
        if M is None:
            continue
        mat512 = cv2.warpAffine(out, M, (512, 512), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        x = (cv2.cvtColor(mat512, cv2.COLOR_BGR2RGB).astype(np.float32) / 255 - 0.5) / 0.5
        y = sess.run(None, {ten_vao: x.transpose(2, 0, 1)[None]})[0][0]
        ra = cv2.cvtColor(((y.transpose(1, 2, 0) * 0.5 + 0.5).clip(0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
        Mi = cv2.invertAffineTransform(M)
        goc = cv2.transform(np.float32([[[0, 0], [512, 0], [512, 512], [0, 512]]]), Mi)[0]
        x0, y0 = int(max(0, goc[:, 0].min())), int(max(0, goc[:, 1].min()))
        x1, y1 = int(min(W, goc[:, 0].max() + 1)), int(min(H, goc[:, 1].max() + 1))
        if x1 - x0 < 4 or y1 - y0 < 4:
            continue
        Mi2 = Mi.copy()
        Mi2[:, 2] -= [x0, y0]
        lai = cv2.warpAffine(ra, Mi2, (x1 - x0, y1 - y0), flags=cv2.INTER_CUBIC).astype(np.float32)
        # chỉ lấy CHI TIẾT (mắt, mi, môi, da) từ AI; giữ màu, sáng tối, hình khối của ảnh thật
        # -> mặt sạch nét hơn nhưng không bị "vẽ lại" thành người khác
        goc_vung = out[y0:y1, x0:x1].astype(np.float32)
        s_mo = max(1.0, f["box"][2] * 0.08)
        lai = goc_vung + (lai - cv2.GaussianBlur(lai, (0, 0), s_mo)) - (goc_vung - cv2.GaussianBlur(goc_vung, (0, 0), s_mo))
        mn = np.zeros((512, 512), np.float32)
        cv2.ellipse(mn, (256, 300), (140, 175), 0, 0, 360, 1, -1)      # chỉ phần trong khuôn mặt, không lấn tóc/viền
        mn = cv2.GaussianBlur(mn, (0, 0), 28)
        mn = cv2.warpAffine(mn, Mi2, (x1 - x0, y1 - y0))[..., None] * v
        out[y0:y1, x0:x1] = np.clip(goc_vung * (1 - mn) + lai * mn, 0, 255).astype(np.uint8)
    return out


# ===================== HỌC TỪ ẢNH MẪU =====================
# Từ 1 cặp (ảnh gốc, ảnh bạn đã chỉnh): căn khớp 2 ảnh -> học bảng màu 3D (LUT) -> học bù tối góc,
# độ nét theo từng cỡ chi tiết, độ sáng/màu da mặt -> lưu thành công thức dùng cho mọi ảnh.
LUT_N = 33
_LUT_CACHE = {}


def _ap_lut3d(f, lut, muc=1.0):
    """f: RGB 0..1 (H,W,3). Nội suy 3 chiều trong bảng màu. Ảnh lớn xử lý theo từng dải cho đỡ tốn RAM."""
    if f.ndim == 3 and f.shape[0] * f.shape[1] > 3_000_000:
        out = np.empty_like(f, dtype=np.float32)
        for y in range(0, f.shape[0], 400):
            out[y:y + 400] = _ap_lut3d(f[y:y + 400], lut, muc)
        return out
    N = lut.shape[0]
    P = np.clip(f, 0, 1) * (N - 1)
    i0 = np.clip(P.astype(np.int32), 0, N - 2)
    t = P - i0
    out = np.zeros_like(f)
    for dx in (0, 1):
        wx = t[..., 0] if dx else 1 - t[..., 0]
        for dy in (0, 1):
            wy = wx * (t[..., 1] if dy else 1 - t[..., 1])
            for dz in (0, 1):
                w = wy * (t[..., 2] if dz else 1 - t[..., 2])
                out += w[..., None] * lut[i0[..., 0] + dx, i0[..., 1] + dy, i0[..., 2] + dz]
    return out if muc == 1 else f + (out - f) * muc


def doc_cube(duong):
    mt = os.path.getmtime(duong)
    if duong in _LUT_CACHE and _LUT_CACHE[duong][0] == mt:
        return _LUT_CACHE[duong][1]
    N, so = None, []
    with open(duong, encoding="utf-8", errors="ignore") as fh:
        for dong in fh:
            d = dong.strip()
            if d.upper().startswith("LUT_3D_SIZE"):
                N = int(d.split()[1])
            elif d and (d[0].isdigit() or d[0] in "-."):
                so.append([float(x) for x in d.split()[:3]])
    lut = np.array(so, np.float32).reshape(N, N, N, 3).transpose(2, 1, 0, 3)   # file: R đổi nhanh nhất
    _LUT_CACHE[duong] = (mt, lut)
    while len(_LUT_CACHE) > 48:                            # mỗi ảnh học từ Evoto một bảng: không giữ hết cả bộ trong RAM
        try:
            _LUT_CACHE.pop(next(iter(_LUT_CACHE)))
        except (KeyError, StopIteration, RuntimeError):
            break
    return lut


def ghi_cube(duong, lut, tieu_de):
    N = lut.shape[0]
    tam = duong + ".tam"                                   # ghi tạm rồi đổi tên: tắt ngang không để lại bảng màu hỏng
    with open(tam, "w", encoding="utf-8") as fh:
        fh.write('TITLE "%s"\nLUT_3D_SIZE %d\n' % (tieu_de, N))
        for b in range(N):
            for g in range(N):
                for r in range(N):
                    fh.write("%.6f %.6f %.6f\n" % tuple(lut[r, g, b]))
    os.replace(tam, duong)


def sua_dao_sang(lut, phan=0.25, du=1.0):
    """Bảng màu học: ô TỐI không được ra SÁNG hơn ô cùng sắc sáng hơn nó (đảo sáng -> hạt xám lốm đốm trong vùng đen, đo
    03/12: 10 / 140 ảnh bị, nặng nhất lệch 56 L*). Dò theo hướng sáng dần (r+1,g+1,b+1), kéo độ sáng ô tối về mức ô kế
    (+du L*); màu của ô giảm theo. Trả (bảng mới, số ô phải sửa)."""
    N = lut.shape[0]
    x = np.clip(lut, 0, 1).astype(np.float32)
    lab = cv2.cvtColor(x.reshape(1, -1, 3), cv2.COLOR_RGB2LAB).reshape(N, N, N, 3)
    L = lab[..., 0].copy()
    m = int(N * phan)
    r, g, b = np.indices((N, N, N))
    toi = np.maximum(np.maximum(r, g), b)
    tran = L.copy()
    for k in range(m, -1, -1):                             # từ ô sáng xuống ô tối (theo kênh lớn nhất)
        o = toi == k
        tran[o] = np.minimum(L[o], tran[r[o] + 1, g[o] + 1, b[o] + 1] + du)
    sai = L - tran > 0.5
    if not sai.any():
        return lut, 0
    ti = np.where(sai, np.clip(tran, 0, 100) / np.maximum(L, 1e-3), 1.0)
    lab[..., 0] = np.where(sai, np.clip(tran, 0, 100), L)
    lab[..., 1:] *= np.clip(ti, 0, 1)[..., None]
    moi = np.clip(cv2.cvtColor(lab.reshape(1, -1, 3), cv2.COLOR_LAB2RGB).reshape(N, N, N, 3), 0, 1)
    return np.where(sai[..., None], moi, lut).astype(lut.dtype), int(sai.sum())


def _dac_trung_poly(A):
    r, g, b = A[:, 0], A[:, 1], A[:, 2]
    return np.stack([np.ones_like(r), r, g, b, r * r, g * g, b * b, r * g, r * b, g * b, r ** 3, g ** 3, b ** 3,
                     r * r * g, r * r * b, g * g * r, g * g * b, b * b * r, b * b * g, r * g * b], 1)


def _lam_mo_3d(a, s):
    """Làm mờ Gauss trên lưới 3 chiều (a: N,N,N hoặc N,N,N,C)."""
    if s <= 0:
        return a
    r = int(3 * s + 0.5)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    for ax in range(3):                                   # [EVO-05] nhân ma trận thay vòng lặp từng hàng (cùng kết quả)
        n = a.shape[ax]
        M = np.zeros((n, n))
        cot = np.clip(np.arange(n)[:, None] + np.arange(-r, r + 1)[None], 0, n - 1)      # ngoài lưới: kéo dài mép
        np.add.at(M, (np.arange(n)[:, None], cot), k)     # hạt nhân đối xứng -> tích chập = tương quan
        a = np.moveaxis(np.tensordot(M, a, axes=(1, ax)), 0, ax)
    return a


def _hoc_lut(X, Y):
    """Học bảng màu 33x33x33 dạng 'màu gốc + độ dịch màu'.
    - Bỏ điểm lệch bất thường (viền vật thể căn chưa khít) trước khi học.
    - Độ dịch màu được làm mượt trên lưới, nên màu gần nhau đổi gần giống nhau: không vệt, không loang.
    - Vùng màu ít/không có trong ảnh mẫu (chữ LED vàng rực, màu quá đậm) lấy độ dịch từ các màu lân cận
      thay vì đoán bằng công thức, nên không bị bạc màu / xám."""
    N = LUT_N
    D = Y - X
    # loại điểm bất thường: độ dịch khác xa trung vị của ô màu chứa nó
    o = np.clip((X * (N - 1) + 0.5).astype(np.int64), 0, N - 1)
    cid = (o[:, 0] * N + o[:, 1]) * N + o[:, 2]
    dem = np.bincount(cid, minlength=N ** 3).astype(np.float64)
    tb = np.stack([np.bincount(cid, D[:, c], N ** 3) for c in range(3)], 1) / np.maximum(dem, 1)[:, None]
    lech = np.linalg.norm(D - tb[cid], axis=1)
    nguong = np.percentile(lech, 90) * 1.5 + 0.02
    giu = lech < nguong
    X, D = X[giu], D[giu]
    # trải mẫu lên 8 nút lân cận (nội suy ngược)
    P = X * (N - 1)
    i0 = np.clip(P.astype(np.int64), 0, N - 2)
    t = P - i0
    wd = np.zeros((N ** 3, 3))
    w = np.zeros(N ** 3)
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                ww = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
                ix = ((i0[:, 0] + dx) * N + i0[:, 1] + dy) * N + i0[:, 2] + dz
                w += np.bincount(ix, ww, N ** 3)
                for c in range(3):
                    wd[:, c] += np.bincount(ix, ww * D[:, c], N ** 3)
    w = w.reshape(N, N, N)
    tb = wd.reshape(N, N, N, 3) / np.maximum(w, 1e-9)[..., None]     # độ dịch trung bình mỗi nút
    w = np.minimum(w, 2000.0)                         # không để phông nền (rất nhiều điểm) lấn át
    wd = tb * w[..., None]
    # tích chập chuẩn hoá nhiều tầng: từ thô (lấp vùng trống) đến mịn (giữ chi tiết màu)
    dich = None
    # 02/12/2026: tin dữ liệu riêng của ô sớm hơn (8 / 15 điểm thay vì 30 / 60) + thêm tầng mịn 0.7 – màu ít mẫu (vật
    # vàng nhỏ, hoa, áo màu) không bị kéo theo màu lân cận. Đo 16 ảnh khó (S52 1, so ảnh Evoto): ΔE 3.19 -> 2.87,
    # không sinh vệt (kiểm tra bằng mắt).
    for s, can in ((8, 1e-9), (3, 8.0), (1.2, 15.0), (0.7, 22.5)):
        ws = _lam_mo_3d(w, s)
        ds = _lam_mo_3d(wd, s) / np.maximum(ws, 1e-9)[..., None]
        if dich is None:
            dich = ds
        else:
            tin = np.clip(ws / can, 0, 1)[..., None]
            dich = tin * ds + (1 - tin) * dich
    g = np.linspace(0, 1, N, dtype=np.float32)
    R, G, B = np.meshgrid(g, g, g, indexing="ij")
    lut = np.clip(np.stack([R, G, B], -1) + dich, 0, 1).astype(np.float32)
    return lut, X[:100000], (X + D)[:100000]


def _lam_mo_giu_canh(L, r, thang):
    """Làm mờ nhưng không lan qua viền rõ (guided filter): tránh quầng sáng/tối quanh tóc, vai, váy."""
    try:
        return cv2.ximgproc.guidedFilter(L.astype(np.float32), L.astype(np.float32), max(1, int(r)), (0.04 * thang) ** 2)
    except Exception:
        return cv2.GaussianBlur(L, (0, 0), r)


def _bang_tan(L, ty):
    """Tách độ sáng thành 4 dải chi tiết: nhỏ, kết cấu, độ rõ, vùng lớn.
    2 dải lớn dùng làm mờ giữ cạnh để chỉnh tương phản vùng lớn mà không sinh quầng quanh viền."""
    thang = 100.0 if float(L.max()) > 2 else 1.0
    b0 = cv2.GaussianBlur(L, (0, 0), 2 * ty)
    b1 = cv2.GaussianBlur(L, (0, 0), 8 * ty)
    b2 = _lam_mo_giu_canh(L, 30 * ty, thang)
    b3 = _lam_mo_giu_canh(L, 120 * ty, thang)
    return [L - b0, b0 - b1, b1 - b2, b2 - b3]


def _lab(a):
    return cv2.cvtColor(a.reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_RGB2LAB).reshape(-1, 3)


LOAI_CUOI = None          # mặt nạ điểm bị loại (logo, chữ đè, viền lệch) của lần học gần nhất – toạ độ ảnh mẫu (≤2600)


def _diem_la(mg, mm, lut, hop):
    """Nét chữ logo / watermark mờ (vd. "Evoto" lặp lưới chéo trên bản xem trước) và dòng chữ trạng thái đè góc dưới
    trái khi chụp màn hình. Logo là lớp phủ xám bán trong suốt: lệch độ sáng nhỏ, sắc nét, gần như KHÔNG đổi màu, nằm
    ở chỗ ảnh dự đoán (bảng màu lần 1) PHẲNG. Viền / chi tiết (mặt, hoa, vải) không bị loại."""
    Pd = _ap_lut3d(mg, lut).astype(np.float32)
    Lp = cv2.cvtColor(Pd, cv2.COLOR_RGB2LAB)
    Lm = cv2.cvtColor(mm.astype(np.float32), cv2.COLOR_RGB2LAB)
    r = Lm - Lp
    rh = r - cv2.GaussianBlur(r, (0, 0), 5)
    g = Lp[..., 0]
    doc = cv2.GaussianBlur(cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)), (0, 0), 2)
    v = hop & (doc < np.percentile(doc[hop], 55)) if hop.sum() > 1000 else hop
    if v.sum() < 1000:
        return np.zeros(hop.shape, bool)
    nen = 1.4826 * float(np.median(np.abs(rh[..., 0][v])))
    nguong = max(1.2, 3.0 * nen)
    loai = v & (np.abs(rh[..., 0]) > nguong) & (np.hypot(rh[..., 1], rh[..., 2]) < 0.8 * np.abs(rh[..., 0]) + 1.0)
    loai = cv2.morphologyEx(loai.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))   # bỏ hạt nhiễu lẻ
    loai = cv2.dilate(loai, np.ones((5, 5), np.uint8)) > 0
    H, W = hop.shape
    loai[int(H * 0.965):, :int(W * 0.6)] = True          # dòng trạng thái Evoto đè góc dưới trái (khi chụp màn hình)
    return loai & hop


def xoa_diem_la(mau, loai=None):
    """Lấp các điểm bị loại (logo, chữ đè…) của ảnh mẫu bằng màu xung quanh (trung bình mờ có trọng số) – để các bước
    học sau (đích da, bản đồ vùng) không học theo chữ logo. mau: BGR uint8 cùng tỉ lệ với lần học gần nhất."""
    loai = LOAI_CUOI if loai is None else loai
    if loai is None or mau is None or not loai.any():
        return mau
    if loai.shape != mau.shape[:2]:
        if abs(loai.shape[0] / mau.shape[0] - loai.shape[1] / mau.shape[1]) > 0.02:
            return mau
        loai = cv2.resize(loai.astype(np.uint8), (mau.shape[1], mau.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
    w = (~loai).astype(np.float32)
    f = mau.astype(np.float32)
    ket = f.copy()
    for sg in (4, 12, 40):                                 # lấp dần: lỗ nhỏ lấy màu sát bên, mảng lớn lấy xa hơn
        tu = cv2.GaussianBlur(f * w[..., None], (0, 0), sg)
        mau_so = cv2.GaussianBlur(w, (0, 0), sg)[..., None]
        con = loai & (mau_so[..., 0] > 0.05)
        ket[con] = (tu / np.maximum(mau_so, 1e-6))[con]
        loai = loai & ~con
        if not loai.any():
            break
    return np.clip(ket, 0, 255).astype(np.uint8)


def hoc_tu_mau(goc, mau, ten, thu_muc, ghi=print):
    """goc, mau: ảnh BGR uint8. Lưu <ten>.cube + <ten>.json trong thu_muc. Trả về báo cáo (dict)."""
    t0 = time.time()
    mau = thu_nho(mau, 2600)
    Hm, Wm = mau.shape[:2]
    goc = thu_nho(goc, int(max(goc.shape[:2]) * min(1.0, 1.15 * max(Hm, Wm) / max(goc.shape[:2]))))
    ghi("Đang căn khớp 2 ảnh...")
    sift = cv2.SIFT_create(6000)
    def diem(im):
        x = cv2.createCLAHE(2.0, (8, 8)).apply(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
        return sift.detectAndCompute(x, None)
    k1, d1 = diem(goc)
    k2, d2 = diem(mau)
    if d1 is None or d2 is None:
        raise RuntimeError("Không tìm được điểm chung giữa 2 ảnh")
    tot = [a for a, b in cv2.BFMatcher().knnMatch(d1, d2, k=2) if a.distance < 0.75 * b.distance]
    if len(tot) < 40:
        raise RuntimeError("2 ảnh không khớp nhau (có phải cùng 1 tấm không?)")
    src = np.float32([k1[a.queryIdx].pt for a in tot])
    dst = np.float32([k2[a.trainIdx].pt for a in tot])
    Hh, inl = cv2.findHomography(src, dst, cv2.RANSAC, 2.0)
    goc_k = cv2.warpPerspective(goc, Hh, (Wm, Hm), flags=cv2.INTER_LANCZOS4)
    hop = cv2.warpPerspective(np.full(goc.shape[:2], 255, np.uint8), Hh, (Wm, Hm), flags=cv2.INTER_NEAREST)
    hop = cv2.erode(hop, np.ones((15, 15), np.uint8)) > 0
    A = Hh[:2, :2]
    goc_xoay = float(np.degrees(np.arctan2(A[1, 0], A[0, 0])))

    yy, xx = np.mgrid[0:Hm, 0:Wm]
    r4 = (np.hypot((xx - Wm / 2) / (Wm / 2), (yy - Hm / 2) / (Hm / 2)) / np.sqrt(2)) ** 4
    fg = goc_k[..., ::-1].astype(np.float32) / 255
    fm = mau[..., ::-1].astype(np.float32) / 255
    mg, mm = cv2.GaussianBlur(fg, (0, 0), 2.0), cv2.GaussianBlur(fm, (0, 0), 2.0)

    # chỉ học ở chỗ không phải viền sắc (ở viền, 2 ảnh lệch nhau 1-2 điểm ảnh làm học sai màu)
    def do_doc(a):
        g_ = cv2.cvtColor((a * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
        return cv2.magnitude(cv2.Sobel(g_, cv2.CV_32F, 1, 0), cv2.Sobel(g_, cv2.CV_32F, 0, 1))
    dd = np.maximum(do_doc(mg), do_doc(mm))
    hop_hoc = hop & (dd < np.percentile(dd[hop], 85))
    ghi("Đang học bảng màu (lần 1)...")
    lut, Xk, Yk = _hoc_lut(mg[hop_hoc], mm[hop_hoc])
    # loại chữ logo / watermark (vd. "Evoto" lặp lưới chéo trên bản xem trước), dòng chữ đè ở góc, viền căn lệch:
    # các điểm lệch NHỎ, SẮC so với ảnh dự đoán bằng bảng màu lần 1 -> bỏ khỏi tập học rồi học lại
    loai = _diem_la(mg, mm, lut, hop)
    global LOAI_CUOI
    LOAI_CUOI = loai
    if loai.any():
        hop_hoc = hop_hoc & ~loai
        ghi("Đang học bảng màu (lần 1b, đã bỏ chữ logo / điểm lệch)...")
        lut, Xk, Yk = _hoc_lut(mg[hop_hoc], mm[hop_hoc])
    # bù tối góc: phần sáng thêm theo bán kính còn lại sau khi áp bảng màu
    Lo = cv2.cvtColor(_ap_lut3d(mg, lut).astype(np.float32), cv2.COLOR_RGB2LAB)[..., 0]
    Lm = cv2.cvtColor(mm, cv2.COLOR_RGB2LAB)[..., 0]
    k = hop & (r4 > 0.05)
    bu_goc = float(np.clip(np.sum((Lm - Lo)[k] * r4[k]) / max(np.sum(r4[k] ** 2), 1e-6), -15, 15))
    if abs(bu_goc) > 0.5:
        ghi("Đang học bảng màu (lần 2, sau khi tách bù tối góc)...")
        lab_m = cv2.cvtColor(mm, cv2.COLOR_RGB2LAB)
        lab_m[..., 0] -= bu_goc * r4
        mm2 = np.clip(cv2.cvtColor(lab_m, cv2.COLOR_LAB2RGB), 0, 1)
        lut, Xk, Yk = _hoc_lut(mg[hop_hoc], mm2[hop_hoc])

    ghi("Đang đo độ nét và chi tiết...")
    ap = _ap_lut3d(fg, lut).astype(np.float32)
    lab_a = cv2.cvtColor(ap, cv2.COLOR_RGB2LAB)
    lab_a[..., 0] = np.clip(lab_a[..., 0] + bu_goc * r4, 0, 100)
    ty = max(Hm, Wm) / CANH_DAI_IN
    dai_a = _bang_tan(lab_a[..., 0], ty)
    dai_m = _bang_tan(cv2.cvtColor(fm, cv2.COLOR_RGB2LAB)[..., 0], ty)
    # giới hạn: tăng chi tiết nhỏ quá tay sẽ làm nổi nhiễu JPEG thành vệt lem nhem ở vùng tối
    he_dai = [float(np.clip(np.abs(dm[hop]).mean() / max(np.abs(da[hop]).mean(), 1e-6) - 1, -0.6, gh))
              for da, dm, gh in zip(dai_a, dai_m, (0.3, 0.5, 0.5, 0.5))]
    lab_a[..., 0] = np.clip(lab_a[..., 0] + sum(h * d for h, d in zip(he_dai, dai_a)), 0, 100)
    ra = np.clip(cv2.cvtColor(lab_a, cv2.COLOR_LAB2RGB), 0, 1)

    ghi("Đang đo vùng da mặt...")
    sang_da = hong_da = 0.0
    so_mat = 0
    try:
        mats = tim_mat(mau, thu_muc)
        lra = cv2.cvtColor(ra.astype(np.float32), cv2.COLOR_RGB2LAB)
        lmm = cv2.cvtColor(fm, cv2.COLOR_RGB2LAB)
        dl, da = [], []
        for f in mats:
            x, y, w, h = [int(v) for v in f["box"]]
            H_, W_ = hop.shape[:2]

            def _o(a, b, n):
                # kẹp vào trong ảnh: mặt sát mép có toạ độ âm → lát cắt rỗng / quấn ngược → trung vị NaN
                return slice(min(max(a, 0), n), min(max(b, 0), n))
            # chỉ đo ở 2 má (tránh mắt, lông mày, miệng, tóc) cho đúng màu da
            for v in ((_o(y + int(.5 * h), y + int(.68 * h), H_), _o(x + int(.12 * w), x + int(.35 * w), W_)),
                      (_o(y + int(.5 * h), y + int(.68 * h), H_), _o(x + int(.65 * w), x + int(.88 * w), W_))):
                if v[0].stop - v[0].start < 4 or v[1].stop - v[1].start < 4 or not hop[v].mean() >= 0.9:
                    continue
                l_, a_ = float(np.median(lmm[v][..., 0] - lra[v][..., 0])), float(np.median(lmm[v][..., 1] - lra[v][..., 1]))
                if np.isfinite(l_) and np.isfinite(a_):
                    dl.append(l_)
                    da.append(a_)
        so_mat = len(dl)
        if dl:
            sang_da = float(np.clip(np.median(dl) / 12 * 100, -100, 100))
            hong_da = float(np.clip(np.median(da) / 5 * 100, -100, 100))
    except Exception:
        pass

    # độ giống
    def de(a, b):
        return np.linalg.norm(_lab(a) - _lab(b), axis=1)
    so = np.random.default_rng(3).choice(int(hop.sum()), min(200000, int(hop.sum())), replace=False)
    goc_hop, ra_hop, mau_hop = (cv2.GaussianBlur(x_, (0, 0), 1.5)[hop][so] for x_ in (fg, ra.astype(np.float32), fm))
    de_truoc, de_sau = de(goc_hop, mau_hop), de(ra_hop, mau_hop)

    # thống kê dễ hiểu
    LX, LY = _lab(mg[hop][so]), _lab(mm[hop][so])
    trung = (np.hypot(LX[:, 1], LX[:, 2]) < 12) & (LX[:, 0] > 40) & (LX[:, 0] < 95)
    bao = np.hypot(LX[:, 1], LX[:, 2]) > 15
    L_goc = float(np.median(LX[:, 0]))
    bc = {
        "ten": ten, "so_mat": so_mat, "giay": round(time.time() - t0, 1),
        "xoay": round(goc_xoay, 2),
        "de_truoc": round(float(np.median(de_truoc)), 2), "de_sau": round(float(np.median(de_sau)), 2),
        "duoi3": round(float((de_sau < 3).mean() * 100)),
        "L": [round(L_goc, 1), round(float(np.median(LY[:, 0])), 1)],
        "trung_tinh_a": [round(float(LX[trung, 1].mean()), 1), round(float(LY[trung, 1].mean()), 1)] if trung.any() else None,
        "trung_tinh_b": [round(float(LX[trung, 2].mean()), 1), round(float(LY[trung, 2].mean()), 1)] if trung.any() else None,
        "bao_hoa": round(float(np.hypot(LY[bao, 1], LY[bao, 2]).mean() / np.hypot(LX[bao, 1], LX[bao, 2]).mean()), 2) if bao.any() else None,
        "bu_goc": round(bu_goc, 1), "chi_tiet": [round(h * 100) for h in he_dai],
        "sang_da": round(sang_da), "hong_da": round(hong_da),
    }
    ghi_cube(os.path.join(thu_muc, ten + ".cube"), lut, "Hoc tu anh mau " + ten)
    p = dict(MAC_DINH)
    p.update({"che_do": 0, "lut": ten + ".cube", "hoc_muc": 100, "hoc_can_sang": 1, "hoc_L_goc": L_goc,
              "hoc_bu_goc": bu_goc, "hoc_d1": he_dai[0], "hoc_d2": he_dai[1], "hoc_d3": he_dai[2], "hoc_d4": he_dai[3],
              "do_sac_net": 0, "giam_nhieu_mau": 0, "sang_mat": 0, "dong_bo_da": 0, "min_da": 0, "xoa_mun": 0,
              "bong_dau": 0, "quang_tham": 0, "bong_mat": 0, "mat_sang": 0, "trang_mat": 0, "net_mat": 0,
              "trang_rang": 0, "keo_chan": 0, "sang_da": sang_da, "hong_da": hong_da, "bao_cao_mau": bc})
    with open(os.path.join(thu_muc, ten + ".json"), "w", encoding="utf-8") as fh:
        json.dump(p, fh, ensure_ascii=False, indent=2)
    return bc


# ===================== MÀU & SÁNG =====================
def bump(x, a, b):
    """Hàm chuông có đỉnh = 1, dạng x^a (1-x)^b."""
    pk = a / (a + b)
    return (x ** a) * ((1 - x) ** b) / ((pk ** a) * ((1 - pk) ** b))


def _kelvin_rgb(T):
    """Màu của nguồn sáng vật đen ở nhiệt độ T (xấp xỉ Tanner Helland), trả về RGB tuyến tính 0..1."""
    t = T / 100.0
    r = 255.0 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = 99.4708025861 * np.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    b = 255.0 if t >= 66 else (0.0 if t <= 19 else 138.5177312231 * np.log(t - 10) - 305.0447927307)
    c = np.clip(np.array([r, g, b]) / 255.0, 0.02, 1.0)
    return c ** 2.2


def _he_so_trang(T, sac_thai):
    """Hệ số nhân 3 kênh (R,G,B tuyến tính) cho nhiệt độ T và sắc thái. 5000K + sắc thái 0 = giữ nguyên."""
    g = (_kelvin_rgb(5000) / _kelvin_rgb(T)) ** 0.6       # 0.6: dịu lại cho ảnh JPEG đã cân màu sẵn
    g[1] *= 2 ** (-sac_thai / 150 * 0.5)                 # sắc thái dương = hồng/tím (bớt xanh lá)
    return g / (0.2126 * g[0] + 0.7152 * g[1] + 0.0722 * g[2])   # giữ nguyên độ sáng


def _lut_tu_diem(diem):
    """Đường cong qua các điểm (0..255) bằng nội suy đơn điệu (PCHIP) -> bảng 1024 giá trị 0..1."""
    d = sorted((float(a), float(b)) for a, b in diem)
    x = np.array([a for a, _ in d]) / 255.0
    y = np.array([b for _, b in d]) / 255.0
    xs = np.linspace(0, 1, 1024)
    if len(x) < 2:
        return xs
    h = np.diff(x)
    h[h == 0] = 1e-6
    dl = np.diff(y) / h
    m = np.zeros_like(y)
    m[0], m[-1] = dl[0], dl[-1]
    for i in range(1, len(x) - 1):
        if dl[i - 1] * dl[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    i = np.clip(np.searchsorted(x, xs) - 1, 0, len(x) - 2)
    t = (xs - x[i]) / h[i]
    h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
    ys = h00 * y[i] + h10 * h[i] * m[i] + h01 * y[i + 1] + h11 * h[i] * m[i + 1]
    ys = np.where(xs < x[0], y[0], np.where(xs > x[-1], y[-1], ys))
    return np.clip(ys, 0, 1).astype(np.float32)


def _ap_lut(x, lut):
    return lut[np.clip((x * 1023).astype(np.int32), 0, 1023)]


def _goc_lab_cua_hue(h):
    """Hướng (độ) trên mặt phẳng a*b* của màu HSV có sắc độ h - để bánh xe màu khớp với màu thật."""
    px = np.uint8([[[0, 0, 0]]])
    px[0, 0] = cv2.cvtColor(np.uint8([[[int(h / 2) % 180, 255, 255]]]), cv2.COLOR_HSV2BGR)[0, 0]
    lab = cv2.cvtColor(px, cv2.COLOR_BGR2LAB).astype(np.float32)[0, 0]
    return np.arctan2(lab[2] - 128, lab[1] - 128)


def phan_tich_tu_dong(img):
    """Các chỉnh sửa TỰ ĐỘNG cho riêng ảnh này (xem tài liệu 'Nguyên tắc chỉnh màu và ánh sáng')."""
    nho = thu_nho(img, 600)
    lab = cv2.cvtColor(nho, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[..., 0] / 255.0
    m = (L > 0.27) & (L < 0.94)
    a = float(lab[..., 1][m].mean() - 128) if m.any() else 0.0
    b = float(lab[..., 2][m].mean() - 128) if m.any() else 0.0
    den = float(np.percentile(L, 0.5))
    trang = float(np.percentile(L, 99.7))
    # a, b ở ảnh 8 bit của OpenCV = a*, b* thật (+128)
    return {"bot_a": 0.2 * a, "bot_b": 0.3 * b,
            "den": min(den, 0.16) * 0.6, "trang": max(trang, 0.93),
            "a_goc": a, "b_goc": b, "den_goc": den, "trang_goc": trang}


def tom_tat_tu_dong(t):
    den_moi = max(0.0, (t["den_goc"] - t["den"]) / (t["trang"] - t["den"]))
    return (f"Tự động: điểm đen L* {t['den_goc'] * 100:.0f}→{den_moi * 100:.0f} · "
            f"ám vàng b* {t['b_goc']:+.0f}→{t['b_goc'] - t['bot_b']:+.0f} · "
            f"ám đỏ a* {t['a_goc']:+.0f}→{t['a_goc'] - t['bot_a']:+.0f} · "
            f"nâng vùng trung, tương phản nhẹ, độ tươi +10")


_K_KHONG_PHAI_MAU = None


def _mau_trung_tinh(p):
    """True nếu mọi thông số màu & sáng đang ở giá trị gốc -> trả ảnh nguyên bản, không đụng một điểm ảnh nào."""
    global _K_KHONG_PHAI_MAU
    if _K_KHONG_PHAI_MAU is None:
        _K_KHONG_PHAI_MAU = set(K_MAT) | {"keo_chan", "thon_nguoi", "xoay", "phong", "dich_ngang", "dich_doc",
                                          "do_sac_net", "khu_nhieu_hat", "giam_nhieu_mau", "khu_nhieu_nc", "nhieu_hat",
                                          "kn_canh", "net_nguong", "net_ban_kinh", "xoa_nhan", "xoa_nhan_bo_trang",
                                          "meo_hinh", "nhom", "hoc_muc", "hoc_can_sang", "hoc_L_goc", "cg_tron"}
    if p.get("lut"):
        return False
    for k, v in MAC_DINH.items():
        if k in _K_KHONG_PHAI_MAU:
            continue
        if p.get(k, v) != v:
            return False
    return True


def _vai_sang(lin, he_so):
    """Nén vùng sáng mềm ("vai" như phần mềm RAW) thay cho cắt cứng ở 1.0 khi tăng phơi sáng / cân trắng / bù tối góc.
    he_so: hệ số nhân lớn nhất vừa áp. <= 1: không cần nén (giữ nguyên tuyệt đối). Càng tăng sáng, đầu gối càng thấp
    (1 EV -> bắt đầu nén từ 0.75) -> váy trắng, mây, mặt flash còn chi tiết thay vì thành mảng trắng phẳng.
    Kiểm thử S52: phơi sáng +1 làm cháy 7–40% diện tích, bù tối góc 50 làm cháy tới 15%."""
    if he_so <= 1.0001:
        return np.clip(lin, 0, 1)
    goi = float(np.clip(1.0 - 0.25 * min(1.0, np.log2(he_so)), 0.6, 0.99))
    tren = lin > goi
    if not tren.any():
        return lin
    out = lin.copy()
    x = lin[tren] - goi
    out[tren] = goi + (1 - goi) * (1 - np.exp(-x / (1 - goi)))
    return np.clip(out, 0, 1)


def mau_sac(img, p):
    """Toàn bộ phần màu & ánh sáng. img BGR uint8 -> (BGR uint8, tóm tắt tự động hoặc '')."""
    if _mau_trung_tinh(p):
        return img, ""
    H, W = img.shape[:2]
    ty = max(H, W) / CANH_DAI_IN
    f = img[..., ::-1].astype(np.float32) / 255.0          # RGB 0..1 (sRGB)
    tu_dong = int(p["che_do"]) == 1
    td = phan_tich_tu_dong(img) if tu_dong else None

    # 1. Bù tối góc ống kính (trước mọi thứ khác, vì đây là lỗi của ống kính)
    if p["lam_sang_goc"]:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r2 = ((xx - W / 2) ** 2 + (yy - H / 2) ** 2) / ((W / 2) ** 2 + (H / 2) ** 2)
        g = np.maximum(1 + p["lam_sang_goc"] / 100 * 0.6 * r2, 0.05) ** 2.2          # tối góc là hiện tượng quang học:
        lin = (f ** 2.2) * g[..., None]                                          # bù trong ánh sáng tuyến tính,
        f = _vai_sang(lin, float(g.max())) ** (1 / 2.2)                          # vùng sáng ở góc không cháy cứng

    # 1b. Áp ảnh mẫu đã học (bảng màu 3D), có cân sáng trước cho giống ảnh gốc của mẫu
    muc_mau = 0.0
    if p.get("lut"):
        duong = os.path.join(THU_MUC_CONG_THUC, p["lut"])
        if os.path.exists(duong):
            muc_mau = p["hoc_muc"] / 100
            if int(p["hoc_can_sang"]) and p["hoc_L_goc"] > 0:
                L_nay = float(np.median(cv2.cvtColor(np.ascontiguousarray(f[::4, ::4]), cv2.COLOR_RGB2LAB)[..., 0]))
                Y = lambda L: ((L + 16) / 116) ** 3
                k = float(np.clip(Y(p["hoc_L_goc"]) / max(Y(L_nay), 1e-4), 0.5, 2.0))
                if abs(k - 1) > 0.03:
                    f = np.clip((f ** 2.2) * k, 0, 1) ** (1 / 2.2)
            # [EVO-07] mịn chỗ bảng màu gãy ở tông da (vệt răng cưa, mảng bệch trên má)
            f = lut_min.ap(f, doc_cube(duong), muc_mau, float(p.get("lut_min", 100) or 0) / 100, _ap_lut3d, _lam_mo_3d,
                           duong).astype(np.float32)

    # 2. Cân trắng (Kelvin + sắc thái) và phơi sáng - làm trong không gian tuyến tính như máy ảnh
    if p["nhiet_do_k"] != 5000 or p["sac_thai"] or p["phoi_sang"]:
        lin = f ** 2.2
        hs = _he_so_trang(p["nhiet_do_k"], p["sac_thai"]).astype(np.float32) * (2 ** p["phoi_sang"])
        lin *= hs
        f = _vai_sang(lin, float(np.max(hs))) ** (1 / 2.2)

    # 3. Khử sương mù
    if p["khu_suong"]:
        d = p["khu_suong"] / 100
        toi = cv2.GaussianBlur(f.min(axis=2), (0, 0), max(H, W) * 0.015)
        if d > 0:
            h = np.clip(d * 0.6 * toi, 0, 0.9)[..., None]
            f = np.clip((f - h) / (1 - h), 0, 1)
        else:
            h = -d * 0.4
            f = f * (1 - h) + h * 0.85                  # thêm "sương": kéo mọi màu về xám sáng

    # 4. Ánh sáng trên kênh L (Lab) - giữ nguyên màu khi chỉnh sáng tối
    lab = cv2.cvtColor(f, cv2.COLOR_RGB2LAB)                # L 0..100, a b ±127
    x = lab[..., 0] / 100.0
    if tu_dong:
        lab[..., 1] -= td["bot_a"]
        lab[..., 2] -= td["bot_b"]
        x = np.clip((x - td["den"]) / (td["trang"] - td["den"]), 0, 1)
        x = x ** 0.93
        x = x - 0.035 * np.sin(2 * np.pi * x)
    if p["do_choi"]:
        x = np.clip(x, 0, 1) ** (2 ** (-p["do_choi"] / 100 * 0.6))
    if p["tuong_phan"]:
        x = x - 0.12 * p["tuong_phan"] / 100 * np.sin(2 * np.pi * np.clip(x, 0, 1))
    x = np.clip(x, 0, 1)
    if p["vung_toi"]:
        x = x + 0.22 * p["vung_toi"] / 100 * bump(x, 1, 2)
    if p["vung_sang"]:
        x = x + 0.22 * p["vung_sang"] / 100 * bump(x, 2, 1)
    if p["mau_trang"]:
        x = x + 0.12 * p["mau_trang"] / 100 * bump(x, 3, 1)
    if p["mau_den"]:
        x = x + 0.12 * p["mau_den"] / 100 * bump(x, 1, 3)
    x = np.clip(x, 0, 1)
    if p["do_ro"]:                                          # độ rõ: tương phản cục bộ cỡ lớn, vùng trung
        nen = _lam_mo_giu_canh(x, max(H, W) * 0.01, 1.0)
        x = x + p["do_ro"] / 100 * 0.6 * (x - nen) * (1 - (2 * x - 1) ** 2)
    if p["ket_cau"]:                                        # kết cấu: chi tiết nhỏ (vân vải, tóc)
        nen = cv2.GaussianBlur(x, (0, 0), 2.0 * ty)
        x = x + p["ket_cau"] / 100 * 0.8 * (x - nen)
    if muc_mau:                                             # chi tiết + bù tối góc học từ ảnh mẫu
        he = [p["hoc_d1"], p["hoc_d2"], p["hoc_d3"], p["hoc_d4"]]
        if any(he):
            dai = _bang_tan(x, ty)
            # chi tiết nhỏ & kết cấu học từ mẫu chỉ áp ở viền rõ -> không làm nổi hạt nhiễu trên da, tường
            mn = _mat_na_canh(x * 255, 35, ty)
            dai[0], dai[1] = dai[0] * mn, dai[1] * np.clip(mn * 1.5 + 0.2, 0, 1)
            x = x + muc_mau * sum(h * d for h, d in zip(he, dai) if h)
        if p["hoc_bu_goc"]:
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            r4 = (np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)) / np.sqrt(2)) ** 4
            x = x + muc_mau * p["hoc_bu_goc"] / 100 * r4
    lab[..., 0] = np.clip(x, 0, 1) * 100
    f = np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB), 0, 1)

    # 5. Mức độ (Levels): RGB chung rồi từng kênh
    for i, ch in enumerate(KENH):
        den, trang = p[f"lv_{ch}_den"] / 255, p[f"lv_{ch}_trang"] / 255
        trung, ra0, ra1 = p[f"lv_{ch}_trung"], p[f"lv_{ch}_ra_den"] / 255, p[f"lv_{ch}_ra_trang"] / 255
        if den == 0 and trang == 1 and trung == 0 and ra0 == 0 and ra1 == 1:
            continue
        v = f if ch == "rgb" else f[..., i - 1]
        v = np.clip((v - den) / max(1e-3, trang - den), 0, 1) ** (2 ** (-trung / 100 * 1.5))
        v = ra0 + v * (ra1 - ra0)
        if ch == "rgb":
            f = v
        else:
            f[..., i - 1] = v

    # 6. Đường cong: tham số (4 vùng) + đường cong điểm từng kênh
    dc = p["duong_cong"]
    THANG = [[0, 0], [255, 255]]
    tham_so = [p["dc_toi"], p["dc_mau_toi"], p["dc_mau_sang"], p["dc_sang"]]
    if any(tham_so) or any(dc.get(ch, THANG) != THANG for ch in KENH):
        xs = np.linspace(0, 1, 1024).astype(np.float32)
        lut = xs.copy()
        for v, tam in zip(tham_so, (0.125, 0.375, 0.625, 0.875)):
            if v:
                lut = lut + v / 100 * 0.15 * np.exp(-((xs - tam) / 0.13) ** 2) * 4 * xs * (1 - xs)
        lut = np.clip(lut, 0, 1)
        lut = _ap_lut(lut, _lut_tu_diem(dc.get("rgb", [[0, 0], [255, 255]])))
        f = _ap_lut(f, lut)
        for i, ch in enumerate(("r", "g", "b")):
            if dc.get(ch, [[0, 0], [255, 255]]) != [[0, 0], [255, 255]]:
                f[..., i] = _ap_lut(f[..., i], _lut_tu_diem(dc[ch]))

    # 7. HSL + Hiệu chỉnh màu (cùng một lần đổi sang HSV)
    hsl_co = any(p[f"hsl_{t}_{k}"] for k, _, _ in MAU_HSL for t in "hsl")
    cal_co = any(p[f"cal_{k}_{t}"] for k in ("do", "la", "lam") for t in "hs")
    if hsl_co or cal_co:
        hsv = cv2.cvtColor(f, cv2.COLOR_RGB2HSV)          # H 0..360, S, V 0..1
        hue = hsv[..., 0]
        dh = np.zeros_like(hue)
        ks = np.ones_like(hue)
        kl = np.zeros_like(hue)
        if hsl_co:
            cs = [c for _, _, c in MAU_HSL]
            for i, (k, _, c) in enumerate(MAU_HSL):
                if not (p[f"hsl_h_{k}"] or p[f"hsl_s_{k}"] or p[f"hsl_l_{k}"]):
                    continue
                trai = cs[i - 1] - 360 if i == 0 else cs[i - 1]
                phai = cs[i + 1] if i < len(cs) - 1 else 360
                dd = (hue - c + 180) % 360 - 180
                w = np.where(dd < 0, 1 + dd / (c - trai), 1 - dd / (phai - c))
                w = np.clip(w, 0, 1)
                dh += w * p[f"hsl_h_{k}"] / 100 * 30
                ks += w * p[f"hsl_s_{k}"] / 100
                kl += w * p[f"hsl_l_{k}"] / 100 * 0.35
        if cal_co:
            for k, c in (("do", 0), ("la", 120), ("lam", 240)):
                dd = (hue - c + 180) % 360 - 180
                w = np.clip(1 - np.abs(dd) / 120, 0, 1)
                dh += w * p[f"cal_{k}_h"] / 100 * 25
                ks += w * p[f"cal_{k}_s"] / 100 * 0.5
        hsv[..., 0] = (hue + dh) % 360
        hsv[..., 1] = np.clip(hsv[..., 1] * np.maximum(ks, 0), 0, 1)
        hsv[..., 2] = np.clip(hsv[..., 2] * (1 + kl * hsv[..., 1]), 0, 1)
        f = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)

    # 8. Màu sắc chọn lọc (kiểu Photoshop, chế độ tương đối)
    if any(p[f"sc_{k}_{c}"] for k, _, _ in MAU_CHON_LOC for c in "cmyk"):
        mx, mn = f.max(axis=2), f.min(axis=2)
        mid = f.sum(axis=2) - mx - mn
        R, G, B = f[..., 0], f[..., 1], f[..., 2]
        luong = {
            "do": np.where(R >= mx, mx - mid, 0), "la": np.where(G >= mx, mx - mid, 0),
            "lam": np.where(B >= mx, mx - mid, 0), "vang": np.where(B <= mn, mid - mn, 0),
            "ngoc": np.where(R <= mn, mid - mn, 0), "hong": np.where(G <= mn, mid - mn, 0),
            "trang": np.clip((mn - 0.5) * 2, 0, 1), "den": np.clip((0.5 - mx) * 2, 0, 1),
            "trung": np.clip(1 - (np.abs(mx - 0.5) + np.abs(mn - 0.5)), 0, 1)}
        f = f.copy()
        for k, _, _ in MAU_CHON_LOC:
            vals = [p[f"sc_{k}_{c}"] / 100 for c in "cmyk"]
            if not any(vals):
                continue
            a = luong[k]
            for i in range(3):
                v = vals[i] + vals[3]
                if v:
                    ch = f[..., i]
                    f[..., i] = np.where(v > 0, ch - a * v * ch, ch + a * (-v) * (1 - ch))
        f = np.clip(f, 0, 1)

    # 9. Phân loại màu sắc (vùng tối / trung tính / sáng) + độ tươi, bão hoà
    lab = cv2.cvtColor(f, cv2.COLOR_RGB2LAB)
    x = lab[..., 0] / 100.0
    if any(p[f"cg_{v}_{t}"] for v in ("toi", "trung", "sang") for t in "sl"):
        m = 0.5 + p["cg_can"] / 100 * 0.3
        mu = 2.2 - p["cg_tron"] / 100 * 1.6
        w_t = np.clip((m - x) / m, 0, 1) ** mu
        w_s = np.clip((x - m) / (1 - m), 0, 1) ** mu
        w_m = np.clip(1 - w_t - w_s, 0, 1)
        for v, w in (("toi", w_t), ("trung", w_m), ("sang", w_s)):
            s, l = p[f"cg_{v}_s"], p[f"cg_{v}_l"]
            if s:
                g = _goc_lab_cua_hue(p[f"cg_{v}_h"])
                lab[..., 1] += w * s / 100 * 20 * np.cos(g)
                lab[..., 2] += w * s / 100 * 20 * np.sin(g)
            if l:
                lab[..., 0] += w * l / 100 * 15
    tuoi = p["do_tuoi"] + (10 if tu_dong else 0)
    if tuoi or p["bao_hoa"]:
        a, b = lab[..., 1], lab[..., 2]
        c = np.sqrt(a * a + b * b)
        k = (1 + p["bao_hoa"] / 100) * (1 + tuoi / 100 * (1 - np.clip(c / 50, 0, 1)))
        lab[..., 1], lab[..., 2] = a * k, b * k
    f = np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB), 0, 1)
    out = (f[..., ::-1] * 255 + 0.5).astype(np.uint8)
    tt = tom_tat_tu_dong(td) if td else ""
    if muc_mau:
        tt = (f"Mẫu: {p['lut'][:-5]} ({muc_mau * 100:.0f}%). " + tt).strip()
    return out, tt


# ===================== DA, MẮT, RĂNG (từng khuôn mặt) =====================
def _poly(mask, pts, val=1.0):
    cv2.fillPoly(mask, [np.round(pts).astype(np.int32)], val)


def _vung_mat(f, W, H):
    x, y, w, h = f["box"]
    x0, y0 = int(max(0, x - w * 0.6)), int(max(0, y - h * 0.6))
    x1, y1 = int(min(W, x + w * 1.6)), int(min(H, y + h * 2.0))
    return x0, y0, x1, y1


def _vung_chi_tiet(f, X0, Y0, X1, Y1, loai):
    """Mặt nạ 0..1 của các lớp phân vùng khuôn mặt chi tiết (f['fp'], xem mat_na_ai) trong vùng ảnh, hoặc None."""
    if f.get("fp") is None:
        return None
    return _mat_na_phan_vung({"seg": f["fp"]}, X0, Y0, X1, Y1, loai)


def mat_na_da_mat(f, roi_bgr, x0, y0, chi_tiet=False):
    """Mặt nạ vùng da mặt (0..1) trong ROI. chi_tiet: cắt thêm theo phân vùng khuôn mặt 19 lớp (bỏ tóc rủ, kính,
    mày, mắt, môi, nền lọt vào) – chỉ khi người dùng bật 'Mặt nạ chi tiết' và đã có kết quả phân vùng."""
    mk = _mat_na_da_mat_cu(f, roi_bgr, x0, y0)
    if chi_tiet:
        h, w = roi_bgr.shape[:2]
        da = _vung_chi_tiet(f, x0, y0, x0 + w, y0 + h, (1, 10, 14))      # da mặt, mũi, cổ
        if da is not None and da.sum() > 20:
            mk = mk * cv2.GaussianBlur(da, (0, 0), max(0.8, f["box"][2] * 0.012))
    return mk


def _mat_na_da_mat_cu(f, roi_bgr, x0, y0):
    h, w = roi_bgr.shape[:2]
    bx, by, bw, bh = f["box"]
    mk = np.zeros((h, w), np.float32)
    if f["lm"] is not None:
        lm = f["lm"] - [x0, y0]
        _poly(mk, lm[OVAL])
        # cổ dưới cằm
        c = lm[152]
        cv2.ellipse(mk, (int(c[0]), int(c[1] + bh * 0.15)), (int(bw * 0.28), int(bh * 0.3)), 0, 0, 360, 1, -1)
        bo = np.zeros_like(mk)
        for idx in (MAT_TRAI, MAT_PHAI, MOI_NGOAI):
            _poly(bo, lm[idx])
        for idx in (MAY_TRAI, MAY_PHAI):
            cv2.polylines(bo, [np.round(lm[idx]).astype(np.int32)], False, 1, max(2, int(bw * 0.04)))
        k = max(3, int(bw * 0.04)) | 1
        bo = cv2.dilate(bo, np.ones((k, k), np.uint8))
        mk = np.clip(mk - bo, 0, 1)
    else:
        cv2.ellipse(mk, (int(bx + bw / 2 - x0), int(by + bh * 0.62 - y0)),
                    (int(bw * 0.68), int(bh * 0.98)), 0, 0, 360, 1, -1)
    k = max(3, int(bw * 0.12)) | 1
    mk = cv2.GaussianBlur(mk, (k, k), 0)
    seg = _mat_na_phan_vung(f, x0, y0, x0 + w, y0 + h, (3,))         # 3 = da mặt (mô hình phân vùng)
    if seg is not None:
        # 02/12/2026: trước đây nhân với (mk > 0.05) – NGƯỠNG CỨNG theo hình bầu dục điểm mốc (đỉnh chỉ tới giữa trán)
        # -> lộ đường viền trên trán / quanh hàm, mặt trông như bị biến dạng. Nay: vùng ưu tiên MỞ RỘNG MỀM (lên chân
        # tóc, ra tai) để PHÂN VÙNG DA thật quyết định ranh giới; làm mượt bám cạnh. (Không lấy da thân: bàn tay chạm
        # cằm cũng là da thân – bị làm trắng theo.)
        r = max(3, int(bw * 0.25)) | 1
        vung = cv2.dilate((mk > 0.05).astype(np.float32), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r)))
        vung = np.clip(cv2.GaussianBlur(vung, (0, 0), max(1.0, bw * 0.10)) * 1.6, 0, 1)
        try:
            xam = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
            seg = np.clip(cv2.ximgproc.guidedFilter(xam, seg.astype(np.float32), max(2, int(bw * 0.03)), 2e-3), 0, 1)
        except Exception:                                            # noqa: BLE001
            seg = cv2.GaussianBlur(seg, (0, 0), max(1.0, bw * 0.02))
        return np.clip(mk * 0.25 + 0.75, 0, 1) * seg * vung
    sk = cv2.GaussianBlur(mau_da(roi_bgr).astype(np.float32) / 255, (5, 5), 0)
    return mk * np.clip(sk * 1.3 + (0.25 if f["lm"] is not None else 0), 0, 1)


def vung_mat_chi_tiet(f, roi_bgr, x0, y0, mk):
    """Mặt nạ từng vùng của khuôn mặt (bool, cỡ ROI) cho làm da kiểu EVOTO: da, mũi, mắt, viền mắt, mày, môi, tóc và
    "dac_diem" (vùng cấm xoá nốt). Lấy từ phân vùng 19 lớp (nếu có) HỢP với điểm mốc MediaPipe – mắt khép / nhìn xuống
    phân vùng hay nhận nhầm thành da (S52 P1453105), điểm mốc vẫn đúng."""
    h, w = roi_bgr.shape[:2]
    fw = f["box"][2]
    lay = lambda cl: _vung_chi_tiet(f, x0, y0, x0 + w, y0 + h, cl)
    co = f.get("fp") is not None
    z = np.zeros((h, w), bool)
    v = {ten: (lay(cl) > 0.5) if co else z.copy() for ten, cl in
         (("da", (1,)), ("mui", (10,)), ("may", (2, 3)), ("mat", (4, 5)), ("moi", (12, 13)), ("mieng", (11,)),
          ("toc", (17,)), ("kinh", (6,)))}
    if not co or v["da"].sum() < 50:
        v["da"] = mk > 0.5
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(3, int(fw * 0.05)) | 1,) * 2)
    dd = np.zeros((h, w), np.uint8)
    if f["lm"] is not None:
        lm = f["lm"] - [x0, y0]
        mat_lm = np.zeros((h, w), np.uint8)
        for idx in (MAT_TRAI, MAT_PHAI):
            _poly(mat_lm, lm[idx])
        v["mat"] = v["mat"] | (mat_lm > 0)
        for idx in (MAT_TRAI, MAT_PHAI, MOI_NGOAI):
            _poly(dd, lm[idx])
        for idx in (MAY_TRAI, MAY_PHAI):
            cv2.polylines(dd, [np.round(lm[idx]).astype(np.int32)], False, 1, max(2, int(fw * 0.05)))
        dd = cv2.dilate(dd, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(3, int(fw * 0.06)) | 1,) * 2))
    v["vien_mat"] = (cv2.dilate(v["mat"].astype(np.uint8), k) > 0) & ~v["mat"] & ~v["may"]
    v["da"] = (v["da"] | v["mui"]) & (mk > 0.2)
    v["dac_diem"] = v["may"] | v["mat"] | v["moi"] | v["mieng"] | v["toc"] | v["kinh"] | v["vien_mat"] | (dd > 0)
    return v


def _lab8(bgr_u8):
    """Lab theo thang 8-bit của OpenCV (L 0..255, a/b quanh 128) nhưng tính bằng SỐ THỰC – không làm tròn.
    Đổi qua lại bằng Lab 8-bit làm tròn cả vùng quanh mặt (kiểm thử S52: chỉnh một nút mặt làm 48% điểm ảnh đổi,
    điểm gần trắng 254 -> 255 – mất chi tiết váy trắng / vùng nắng). Bản số thực: điểm không chỉnh giữ y nguyên."""
    l = cv2.cvtColor(bgr_u8.astype(np.float32) / 255.0, cv2.COLOR_BGR2LAB)
    l[..., 0] *= 255.0 / 100.0
    l[..., 1:] += 128.0
    return l


def _bgr_tu_lab8(l8):
    """Ngược của _lab8 -> BGR uint8 (làm tròn một lần duy nhất ở cuối)."""
    l = l8.astype(np.float32).copy()
    l[..., 0] = np.clip(l[..., 0], 0, 255) * (100.0 / 255.0)
    l[..., 1:] = np.clip(l[..., 1:], 0, 255) - 128.0
    return np.clip(cv2.cvtColor(l, cv2.COLOR_LAB2BGR) * 255.0 + 0.5, 0, 255).astype(np.uint8)


def da_va_mau_mat(out_bgr, mats, p_chung):
    """Xử lý da + mắt + răng trên ảnh BGR, trả về BGR."""
    if not any(tham_so_mat(p_chung, f)[k] for f in mats for k in K_MAT if k != "van_da"):
        return out_bgr
    H, W = out_bgr.shape[:2]
    lab = _lab8(out_bgr)
    ct = bool(p_chung.get("mat_na_chi_tiet"))
    ds = []
    for f in mats:
        x0, y0, x1, y1 = _vung_mat(f, W, H)
        if x1 - x0 < 10 or y1 - y0 < 10:
            ds.append(None)
            continue
        mk = mat_na_da_mat(f, out_bgr[y0:y1, x0:x1], x0, y0, ct)
        r = mk > 0.5
        ds.append((x0, y0, x1, y1, mk, lab[y0:y1, x0:x1][r].mean(0) if r.sum() > 20 else None))
    tk = [d[5] for d in ds if d is not None and d[5] is not None]
    if not tk:
        return out_bgr
    dich_ab = np.median([t[1:] for t in tk], axis=0) - np.array([1.5, 3.0])
    da_lam = []

    for f, d in zip(mats, ds):
        if d is None or d[5] is None:
            continue
        x0, y0, x1, y1, mk, t = d
        p = tham_so_mat(p_chung, f)
        if not any(p[k] for k in K_MAT if k != "van_da"):
            continue
        fw = f["box"][2]
        l = lab[y0:y1, x0:x1].copy()
        m3 = mk[..., None]
        # 1. sáng mặt, đồng bộ, hồng hào
        dL = max(0.0, 168 - t[0]) * p["sang_mat"] / 100 + p["sang_da"] / 100 * 12
        dab = (dich_ab - t[1:]) * p["dong_bo_da"] / 100 + np.array([p["hong_da"] / 100 * 5, p["hong_da"] / 100 * 1.5])
        l += m3 * np.array([dL, dab[0], dab[1]], np.float32)
        # 2. bóng dầu
        if p["bong_dau"]:
            Lb = cv2.GaussianBlur(l[..., 0], (0, 0), max(1.5, fw / 12))
            l[..., 0] -= p["bong_dau"] / 100 * 0.8 * np.clip(l[..., 0] - Lb - 6, 0, None) * mk
        bgr = _bgr_tu_lab8(l)
        # 3–4. xoá mụn, xoá nếp nhăn, mịn da: tách tầng tần số (lam_dep_da.py) – giữ vân da & khối mặt
        if p.get("da_evoto"):
            # kiểu EVOTO (học từ 21 cặp mặt): vùng chính xác theo phân vùng 19 lớp + điểm mốc; xoá nốt chỉ ở da thật
            import lam_dep_da
            vung = vung_mat_chi_tiet(f, bgr, x0, y0, mk)
            bgr = lam_dep_da.lam_dep_evoto2(bgr, vung, fw, p["da_evoto"] / 100, p["xoa_mun"] / 100)
            if p.get("xoa_nhan_da") or p["min_da"]:
                bgr = lam_dep_da.lam_dep(bgr, vung["da"].astype(np.float32), fw, 0, p.get("xoa_nhan_da", 0) / 100,
                                         p["min_da"] / 100, p["van_da"] / 100)
        elif p["xoa_mun"] or p.get("xoa_nhan_da") or p["min_da"]:
            import lam_dep_da
            bgr = lam_dep_da.lam_dep(bgr, mk, fw, p["xoa_mun"] / 100, p.get("xoa_nhan_da", 0) / 100,
                                     p["min_da"] / 100, p["van_da"] / 100)
        l = _lab8(bgr)

        if f["lm"] is not None:
            lm = f["lm"] - [x0, y0]
            h, w = l.shape[:2]
            huong_xuong = lm[152] - lm[10]
            huong_xuong /= (np.linalg.norm(huong_xuong) + 1e-6)
            for mat in (MAT_TRAI, MAT_PHAI):
                pm = lm[mat]
                ew = np.linalg.norm(pm[0] - pm[8]) + 1e-6
                tam_duoi = pm[4] + huong_xuong * ew * 0.45
                # 5. quầng thâm & bọng mắt
                mk2 = np.zeros((h, w), np.float32)
                cv2.ellipse(mk2, (int(tam_duoi[0]), int(tam_duoi[1])), (int(ew * 0.6), int(ew * 0.33)),
                            float(np.degrees(np.arctan2(*(pm[8] - pm[0])[::-1]))), 0, 360, 1, -1)
                mk2 = cv2.GaussianBlur(mk2, (0, 0), max(1.0, ew * 0.12))
                if p["quang_tham"]:
                    ma = np.zeros((h, w), np.float32)
                    mc = tam_duoi + huong_xuong * ew * 0.6
                    cv2.circle(ma, (int(mc[0]), int(mc[1])), max(2, int(ew * 0.3)), 1, -1)
                    if (ma > 0).sum() > 5:
                        Lmuc = float(l[..., 0][ma > 0].mean())
                        Lnho = cv2.GaussianBlur(l[..., 0], (0, 0), max(1.0, ew * 0.15))
                        l[..., 0] += p["quang_tham"] / 100 * np.clip(Lmuc - Lnho, 0, 30) * mk2 * 0.9
                        l[..., 2] += p["quang_tham"] / 100 * np.clip(128 + 4 - l[..., 2], 0, 6) * mk2
                if p["bong_mat"]:
                    a1 = cv2.GaussianBlur(l[..., 0], (0, 0), max(0.8, ew * 0.06))
                    a2 = cv2.GaussianBlur(l[..., 0], (0, 0), max(2.0, ew * 0.3))
                    l[..., 0] += (a2 - a1) * mk2 * p["bong_mat"] / 100 * 0.8
                # 6. mắt
                me = np.zeros((h, w), np.float32)
                _poly(me, pm)
                me = cv2.GaussianBlur(me, (0, 0), max(0.6, ew * 0.04))
                if me.sum() < 3:
                    continue
                if p["mat_sang"]:
                    l[..., 0] += me * p["mat_sang"] / 100 * 12
                if p["trang_mat"]:
                    trong = me > 0.5
                    if trong.any():
                        Lm = l[..., 0][trong].mean()
                        trang = np.clip((l[..., 0] - Lm) / 20 + 0.5, 0, 1) * me
                        k = p["trang_mat"] / 100
                        l[..., 1] = l[..., 1] - (l[..., 1] - 128) * 0.7 * k * trang
                        l[..., 2] = l[..., 2] - (l[..., 2] - 128) * 0.4 * k * trang
                        l[..., 0] += 8 * k * trang
                if p["net_mat"]:
                    mo = cv2.GaussianBlur(l[..., 0], (0, 0), max(0.7, ew * 0.04))
                    l[..., 0] += (l[..., 0] - mo) * me * p["net_mat"] / 100 * 1.2
                if p.get("mi_dam"):
                    vien = np.zeros((h, w), np.float32)
                    cv2.polylines(vien, [np.round(pm).astype(np.int32)], True, 1, max(1, int(ew * 0.12)))
                    vien = cv2.GaussianBlur(vien, (0, 0), max(0.6, ew * 0.05))
                    Lv = float(l[..., 0][vien > 0.3].mean()) if (vien > 0.3).any() else 128.0
                    toi = np.clip((Lv - l[..., 0]) / 30 + 0.4, 0, 1)
                    l[..., 0] -= p["mi_dam"] / 100 * 14 * vien * toi
                if p.get("trong_den") and len(lm) > 477:
                    tam_mong = lm[468] if mat is MAT_TRAI else lm[473]
                    vong = lm[469] if mat is MAT_TRAI else lm[474]
                    rr = max(1.5, float(np.linalg.norm(vong - tam_mong)))
                    mi = np.zeros((h, w), np.float32)
                    cv2.circle(mi, (int(tam_mong[0]), int(tam_mong[1])), int(rr + 0.5), 1, -1)
                    mi = cv2.GaussianBlur(mi, (0, 0), max(0.5, rr * 0.25)) * me
                    if (mi > 0.5).any():
                        tb = float(l[..., 0][mi > 0.5].mean())
                        k = p["trong_den"] / 100
                        l[..., 0] += ((l[..., 0] - tb) * 0.6 * k) * mi
                        mo = cv2.GaussianBlur(l[..., 0], (0, 0), max(0.5, rr * 0.15))
                        l[..., 0] += (l[..., 0] - mo) * 0.8 * k * mi
            # 7. răng
            if p["trang_rang"]:
                mr = np.zeros((h, w), np.float32)
                _poly(mr, lm[MOI_TRONG])
                mieng = _vung_chi_tiet(f, x0, y0, x1, y1, (11,)) if ct else None     # khoang miệng thật
                if mieng is not None and (mr * mieng > 0).sum() > 8:
                    mr = mr * mieng
                if (mr > 0).sum() > 8:
                    Lm = l[..., 0][mr > 0].mean()
                    rang = np.clip((l[..., 0] - Lm) / 15 + 0.5, 0, 1) * np.clip(1 - (l[..., 1] - 142) / 10, 0, 1)
                    rang = cv2.GaussianBlur(mr * rang, (3, 3), 0)
                    k = p["trang_rang"] / 100
                    l[..., 2] = l[..., 2] - (l[..., 2] - 128) * 0.75 * k * rang
                    l[..., 1] = l[..., 1] - (l[..., 1] - 128) * 0.4 * k * rang
                    l[..., 0] += 10 * k * rang
            # 8. môi
            if p.get("mau_moi") or p.get("moi_do") or p.get("vien_moi"):
                mm = np.zeros((h, w), np.float32)
                _poly(mm, lm[MOI_NGOAI])
                trong = np.zeros((h, w), np.float32)
                _poly(trong, lm[MOI_TRONG])
                mm = np.clip(mm - cv2.dilate(trong, np.ones((3, 3), np.uint8)), 0, 1)
                moi = _vung_chi_tiet(f, x0, y0, x1, y1, (12, 13)) if ct else None     # môi thật, trong vùng điểm mốc nới rộng
                if moi is not None:
                    gan = cv2.dilate((mm > 0).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32)
                    if (moi * gan > 0).sum() > 8:
                        mm = moi * gan
                mmb = cv2.GaussianBlur(mm, (0, 0), max(0.6, fw * 0.012))
                if p.get("mau_moi"):
                    k = 1 + p["mau_moi"] / 100 * 0.6
                    l[..., 1] = 128 + (l[..., 1] - 128) * (1 + (k - 1) * mmb)
                    l[..., 2] = 128 + (l[..., 2] - 128) * (1 + (k - 1) * mmb)
                if p.get("moi_do"):
                    l[..., 1] += p["moi_do"] / 100 * 9 * mmb
                    l[..., 2] -= p["moi_do"] / 100 * 2 * mmb
                if p.get("vien_moi"):
                    vien = cv2.GaussianBlur(cv2.dilate(mm, np.ones((3, 3), np.uint8)) - cv2.erode(mm, np.ones((3, 3), np.uint8)),
                                            (0, 0), max(0.6, fw * 0.01))
                    mo = cv2.GaussianBlur(l[..., 0], (0, 0), max(0.7, fw * 0.015))
                    l[..., 0] += (l[..., 0] - mo) * p["vien_moi"] / 100 * 1.6 * np.clip(vien * 2, 0, 1)
            # 9. tạo khối (dodge & burn) theo điểm mặt
            if p.get("khoi_sang") or p.get("khoi_toi"):
                Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
                def dom(diem, sig):
                    a = np.zeros((h, w), np.float32)
                    for q in diem:
                        a = np.maximum(a, np.exp(-((X - q[0]) ** 2 + (Y - q[1]) ** 2) / (2 * sig * sig)))
                    return a
                tam = (lm[234] + lm[454]) / 2
                vao = lambda q, t: q + (tam - q) * t
                if p.get("khoi_sang"):
                    sang = np.maximum.reduce([dom([lm[151], (lm[151] + lm[9]) / 2], fw * 0.11),
                                              dom([lm[6], lm[197], lm[195]], fw * 0.045),
                                              dom([lm[116], lm[345]], fw * 0.085),
                                              dom([lm[175]], fw * 0.06)])
                    l[..., 0] += p["khoi_sang"] / 100 * 10 * sang * mk
                if p.get("khoi_toi"):
                    toi = np.maximum.reduce([dom([vao(lm[i], 0.08) for i in (172, 136, 150, 397, 365, 379)], fw * 0.07),
                                             dom([lm[116] + (lm[136] - lm[116]) * 0.55, lm[345] + (lm[365] - lm[345]) * 0.55], fw * 0.07),
                                             dom([lm[54], lm[284]], fw * 0.07)])
                    l[..., 0] -= p["khoi_toi"] / 100 * 9 * toi * mk
        lab[y0:y1, x0:x1] = l
        da_lam.append((x0, y0, x1, y1))
    # chỉ ghi lại đúng các vùng mặt đã chỉnh -> phần còn lại của ảnh giữ nguyên từng điểm ảnh
    kq = out_bgr.copy()
    for x0, y0, x1, y1 in da_lam:
        kq[y0:y1, x0:x1] = _bgr_tu_lab8(lab[y0:y1, x0:x1])
    return kq


# ===================== BIẾN DẠNG KHUÔN MẶT =====================
def _keo(dx, dy, X, Y, c, v, r):
    d2 = ((X - c[0]) ** 2 + (Y - c[1]) ** 2) / (r * r)
    w = np.where(d2 < 1, (1 - d2) ** 2, 0)
    dx -= v[0] * w
    dy -= v[1] * w


def _phong(dx, dy, X, Y, c, r, s):
    d2 = ((X - c[0]) ** 2 + (Y - c[1]) ** 2) / (r * r)
    f = np.where(d2 < 1, s * (1 - d2) ** 2, 0)
    dx -= (X - c[0]) * f
    dy -= (Y - c[1]) * f


def tao_hinh_mat(out, mats, p_chung):
    keys = ("thon_mat", "v_line", "dai_cam", "mat_to", "thon_mui", "co_mieng")
    if not any(tham_so_mat(p_chung, f)[k] for f in mats for k in keys):
        return out
    H, W = out.shape[:2]
    for f in mats:
        if f["lm"] is None:
            continue
        p = tham_so_mat(p_chung, f)
        if not any(p[k] for k in keys):
            continue
        x0, y0, x1, y1 = _vung_mat(f, W, H)
        lm = f["lm"] - [x0, y0]
        h, w = y1 - y0, x1 - x0
        Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
        dx = np.zeros((h, w), np.float32)
        dy = np.zeros((h, w), np.float32)
        ngang = lm[454] - lm[234]
        fw = np.linalg.norm(ngang) + 1e-6
        ngang = ngang / fw
        doc = lm[152] - lm[10]
        fh = np.linalg.norm(doc) + 1e-6
        doc = doc / fh
        tam = (lm[234] + lm[454]) / 2

        def vao_trong(P):
            return -ngang * np.sign(np.dot(P - tam, ngang))

        t = p["thon_mat"] / 100
        if t:
            for i in GO_MA_TRAI + GO_MA_PHAI:
                P = lm[i]
                muc = 0.6 + 0.4 * np.clip(np.dot(P - tam, doc) / (fh * 0.5), 0, 1)
                _keo(dx, dy, X, Y, P, vao_trong(P) * t * fw * 0.018 * muc, fw * 0.22)
        t = p["v_line"] / 100
        if t:
            for i in HAM_TRAI + HAM_PHAI:
                P = lm[i]
                _keo(dx, dy, X, Y, P, vao_trong(P) * t * fw * 0.016 - doc * t * fw * 0.004, fw * 0.17)
        t = p["dai_cam"] / 100
        if t:
            for i in CAM:
                _keo(dx, dy, X, Y, lm[i], doc * t * fh * 0.01, fw * 0.2)
        t = p["mat_to"] / 100
        if t:
            for mat, mong in ((MAT_TRAI, 468), (MAT_PHAI, 473)):
                pm = lm[mat]
                ew = np.linalg.norm(pm[0] - pm[8])
                c = lm[mong] if len(lm) > 473 else pm.mean(0)
                _phong(dx, dy, X, Y, c, ew * 1.0, t * 0.22)
        t = p["thon_mui"] / 100
        if t:
            nw = np.linalg.norm(lm[358] - lm[129]) + 1e-6
            for i in (129, 358):
                _keo(dx, dy, X, Y, lm[i], vao_trong(lm[i]) * t * nw * 0.1, nw * 0.45)
        t = p["co_mieng"] / 100
        if t:
            mw = np.linalg.norm(lm[291] - lm[61])
            _phong(dx, dy, X, Y, (lm[13] + lm[14]) / 2, mw * 0.8, t * 0.14)
        roi = out[y0:y1, x0:x1]
        out[y0:y1, x0:x1] = cv2.remap(roi, X + dx, Y + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return out


# ===================== DÁNG NGƯỜI =====================
def dang_nguoi(out, mats, p):
    H, W = out.shape[:2]
    if not mats:
        return out
    if p["thon_nguoi"]:
        s = p["thon_nguoi"] / 100 * 0.07
        xs = np.arange(W, dtype=np.float32)
        ys = np.arange(H, dtype=np.float32)
        dx = np.zeros((H, W), np.float32)
        for f in mats:
            x, y, w, h = f["box"]
            cx, R = x + w / 2, 2.0 * w
            d = (xs - cx) / R
            gx = np.where(np.abs(d) < 1, (xs - cx) * s * (1 - d * d) ** 2, 0).astype(np.float32)
            gy = smoothstep((ys - (y + h * 1.15)) / (0.6 * h)).astype(np.float32)
            dx += gy[:, None] * gx[None, :]
        X, Y = np.meshgrid(xs, ys)
        out = cv2.remap(out, X + dx, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if p["keo_chan"]:
        cao = np.median([f["box"][3] for f in mats])
        y_hong = np.median([f["box"][1] + f["box"][3] for f in mats]) + 2.6 * cao
        ys = np.arange(H, dtype=np.float32)
        k = 1 + p["keo_chan"] / 100 * smoothstep((ys - y_hong) / (0.08 * H))
        di = np.cumsum(k) - k[0]
        nguon = np.interp(ys, di, ys).astype(np.float32)
        mapy = np.repeat(nguon[:, None], W, 1)
        mapx = np.repeat(np.arange(W, dtype=np.float32)[None, :], H, 0)
        out = cv2.remap(out, mapx, mapy, cv2.INTER_LANCZOS4)
    return out


# ===================== HOÀN THIỆN =====================
def do_nghieng(bgr):
    img = thu_nho(bgr, 1600)
    h, w = img.shape[:2]
    canh = cv2.Canny(cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (3, 3), 0), 50, 150)
    lines = cv2.HoughLinesP(canh, 1, np.pi / 360, 80, minLineLength=int(0.08 * max(h, w)), maxLineGap=10)
    if lines is None:
        return 0.0
    goc, dai = [], []
    for x1, y1, x2, y2 in lines[:, 0]:
        lech = ((np.degrees(np.arctan2(y2 - y1, x2 - x1)) + 45) % 90) - 45
        if abs(lech) <= 5:
            goc.append(lech)
            dai.append(np.hypot(x2 - x1, y2 - y1))
    if len(goc) < 6:
        return 0.0
    o = np.argsort(goc)
    goc, dai = np.array(goc)[o], np.array(dai)[o]
    tv = float(goc[np.searchsorted(np.cumsum(dai), dai.sum() / 2)])
    if dai[np.abs(goc - tv) <= 1].sum() / dai.sum() < 0.35 or abs(tv) < 0.4:
        return 0.0
    return tv


def cat_xoay(out, p):
    """Xoay / phóng / dịch khung do người dùng tự chỉnh. Luôn lấp kín khung, không lộ góc trống."""
    goc, phong = p["xoay"], p["phong"] / 100
    if not goc and phong == 1:
        return out
    H, W = out.shape[:2]
    r = np.radians(abs(goc))
    can = np.cos(r) + np.sin(r) * max(W / H, H / W)     # phóng tối thiểu để không lộ góc khi xoay
    s = can * phong
    M = cv2.getRotationMatrix2D((W / 2, H / 2), -goc, s)
    du = max(0.0, s - can) / s                          # phần dư cho phép dịch khung
    M[0, 2] -= p["dich_ngang"] / 100 * du * W / 2 * s
    M[1, 2] -= p["dich_doc"] / 100 * du * H / 2 * s
    return cv2.warpAffine(out, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)


def khu_nhieu_canh(img, p, mats=None):
    """Khử nhiễu độ sáng kiểu 'non-local means': hạt nhiễu mất, viền mắt / sợi tóc vẫn giữ.
    Trên khuôn mặt chỉ khử một nửa, để mặt nhỏ trong ảnh nhóm không bị nhoè mất mắt, mi."""
    v = p.get("kn_canh", 0)
    if not v:
        return img
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    L0 = lab[..., 0]
    L = cv2.fastNlMeansDenoising(L0, None, h=1.5 + v / 100 * 9, templateWindowSize=7, searchWindowSize=15)
    if mats:
        H, W = L0.shape
        mm = np.zeros((H, W), np.float32)
        for f in mats:
            x, y, w, h = [int(t) for t in f["box"]]
            cv2.ellipse(mm, (x + w // 2, y + h // 2), (int(w * 0.6), int(h * 0.75)), 0, 0, 360, 0.5, -1)
        mm = cv2.GaussianBlur(mm, (0, 0), 3)
        L = (L * (1 - mm) + L0 * mm).astype(np.uint8)
    lab[..., 0] = L
    k = v / 100
    for c in (1, 2):
        lab[..., c] = cv2.addWeighted(lab[..., c], 1 - k, cv2.GaussianBlur(lab[..., c], (0, 0), 1.2), k, 0)
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def _mat_na_canh(L, nguong, ty=1.0):
    """Mặt nạ 0..1: 1 ở viền rõ (mắt, mi, môi, sợi tóc, chữ), 0 ở da và vùng phẳng.
    L: độ sáng 0..255. nguong 0..100 (giống thanh 'Masking' của Lightroom)."""
    g = cv2.GaussianBlur(L.astype(np.float32), (0, 0), 0.8 * ty)
    g = cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    t = nguong / 100 * 60
    return cv2.GaussianBlur(np.clip((g - t) / (t * 0.5 + 8), 0, 1), (0, 0), 1.0 * ty)


def chi_tiet_khu_nhieu(out, p):
    H, W = out.shape[:2]
    ty = max(H, W) / CANH_DAI_IN
    if int(p["khu_nhieu_nc"]):
        out = cv2.fastNlMeansDenoisingColored(out, None, 3, 4, 7, 21)
    if p["giam_nhieu_mau"] or p["khu_nhieu_hat"]:
        lab = cv2.cvtColor(out, cv2.COLOR_BGR2LAB)
        k = p["giam_nhieu_mau"] / 100
        if k:
            for c in (1, 2):
                mo = cv2.GaussianBlur(lab[..., c], (0, 0), (0.6 + 2.0 * k) * ty)
                lab[..., c] = cv2.addWeighted(lab[..., c], 1 - min(1, k * 1.5), mo, min(1, k * 1.5), 0)
        kh = p["khu_nhieu_hat"] / 100
        if kh:
            lab[..., 0] = cv2.addWeighted(lab[..., 0], 1 - kh, cv2.bilateralFilter(lab[..., 0], 5, 4 + 20 * kh, 3), kh, 0)
        out = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    return out


def sac_net_va_hat(out, p):
    H, W = out.shape[:2]
    ty = max(H, W) / CANH_DAI_IN
    if not (p["do_sac_net"] or p["nhieu_hat"]):
        return out
    lab = cv2.cvtColor(out, cv2.COLOR_BGR2LAB).astype(np.float32)
    if p["do_sac_net"]:
        mo = cv2.GaussianBlur(lab[..., 0], (0, 0), max(0.3, p.get("net_ban_kinh", 1.0)) * ty)
        chi_tiet = lab[..., 0] - mo
        if p.get("net_nguong", 0):
            chi_tiet *= _mat_na_canh(lab[..., 0], p["net_nguong"], ty)
        goc_L = lab[..., 0].copy()
        moi = goc_L + p["do_sac_net"] / 100 * chi_tiet
        # chống quầng: không cho điểm ảnh sáng hơn / tối hơn các điểm quanh nó quá 3 mức
        k = np.ones((3, 3), np.uint8)
        lab[..., 0] = np.clip(moi, cv2.erode(goc_L, k) - 3, cv2.dilate(goc_L, k) + 3)
    if p["nhieu_hat"]:
        hat = np.random.default_rng(7).normal(0, p["nhieu_hat"] / 100 * 12, (H, W)).astype(np.float32)
        lab[..., 0] += cv2.GaussianBlur(hat, (0, 0), 0.6 * ty)
    return cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)


def sua_meo_hinh(out, p):
    """Méo hình kiểu thùng / gối của ống kính góc rộng. Dương = kéo phần giữa phình ra ngoài bị nén lại."""
    if not p["meo_hinh"]:
        return out
    H, W = out.shape[:2]
    k = p["meo_hinh"] / 100 * 0.12
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2, H / 2
    r2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (cx * cx + cy * cy)
    s = (1 + k * r2) / (1 + max(k, 0))                 # phóng bù để không lộ mép trống
    return cv2.remap(out, cx + (xx - cx) * s, cy + (yy - cy) * s, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def chinh(img, mats, p, goc_nghieng=0.0, tra_tom_tat=False):
    img = khu_nhieu_canh(img, p, mats)                 # 1. sạch hạt nhiễu trước mọi bước
    out, tom_tat = mau_sac(img, p)
    if p.get("hdr_ai"):                                # AI cân sáng cục bộ (tone-map HDR giữ cạnh)
        import hdr_ai
        out = hdr_ai.can_sang(out, float(p["hdr_ai"]) / 100)
    if mats:
        out = phuc_hoi_mat(out, mats, p, THU_MUC_GOC)  # 6. AI phục hồi mặt (nếu bật)
        out = da_va_mau_mat(out, mats, p)              # da, tạo khối, mắt, môi, răng
        out = toc_va_da_than(out, mats, p)             # 5. tóc, da cổ vai tay
        out = che_hoi(out, mats, p)                    # che chân tóc thưa / da đầu lộ
    out = xoa_nhan_ao(out, mats, p)                    # xoá nhăn quần áo (+ bản đồ sáng tối Evoto: cả ảnh KHÔNG có người)
    if mats:
        out = tao_hinh_mat(out, mats, p)
        out = dang_nguoi(out, mats, p)
    out = chi_tiet_khu_nhieu(out, p)
    out = sua_meo_hinh(out, p)
    out = cat_xoay(out, p)
    out = sac_net_va_hat(out, p)
    return (out, tom_tat) if tra_tom_tat else out


# ===================== PHẦN MỀM (máy chủ + giao diện) =====================
import io, re, json, time, threading, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import unquote, quote

CONG = 8765
THU_MUC_GOC = os.path.dirname(os.path.abspath(__file__))
THU_MUC_CONG_THUC = os.path.join(THU_MUC_GOC, "CAI SAN")         # nơi lưu cài sẵn (preset) + bảng màu .cube


def _chuyen_thu_muc_cu():
    """Bản cũ lưu ở 'CONG THUC' -> chuyển sang 'CAI SAN' (1 lần)."""
    cu = os.path.join(THU_MUC_GOC, "CONG THUC")
    if not os.path.isdir(cu):
        return
    os.makedirs(THU_MUC_CONG_THUC, exist_ok=True)
    for f in os.listdir(cu):
        ten = "_IN_TU_DONG.json" if f == "IN LAY LIEN.json" else f
        dich = os.path.join(THU_MUC_CONG_THUC, ten)
        if not os.path.exists(dich):
            try:
                os.replace(os.path.join(cu, f), dich)
            except OSError:
                pass


_chuyen_thu_muc_cu()
try:
    tao_thu_muc_nhan_dien()
except Exception:
    pass
THU_MUC_XUAT = os.path.join(THU_MUC_GOC, "ANH CHINH THU")
CANH_DAI_XEM = 1800
CANH_DAI_TIM_MAT = 2900


def jpeg_nhung_lon_nhat(data):
    """File RAW (RW2...) có nhúng sẵn ảnh JPEG do máy ảnh xử lý. rawpy chỉ lấy bản xem trước nhỏ
    (1920px), nên tự tìm bản JPEG LỚN NHẤT (thường là bản đủ độ phân giải, vd 5776px) ở đầu file."""
    tot = None
    dem = 0
    for m in re.finditer(b"\xff\xd8\xff", data[:8_000_000]):
        s = m.start()
        e = data.rfind(b"\xff\xd9", s, min(len(data), s + 60_000_000))
        if e < 0:
            continue
        im = cv2.imdecode(np.frombuffer(data[s:e + 2], np.uint8), cv2.IMREAD_COLOR)
        if im is not None and (tot is None or im.size > tot.size):
            tot = im
            if max(im.shape[:2]) >= 2500:      # đã gặp bản đủ độ phân giải -> dừng
                break
        dem += 1
        if dem >= 6:
            break
    return tot


# Giải mã RAW bằng bộ máy RAW của macOS (Core Image – cùng bộ máy với Ảnh / Xem trước / Finder): màu, đường cong tông
# và sửa ống kính (méo, tối góc) theo hồ sơ máy ảnh của Apple. So trên S52 P1410149: gần EVOTO hơn hẳn ảnh JPEG nhúng
# của máy (đen sâu p1 4.7 vs 12.2, tương phản 22.3 vs 18.9; EVOTO 2.7 / 24.4). False = dùng ảnh JPEG nhúng như trước.
RAW_MAC = True
# Nền "như EVOTO": bảng màu 3D học từ 18 cặp ảnh S52 (giải mã macOS -> ảnh EVOTO xuất không chỉnh). Ảnh để riêng kiểm
# tra: lệch màu ΔE 4–7 -> 1.9–2.7 (gần như không nhận ra khi đặt cạnh). None = không áp (như macOS).
RAW_BANG_MAU = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mau_raw", "evoto_s5m2.cube")
# [RAW-04] Bảng màu trên học từ máy Panasonic S5M2 -> chỉ áp cho RAW Panasonic (.rw2). Đo 06/12 (so ảnh Evoto xuất):
# Sony A7M4 24 ảnh bỏ bảng màu lệch ít hơn ở 23/24 (ΔE 6,96 -> 5,41; sau khớp thanh 3,53 -> 2,94); Panasonic 23 ảnh giữ
# bảng màu tốt hơn ở 15/23 (5,52 so 5,90). None = áp cho mọi máy (như trước 06/12).
RAW_BANG_MAU_MAY = (".rw2",)
# Sửa ống kính của macOS (méo hình) CẮT khung: ảnh S5M2 + 50 mm bị phóng ~1,23 % quanh tâm so với Evoto / khung cảm
# biến (đo 9 ảnh S52: 1,0115–1,0130). Evoto giữ khung gần như không sửa (lệch ≤ 0,2 %). Tối góc không đổi khi tắt.
# False = không sửa méo (khung như Evoto) – dùng cho chế độ "như EVOTO"; True = như macOS.
RAW_SUA_ONG_KINH = True
# Ống kính MÉO MẠNH (góc rộng / zoom: thông số méo ghi trong RW2 > MEO_PHAI_SUA) thì LUÔN nắn, kể cả chế độ "như EVOTO":
# Evoto có nắn (đo 03/12, P1076xxx: không nắn lệch ~13 % ở góc, chỉ 15 % điểm khớp -> học màu loang lổ). Ống 50 mm méo
# ~0,5 % giữ như cũ (dữ liệu đã học không đổi khung).
MEO_PHAI_SUA = 0.015
ONG_EVOTO_KHONG_NAN = (b"LUMIX S 18-40",)      # ống Evoto KHÔNG nắn (đo PANA3812: không nắn khớp 78 %, nắn chỉ 19 %)
TI_LE_KHUNG_SUA = 1.0123          # khung có sửa = khung không sửa phóng chừng này quanh tâm (để đổi dữ liệu học cũ)


def _doc_cube(duong):
    """File .cube -> (cỡ, dữ liệu float32 RGBA theo thứ tự Core Image: r chạy nhanh nhất)."""
    n, ds = 0, []
    with open(duong, encoding="utf-8", errors="ignore") as fh:
        for d in fh:
            d = d.strip()
            if d.startswith("LUT_3D_SIZE"):
                n = int(d.split()[1])
            elif d and (d[0].isdigit() or d[0] in "-."):
                ds.append([float(x) for x in d.split()[:3]])
    a = np.asarray(ds, np.float32)
    if not n or len(a) != n ** 3:
        raise ValueError("File .cube không hợp lệ")
    return n, np.concatenate([a, np.ones((len(a), 1), np.float32)], 1).tobytes()
# Giữ dữ liệu VÙNG SÁNG: trước đây ảnh RAW xuất thẳng ra 8-bit -> mọi điểm sáng hơn trắng bị cắt phẳng (S52: 1–29 % điểm/ảnh,
# trời thành mảng xanh lơ trơn, váy trắng mất nếp). Nay lấy thêm khoảng sáng thật trong RAW (extendedDynamicRangeAmount)
# rồi NÉN MỀM phần trên 'goi' vào [goi, 1): dốc 1 ở gối nên tông trung không đổi, điểm sáng nhất (tới 'tran') mới chạm
# trắng; 'tron' = tỉ lệ nén giữ sắc (1) / nén từng kênh về trắng như phim (0). None = như cũ (cắt cứng).
RAW_GIU_SANG = {"edr": 1.0, "goi": 0.80, "tran": 1.6, "tron": 0.5}
_KL_NEN_SANG = """kernel vec4 nen_sang(__sample s, float g, float w, float tron) {
  vec3 c = max(s.rgb, vec3(0.0));
  float x = max(c.r, max(c.g, c.b));
  float k = 1.0 - g;
  float t = max(x - g, 0.0) / k;
  float y = min(g + k * t * (1.0 + t / (w * w)) / (1.0 + t), 1.0);
  vec3 giu = x > g ? c * (y / x) : c;
  vec3 tt = max(c - vec3(g), vec3(0.0)) / k;
  vec3 yy = min(vec3(g) + k * tt * (vec3(1.0) + tt / (w * w)) / (vec3(1.0) + tt), vec3(1.0));
  vec3 tung = mix(c, yy, step(vec3(g), c));
  return vec4(mix(tung, giu, tron), s.a);
}"""


def _nen_vung_sang(anh, khung):
    """Nén mềm vùng sáng (trong không gian sRGB gamma) bằng nhân Core Image – chạy trên GPU, gần như không tốn thêm."""
    import Quartz
    gs = RAW_GIU_SANG
    if "kl" not in _CI:
        _CI["kl"] = Quartz.CIColorKernel.kernelWithString_(_KL_NEN_SANG)
    g = float(gs.get("goi", 0.8))
    w = float((gs.get("tran", 1.6) - g) / (1 - g))
    anh = Quartz.CIFilter.filterWithName_keysAndValues_("CILinearToSRGBToneCurve", "inputImage", anh, None).outputImage()
    anh = _CI["kl"].applyWithExtent_arguments_(khung, [anh, g, w, float(gs.get("tron", 0.5))])
    return Quartz.CIFilter.filterWithName_keysAndValues_("CISRGBToneCurveToLinear", "inputImage", anh, None).outputImage()


_UTI_RAW = {".rw2": "com.panasonic.rw2-raw-image", ".cr2": "com.canon.cr2-raw-image", ".cr3": "com.canon.cr3-raw-image",
            ".nef": "com.nikon.raw-image", ".arw": "com.sony.arw-raw-image", ".dng": "com.adobe.raw-image",
            ".raf": "com.fuji.raw-image", ".orf": "com.olympus.raw-image"}
_CI = {}


def do_meo_rw2(data):
    """Độ méo ống kính lớn nhất (biến thiên tỉ lệ theo bán kính, 0.13 = 13 %) đọc từ thẻ 0x0119 của RW2; 0 nếu không có."""
    import struct
    try:
        if data[:4] != b"IIU\x00":
            return 0.0
        off = struct.unpack_from("<I", data, 4)[0]
        for i in range(struct.unpack_from("<H", data, off)[0]):
            the, _, _, vt = struct.unpack_from("<HHII", data, off + 2 + 12 * i)
            if the == 0x0119:
                v = struct.unpack_from("<16h", data, vt)
                a, b, c = v[8] / 32768, v[4] / 32768, v[11] / 32768
                r2 = np.linspace(0, 1, 41) ** 2
                q = (1 + a * r2 + b * r2 ** 2 + c * r2 ** 3) / (1 + v[5] / 32768)
                return float(q.max() - q.min())
    except (struct.error, IndexError, ZeroDivisionError):
        pass
    return 0.0


def phai_nan(data):
    """Chế độ "như EVOTO": ảnh này có phải nắn méo để khung giống Evoto không."""
    return do_meo_rw2(data) > MEO_PHAI_SUA and not any(x in data[:262144] for x in ONG_EVOTO_KHONG_NAN)


def giai_ma_raw_mac(data, ext, ti_le=1.0):
    """RAW -> ảnh BGR 8-bit sRGB, đúng chiều, đã sửa ống kính. None nếu máy không hỗ trợ (không phải macOS…)."""
    try:
        import objc
        import Quartz
        from Foundation import NSData
        if "ctx" not in _CI:
            _CI["loc"] = objc.lookUpClass("CIRAWFilter")
            _CI["ctx"] = Quartz.CIContext.contextWithOptions_(
                {Quartz.kCIContextWorkingColorSpace: Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceExtendedLinearSRGB),
                 Quartz.kCIContextCacheIntermediates: False})   # [PHN-04] mỗi RAW chỉ giải một lần: giữ ảnh trung gian chỉ tốn bộ nhớ GPU
            _CI["srgb"] = Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB)
        with objc.autorelease_pool():
            loc = _CI["loc"].filterWithImageData_identifierHint_(NSData.dataWithBytes_length_(data, len(data)),
                                                                 _UTI_RAW.get(ext))
            if loc is None:
                return None
            if ti_le < 1:
                loc.setScaleFactor_(float(ti_le))
            if loc.respondsToSelector_("setLensCorrectionEnabled:"):
                loc.setLensCorrectionEnabled_(bool(RAW_SUA_ONG_KINH) or phai_nan(data))
            if RAW_GIU_SANG and loc.respondsToSelector_("setExtendedDynamicRangeAmount:"):
                loc.setExtendedDynamicRangeAmount_(float(RAW_GIU_SANG.get("edr", 1.0)))
            anh = loc.outputImage()
            if anh is None:
                return None
            if RAW_GIU_SANG:
                try:
                    anh = _nen_vung_sang(anh, anh.extent())
                except Exception:
                    pass
            if RAW_BANG_MAU and os.path.isfile(RAW_BANG_MAU) and (RAW_BANG_MAU_MAY is None or ext in RAW_BANG_MAU_MAY):  # [RAW-04]
                if _CI.get("cube_tep") != RAW_BANG_MAU:
                    n, du_lieu = _doc_cube(RAW_BANG_MAU)
                    _CI.update(cube_tep=RAW_BANG_MAU, cube_n=n, cube=du_lieu)
                from Foundation import NSData as _ND
                loc_mau = Quartz.CIFilter.filterWithName_("CIColorCubeWithColorSpace")
                loc_mau.setValue_forKey_(_CI["cube_n"], "inputCubeDimension")
                loc_mau.setValue_forKey_(_ND.dataWithBytes_length_(_CI["cube"], len(_CI["cube"])), "inputCubeData")
                loc_mau.setValue_forKey_(_CI["srgb"], "inputColorSpace")
                loc_mau.setValue_forKey_(anh, "inputImage")
                anh = loc_mau.outputImage()
            khung = anh.extent()
            w, h = int(khung.size.width), int(khung.size.height)
            buf = bytearray(w * h * 4)
            _CI["ctx"].render_toBitmap_rowBytes_bounds_format_colorSpace_(anh, buf, w * 4, khung, Quartz.kCIFormatRGBA8,
                                                                          _CI["srgb"])
        return cv2.cvtColor(np.frombuffer(bytes(buf), np.uint8).reshape(h, w, 4), cv2.COLOR_RGBA2BGR)
    except Exception:
        return None


def xoay_theo_raw(im, data):
    """Ảnh JPEG nhúng trong RAW luôn nằm ngang; chiều thật khi chụp (máy xoay dọc) ghi riêng trong file RAW.
    Không xoay theo đó thì ảnh chụp dọc hiện nằm ngang (S52 P1410149: flip 5). Ảnh nhỏ trên dải ảnh vốn đã đúng chiều."""
    try:
        import rawpy
        with rawpy.imread(io.BytesIO(data)) as raw:
            flip = raw.sizes.flip
    except Exception:
        return im
    xoay = {3: cv2.ROTATE_180, 5: cv2.ROTATE_90_COUNTERCLOCKWISE, 6: cv2.ROTATE_90_CLOCKWISE}.get(flip)
    return cv2.rotate(im, xoay) if xoay is not None else im


RAW_DU_PHONG = []           # ảnh phải dùng JPEG nhúng thay cho RAW (học màu sẽ từ chối các ảnh này)


def doc_anh_bytes(data, ten=""):
    ext = os.path.splitext(ten)[1].lower()
    if ext in (".rw2", ".cr2", ".cr3", ".nef", ".arw", ".raf", ".dng"):
        if RAW_MAC:
            for lan in range(2):                           # máy đang thiếu bộ nhớ / GPU bận: thử lại một lần trước khi
                im = giai_ma_raw_mac(data, ext)            # đành dùng ảnh JPEG nhúng (khác màu, khác khung hình)
                if im is not None:
                    return im
                if lan == 0:
                    time.sleep(0.3)
            RAW_DU_PHONG.append(ten)
            del RAW_DU_PHONG[:-200]
            print(time.strftime("%H:%M:%S"), "RAW: macOS không giải mã được", ten, "– dùng ảnh JPEG nhúng", file=sys.stderr)
        im = jpeg_nhung_lon_nhat(data)
        if im is not None and max(im.shape[:2]) >= 2500:
            return xoay_theo_raw(im, data)
        try:
            import rawpy
            with rawpy.imread(io.BytesIO(data)) as raw:
                return cv2.cvtColor(raw.postprocess(use_camera_wb=True), cv2.COLOR_RGB2BGR)
        except Exception:
            return im
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


class TT:
    mau_goc = mau_chinh = None
    khoa = threading.Lock()
    ten = None
    goc = xem = anh_in = None
    mats = []          # theo toạ độ ảnh gốc
    nghieng = 0.0


def mats_cho(img):
    return doi_ty_le(TT.mats, max(img.shape[:2]) / max(TT.goc.shape[:2]))


def jpg(img, q=90):
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tobytes()


_TEN_CU = {"do_net": "do_sac_net", "khu_nhieu": "giam_nhieu_mau", "ro_net": "do_ro"}


def doc_tham_so(d):
    """Đọc thông số từ giao diện / công thức đã lưu. Hiểu cả công thức lưu từ phiên bản cũ."""
    import copy
    p = copy.deepcopy(MAC_DINH)
    d = dict(d or {})
    for cu, moi in _TEN_CU.items():
        if cu in d and moi not in d:
            d[moi] = d[cu]
    if "che_do" not in d and ("auto_mau" in d or "auto_sang" in d):
        d["che_do"] = 1 if (float(d.get("auto_mau", 0) or 0) or float(d.get("auto_sang", 0) or 0)) else 0
    if "sac_thai" not in d and "tint" in d:
        d["sac_thai"] = float(d["tint"]) * 1.5
    if "nhiet_do_k" not in d and "nhiet_do" in d:
        d["nhiet_do_k"] = min(5000, max(2000, 5000 + float(d["nhiet_do"]) * 15))
    if isinstance(d.get("nhom"), dict):
        hop_le = dict(NHOM_MAT)
        p["nhom"] = {g: {"tong": float(c.get("tong", 100)),
                         "rieng": {k: float(v) for k, v in (c.get("rieng") or {}).items() if k in K_MAT}}
                     for g, c in d["nhom"].items() if g in hop_le and isinstance(c, dict)}
    for k in p:
        if k not in d or d[k] is None or k == "nhom":
            continue
        if isinstance(MAC_DINH[k], str):
            p[k] = str(d[k])
            continue
        if k == "duong_cong":
            if isinstance(d[k], dict):
                p[k] = {ch: [[float(a), float(b)] for a, b in d[k].get(ch, p[k][ch])][:16] for ch in KENH}
        else:
            try:
                p[k] = float(d[k])
            except (TypeError, ValueError):
                pass
    return p


def thong_tin_mat():
    """Danh sách mặt gửi cho giao diện: khung (tỉ lệ 0..1), vai đã nhận ra, nhóm gán tay."""
    H, W = TT.goc.shape[:2]
    return [{"x": f["box"][0] / W, "y": f["box"][1] / H, "w": f["box"][2] / W, "h": f["box"][3] / H,
             "vai": f.get("vai", ""), "nhom": f.get("nhom", ""), "nhan_duoc": f.get("emb") is not None}
            for f in TT.mats]


# ===================== KIỂM TRA CHẤT LƯỢNG ẢNH SAU KHI CHỈNH (QC) =====================
# So ảnh trước và sau khi chỉnh để bắt các lỗi hay gặp: cháy sáng / mất chi tiết tối thêm, màu rực
# (chữ LED, hoa, áo đỏ) bị bạc hoặc đổi màu, đồ trắng bị ám màu, quầng sáng, nhiễu tăng,
# khuôn mặt bị nhoè / biến dạng / "thành người khác", da quá tối / sáng / màu lạ.
# Mỗi lỗi có mức "nặng" (nên sửa ngay) hoặc "nhẹ" (ghi lại để xem).
def _lab_f(img):
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab[..., 0] *= 100 / 255
    lab[..., 1:] -= 128
    return lab


def _uoc_luong_H(a, b):
    """Phép biến đổi hình học từ ảnh a sang ảnh b (bù xoay / cắt / phóng). Lỗi thì coi như trùng khít."""
    try:
        sift = cv2.SIFT_create(1500)
        g = lambda x: cv2.createCLAHE(2.0, (8, 8)).apply(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY))
        k1, d1 = sift.detectAndCompute(g(a), None)
        k2, d2 = sift.detectAndCompute(g(b), None)
        tot = [m for m, n in cv2.BFMatcher().knnMatch(d1, d2, k=2) if m.distance < 0.75 * n.distance]
        if len(tot) >= 30:
            H, inl = cv2.findHomography(np.float32([k1[m.queryIdx].pt for m in tot]),
                                        np.float32([k2[m.trainIdx].pt for m in tot]), cv2.RANSAC, 3.0)
            if H is not None and inl.sum() >= 20:
                return H
    except Exception:
        pass
    return np.eye(3)


def _loi(ds, ma, nang, ten, chi_tiet=""):
    ds.append({"ma": ma, "nang": bool(nang), "ten": ten, "chi_tiet": chi_tiet})


def kiem_tra_chat_luong(truoc, sau, mats, thu_muc, xet_mat=True):
    """truoc: ảnh trước khi chỉnh, sau: ảnh đã chỉnh, mats: khuôn mặt theo toạ độ 'truoc'.
    Trả về {"loi": [...], "mn_mau_hong": mặt nạ màu rực bị hỏng (toạ độ 'sau', 1000px), "H": ...}."""
    loi = []
    a, b = thu_nho(truoc, 1000), thu_nho(sau, 1000)
    H = _uoc_luong_H(a, b)
    hb, wb = b.shape[:2]
    a_w = cv2.warpPerspective(a, H, (wb, hb), flags=cv2.INTER_AREA)
    hop = cv2.warpPerspective(np.full(a.shape[:2], 255, np.uint8), H, (wb, hb)) > 0
    hop = cv2.erode(hop.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    A, B = _lab_f(a_w), _lab_f(b)
    n = max(1, int(hop.sum()))
    # 1. cháy sáng / mất chi tiết tối mới sinh ra do chỉnh
    # chỉ tính chỗ ảnh gốc CÒN chi tiết (dưới 235) mà sau khi chỉnh bị trắng xoá; tường vốn gần trắng thì bỏ qua
    k3 = np.ones((3, 3), np.uint8)
    chay = (cv2.erode(((b.max(2) >= 254) & (a_w.max(2) < 235) & hop).astype(np.uint8), k3) > 0).sum() / n
    if chay > 0.004:
        _loi(loi, "chay_sang", chay > 0.02, "Cháy sáng thêm", f"{chay * 100:.1f}% ảnh mất chi tiết vùng sáng (váy, áo trắng, đèn)")
    den = (cv2.erode(((b.max(2) <= 3) & (a_w.max(2) > 20) & hop).astype(np.uint8), k3) > 0).sum() / n
    if den > 0.006:
        _loi(loi, "mat_toi", den > 0.03, "Mất chi tiết vùng tối", f"{den * 100:.1f}% ảnh đen kịt (tóc, vest đen)")
    # 2. màu rực bị bạc / đổi màu (lỗi kiểu chữ LED)
    cA, cB = np.hypot(A[..., 1], A[..., 2]), np.hypot(B[..., 1], B[..., 2])
    ruc = hop & (cA > 30) & (A[..., 0] > 45)
    mn_hong = None
    if ruc.sum() > 150:
        hA, hB = np.arctan2(A[..., 2], A[..., 1]), np.arctan2(B[..., 2], B[..., 1])
        lech_hue = np.degrees(np.abs(np.angle(np.exp(1j * (hB - hA)))))
        hong = ruc & ((cB < 0.5 * cA) | (lech_hue > 30))
        tl = hong.sum() / ruc.sum()
        if tl > 0.12:
            mn_hong = cv2.dilate(hong.astype(np.uint8), np.ones((5, 5), np.uint8))
            _loi(loi, "mau_ruc", tl > 0.25, "Màu rực bị bạc / đổi màu",
                 f"{tl * 100:.0f}% vùng màu rực (chữ LED, hoa, áo màu) bị mất màu hoặc lệch màu")
    # 3. đồ trắng / tường trắng bị ám màu
    trang = hop & (cA < 8) & (A[..., 0] > 75)
    if trang.sum() > 500:
        am_a, am_b = float(np.median(B[..., 1][trang])), float(np.median(B[..., 2][trang]))
        if np.hypot(am_a, am_b) > 9:
            huong = ("hồng" if am_a > 4 else "xanh lá" if am_a < -4 else "") + (" vàng" if am_b > 6 else " xanh dương" if am_b < -6 else "")
            _loi(loi, "am_mau", np.hypot(am_a, am_b) > 15, "Màu trắng bị ám", f"đồ trắng ám{huong} (a* {am_a:+.0f}, b* {am_b:+.0f})")
    # 4. nhiễu tăng ở vùng phẳng, quầng sáng quanh viền
    gA = cv2.magnitude(cv2.Sobel(A[..., 0], cv2.CV_32F, 1, 0), cv2.Sobel(A[..., 0], cv2.CV_32F, 0, 1))
    phang = hop & (gA < np.percentile(gA[hop], 30))
    hf = lambda L: np.abs(L - cv2.GaussianBlur(L, (0, 0), 1.0))
    nA, nB = float(hf(A[..., 0])[phang].mean()), float(hf(B[..., 0])[phang].mean())
    if nB > 2.2 * nA + 0.15:
        _loi(loi, "nhieu", nB > 3.5 * nA + 0.3, "Nhiễu / sạn tăng", f"hạt nhiễu tăng {nB / max(nA, 1e-3):.1f} lần (giảm Độ sắc nét, tăng Khử nhiễu)")
    canh = hop & (gA > np.percentile(gA[hop], 92))
    k = np.ones((5, 5), np.uint8)
    # bù trước mọi thay đổi sáng tối mềm (phơi sáng, tương phản...), chỉ còn lại quầng hẹp quanh viền
    # trước hết đưa ảnh gốc qua đúng "đường cong sáng tối" mà cài sẵn đã áp (học từ chính 2 ảnh),
    # để thay đổi tông (phơi sáng, LUT, đường cong) không bị tính nhầm thành quầng
    bin_ = np.clip(A[..., 0][hop], 0, 99.9).astype(np.int32)
    dem = np.bincount(bin_, minlength=100)
    tb = np.bincount(bin_, B[..., 0][hop], minlength=100) / np.maximum(dem, 1)
    co = dem > 20
    duong = np.interp(np.arange(100), np.flatnonzero(co), tb[co]) if co.sum() >= 2 else np.arange(100, dtype=np.float64)
    A_t = np.interp(A[..., 0], np.arange(100) + 0.5, duong).astype(np.float32)
    A_k = A_t + cv2.GaussianBlur(B[..., 0] - A_t, (0, 0), 8)
    vuot = np.maximum(B[..., 0] - cv2.dilate(A_k, k), cv2.erode(A_k, k) - B[..., 0])
    quang = (cv2.dilate(canh.astype(np.uint8), k) > 0) & (vuot > 8)
    if quang.sum() / max(1, canh.sum()) > 0.06:
        _loi(loi, "quang", quang.sum() / max(1, canh.sum()) > 0.15, "Quầng sáng quanh viền",
             "viền tóc / vai / váy có quầng (giảm Độ sắc nét, Độ rõ, tăng Mặt nạ làm nét)")
    # 5. khuôn mặt
    if xet_mat and mats:
        sA = 1000 / max(truoc.shape[:2]) if max(truoc.shape[:2]) > 1000 else 1.0
        sB = 1000 / max(sau.shape[:2]) if max(sau.shape[:2]) > 1000 else 1.0
        Hf = np.diag([1 / sB, 1 / sB, 1]) @ H @ np.diag([sA, sA, 1])          # toạ độ ảnh lớn
        bo = _bo_nhan_nguoi(thu_muc)
        Lt, Ls = _lab_f(truoc), _lab_f(sau)
        hong_mat = []
        for i, f in enumerate(mats):
            x, y, w, h = [float(v) for v in f["box"]]
            if w < 24:
                continue
            p4 = cv2.perspectiveTransform(np.float32([[[x, y], [x + w, y], [x + w, y + h], [x, y + h]]]), Hf)[0]
            X0, Y0 = p4.min(0)
            X1, Y1 = p4.max(0)
            hs, ws = sau.shape[:2]
            if X0 < 0 or Y0 < 0 or X1 > ws or Y1 > hs:
                continue
            bt = (int(x), int(y), int(w), int(h))
            bs = (int(X0), int(Y0), int(X1 - X0), int(Y1 - Y0))
            ct = truoc[bt[1]:bt[1] + bt[3], bt[0]:bt[0] + bt[2]]
            cs = sau[bs[1]:bs[1] + bs[3], bs[0]:bs[0] + bs[2]]
            if ct.size == 0 or cs.size == 0:
                continue
            ten = {"co_dau": "cô dâu", "chu_re": "chú rể"}.get(f.get("vai"), f"mặt {i + 1}")
            # 5a. hình dạng (so ở độ phân giải thấp: da mịn hơn không ảnh hưởng, méo / vẽ lại thì lệch)
            g1 = cv2.resize(cv2.cvtColor(ct, cv2.COLOR_BGR2GRAY), (24, 24), interpolation=cv2.INTER_AREA).astype(np.float32)
            g2 = cv2.resize(cv2.cvtColor(cs, cv2.COLOR_BGR2GRAY), (24, 24), interpolation=cv2.INTER_AREA).astype(np.float32)
            g1, g2 = (g1 - g1.mean()) / (g1.std() + 1e-6), (g2 - g2.mean()) / (g2.std() + 1e-6)
            ncc = float((g1 * g2).mean())
            # 5b. còn là cùng một người không
            giong = None
            if bo is not None:
                try:
                    e1, e2 = dac_trung_mat(truoc, bt, bo), dac_trung_mat(sau, bs, bo)
                    if e1 is not None and e2 is not None:
                        giong = float(e1 @ e2)
                except Exception:
                    giong = None
            # 5c. độ nét vùng mắt
            mt = cv2.cvtColor(ct[int(.25 * bt[3]):int(.5 * bt[3])], cv2.COLOR_BGR2GRAY)
            ms = cv2.cvtColor(cs[int(.25 * bs[3]):int(.5 * bs[3])], cv2.COLOR_BGR2GRAY)
            net = None
            if mt.size and ms.size:
                ms = cv2.resize(ms, (mt.shape[1], mt.shape[0]))
                # độ nét tương đối (chia cho độ tương phản) -> ảnh tối đi / sáng lên không bị tính là nhoè
                dn = lambda x: cv2.Laplacian(x, cv2.CV_32F).var() / (float(x.astype(np.float32).var()) + 1.0)
                net = float(dn(ms) / (dn(mt) + 1e-6))
            if ncc < 0.80 or (giong is not None and giong < 0.55):
                hong_mat.append(i)
                _loi(loi, "bien_dang", True, f"Khuôn mặt bị biến dạng / khác người ({ten})",
                     f"giống hình dạng {ncc * 100:.0f}%" + (f", giống người {giong * 100:.0f}%" if giong is not None else ""))
            elif net is not None and net < 0.4:
                hong_mat.append(i)
                _loi(loi, "nhoe_mat", True, f"Khuôn mặt bị nhoè ({ten})", f"chi tiết mắt còn {net * 100:.0f}% so với ảnh gốc")
            # 5d. độ sáng, màu da
            da = Ls[bs[1] + int(.5 * bs[3]):bs[1] + int(.68 * bs[3]), bs[0] + int(.15 * bs[2]):bs[0] + int(.85 * bs[2])].reshape(-1, 3)
            if len(da) > 20:
                Ld, ad, bd = np.median(da, 0)
                if Ld < 38 or Ld > 88:
                    _loi(loi, "sang_mat", Ld < 30 or Ld > 93, f"Mặt {'quá tối' if Ld < 38 else 'quá sáng'} ({ten})", f"L* {Ld:.0f}")
                hue = np.degrees(np.arctan2(bd, ad))
                if np.hypot(ad, bd) > 6 and not (10 <= hue <= 80):
                    _loi(loi, "mau_da", False, f"Màu da bất thường ({ten})", f"da ngả {'hồng tím' if hue < 10 else 'xanh / vàng chanh'} (a* {ad:+.0f}, b* {bd:+.0f})")
    gop, thu_tu = {}, []
    for l in loi:
        if "(" in l["ten"] and l["ma"] in ("bien_dang", "nhoe_mat", "sang_mat", "mau_da"):
            k = (l["ma"], l["ten"].split(" (")[0])
            if k not in gop:
                gop[k] = dict(l, ai=[])
                thu_tu.append(gop[k])
            gop[k]["ai"].append(l["ten"].split(" (")[1].rstrip(")"))
            gop[k]["nang"] |= l["nang"]
        else:
            thu_tu.append(l)
    for l in thu_tu:
        if "ai" in l:
            l["ten"] = f"{l['ten'].split(' (')[0]}: {', '.join(l['ai'][:6])}" + (f" và {len(l['ai']) - 6} người khác" if len(l["ai"]) > 6 else "")
    return {"loi": thu_tu, "mn_mau_hong": mn_hong, "H": H, "kt": (hb, wb)}


def sua_loi_mau(truoc, sau, qc):
    """Tự vá: màu rực bị hỏng -> lấy lại màu (a*, b*) của ảnh gốc ở đúng chỗ đó, giữ độ sáng đã chỉnh;
    cháy sáng mới -> nén nhẹ vùng sáng nhất cho có lại chi tiết."""
    ma = {l["ma"] for l in qc["loi"]}
    if not ma & {"mau_ruc", "chay_sang"}:
        return sau, []
    da_sua = []
    out = sau.copy()
    hs, ws = sau.shape[:2]
    if "mau_ruc" in ma and qc.get("mn_mau_hong") is not None:
        sA = 1000 / max(truoc.shape[:2]) if max(truoc.shape[:2]) > 1000 else 1.0
        sB = 1000 / max(sau.shape[:2]) if max(sau.shape[:2]) > 1000 else 1.0
        Hf = np.diag([1 / sB, 1 / sB, 1]) @ qc["H"] @ np.diag([sA, sA, 1])
        tw = cv2.warpPerspective(truoc, Hf, (ws, hs), flags=cv2.INTER_LINEAR)
        m = cv2.GaussianBlur(cv2.resize(qc["mn_mau_hong"].astype(np.float32), (ws, hs)), (0, 0), 2)[..., None]
        la, lb = cv2.cvtColor(tw, cv2.COLOR_BGR2LAB).astype(np.float32), cv2.cvtColor(out, cv2.COLOR_BGR2LAB).astype(np.float32)
        lb[..., 1:] = lb[..., 1:] * (1 - m) + la[..., 1:] * m
        out = cv2.cvtColor(np.clip(lb, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
        da_sua.append("lấy lại màu gốc cho vùng màu rực bị hỏng")
    if "chay_sang" in ma:
        lab = cv2.cvtColor(out, cv2.COLOR_BGR2LAB).astype(np.float32)
        L = lab[..., 0]
        nguong = 225.0
        L = np.where(L > nguong, nguong + (L - nguong) * 0.55, L)
        lab[..., 0] = L
        out = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
        da_sua.append("nén vùng sáng nhất để giữ chi tiết váy / áo trắng")
    return out, da_sua


def tham_so_an_toan(p):
    """Bản 'an toàn' của cài sẵn khi mặt bị lỗi: tắt AI phục hồi & tạo hình mặt, giảm mịn da, khử nhiễu, xoá nhăn."""
    q = dict(p)
    tat = {"phuc_hoi"} | {it["k"] for t in GIAO_DIEN if t["tab"] == "Khuôn mặt" for s in t["sections"]
                          for it in s["items"] if it.get("t") == "slider" and it["k"] in ("thon_mat", "v_line", "dai_cam", "mat_to", "thon_mui", "co_mieng")}
    for k in tat:
        q[k] = 0
    q["min_da"] = p.get("min_da", 0) * 0.6
    q["kn_canh"] = p.get("kn_canh", 0) * 0.5
    q["xoa_nhan"] = p.get("xoa_nhan", 0) * 0.5
    nhom = {}
    for g, c in (p.get("nhom") or {}).items():
        r = {k: (0 if k in tat else v * (0.6 if k == "min_da" else 1)) for k, v in (c.get("rieng") or {}).items()}
        nhom[g] = {"tong": min(c.get("tong", 100), 100), "rieng": r}
    q["nhom"] = nhom
    return q


# ===================== MÁY IN: hồ sơ màu (ICC) & xuất file =====================
# Hồ sơ ICC của máy in DNP mô tả chính xác màu nào máy in ra được và in ra trông thế nào.
# - "Xem thử như bản in" (soft proof): màn hình hiện đúng màu sẽ in ra -> chỉnh ảnh theo bản in, không theo màn hình.
# - "Chuyển màu theo máy in khi xuất": đổi màu ảnh sang hồ sơ máy in trước khi gửi in (chỉ dùng khi
#   driver máy in KHÔNG tự quản lý màu, nếu không sẽ bị chuyển 2 lần -> phải in thử để chọn).
MAC_DINH_MAY_IN = {"icc": "", "y_dinh": "perceptual", "xem_thu": 0, "chuyen_khi_in": 0}
_BIEN_DOI = {}


def _tep_may_in():
    return os.path.join(THU_MUC_CONG_THUC, "_MAY_IN.json")


def doc_may_in():
    d = dict(MAC_DINH_MAY_IN)
    try:
        with open(_tep_may_in(), encoding="utf-8") as fh:
            d.update(json.load(fh))
    except Exception:
        pass
    return d


def luu_may_in(d):
    os.makedirs(THU_MUC_CONG_THUC, exist_ok=True)
    g = dict(MAC_DINH_MAY_IN)
    g.update({k: d[k] for k in MAC_DINH_MAY_IN if k in d})
    with open(_tep_may_in(), "w", encoding="utf-8") as fh:
        json.dump(g, fh, ensure_ascii=False, indent=2)
    return g


def ds_icc():
    """Hồ sơ màu tìm được: mọi file trong Claude/ICC + các hồ sơ có chữ DNP / RX1 trong thư viện màu của Mac."""
    kq = {}
    rieng = os.path.join(THU_MUC_GOC, "ICC")
    os.makedirs(rieng, exist_ok=True)
    for f in sorted(os.listdir(rieng)):
        if f.lower().endswith((".icc", ".icm")) and not f.startswith("._"):   # bỏ file rác exFAT
            kq[f] = os.path.join(rieng, f)
    for goc in ("/Library/ColorSync/Profiles", os.path.expanduser("~/Library/ColorSync/Profiles"), "/Library/Printers"):
        if not os.path.isdir(goc):
            continue
        for duong, _, files in os.walk(goc):
            if duong.count(os.sep) - goc.count(os.sep) > 4:
                continue
            for f in files:
                if f.lower().endswith((".icc", ".icm")) and any(t in f.lower() for t in ("dnp", "rx1", "ds-rx", "dsrx")):
                    kq.setdefault(f, os.path.join(duong, f))
    return kq


def _ImageCms():
    from PIL import ImageCms
    return ImageCms


def _y_dinh(ImageCms, ten):
    I = getattr(ImageCms, "Intent", None)
    bang = {"perceptual": 0, "relative": 1, "saturation": 2, "absolute": 3}
    return I(bang.get(ten, 0)) if I else bang.get(ten, 0)


def _co(ImageCms, ten):
    F = getattr(ImageCms, "Flags", None)
    return getattr(F, ten) if F else ImageCms.FLAGS[ten]


def _bien_doi(icc, y_dinh, loai):
    khoa = (icc, y_dinh, loai, os.path.getmtime(icc))
    if khoa not in _BIEN_DOI:
        ImageCms = _ImageCms()
        srgb = ImageCms.createProfile("sRGB")
        mi = ImageCms.getOpenProfile(icc)
        if loai == "xem":
            co = _co(ImageCms, "SOFTPROOFING") | _co(ImageCms, "BLACKPOINTCOMPENSATION")
            bd = ImageCms.buildProofTransform(srgb, srgb, mi, "RGB", "RGB", _y_dinh(ImageCms, "relative"),
                                              _y_dinh(ImageCms, y_dinh), flags=co)
        else:
            bd = ImageCms.buildTransform(srgb, mi, "RGB", "RGB", _y_dinh(ImageCms, y_dinh),
                                         flags=_co(ImageCms, "BLACKPOINTCOMPENSATION"))
        _BIEN_DOI[khoa] = bd
    return _BIEN_DOI[khoa]


def _duong_icc(may):
    return ds_icc().get(may.get("icc") or "")


def xem_thu_in(bgr, may=None):
    """Soft proof: trả về ảnh BGR trông như bản in (để hiện trên màn hình)."""
    may = may or doc_may_in()
    icc = _duong_icc(may)
    if not icc or not int(may.get("xem_thu", 0)):
        return bgr
    from PIL import Image
    ImageCms = _ImageCms()
    im = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    im = ImageCms.applyTransform(im, _bien_doi(icc, may.get("y_dinh", "perceptual"), "xem"))
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


def _srgb_bytes():
    ImageCms = _ImageCms()
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def tiff_in_bytes(bgr, may=None):
    """File TIFF 8 bit, nén LZW (không mất chất lượng), 300 dpi, có gắn hồ sơ màu - để gửi máy in."""
    import io
    from PIL import Image
    may = may or doc_may_in()
    im = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    icc = _duong_icc(may)
    if icc and int(may.get("chuyen_khi_in", 0)):
        im = _ImageCms().applyTransform(im, _bien_doi(icc, may.get("y_dinh", "perceptual"), "in"))
        with open(icc, "rb") as fh:
            ho_so = fh.read()
    else:
        ho_so = _srgb_bytes()
    b = io.BytesIO()
    im.save(b, format="TIFF", compression="tiff_lzw", dpi=(300, 300), icc_profile=ho_so)
    return b.getvalue()


def jpg_khach_bytes(bgr, chat_luong=97, exif=b""):
    """JPEG chất lượng cao gửi khách: không nén màu (4:4:4), hồ sơ sRGB (xem đúng màu trên điện thoại), EXIF (ngày chụp…)."""
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).save(
        b, format="JPEG", quality=int(chat_luong), subsampling=0, optimize=True, dpi=(300, 300), icc_profile=_srgb_bytes(),
        exif=exif or b"")
    return b.getvalue()


TEN_IN = "_IN_TU_DONG"        # bản chụp của cài sẵn mà dây chuyền in tự động đang dùng


def ds_mau():
    """Danh sách cài sẵn (mới nhất trên cùng) + cài sẵn đang dùng để in."""
    kq = []
    if os.path.isdir(THU_MUC_CONG_THUC):
        for f in os.listdir(THU_MUC_CONG_THUC):
            ten, duoi = os.path.splitext(f)
            if duoi != ".json" or ten.startswith(("_", ".")):     # "._x.json" là file rác exFAT
                continue
            duong = os.path.join(THU_MUC_CONG_THUC, f)
            try:
                with open(duong, encoding="utf-8") as fh:
                    j = json.load(fh)
            except Exception:
                j = {}
            bc = j.get("bao_cao_mau") or {}
            mt = os.path.getmtime(duong)
            kq.append({"ten": ten, "mau": bool(j.get("lut")), "de": bc.get("de_sau"), "_mt": mt,
                       "ngay": time.strftime("%H:%M %d/%m/%Y", time.localtime(mt))})
    kq.sort(key=lambda c: -c["_mt"])
    for c in kq:
        c.pop("_mt")
    dang_in = None
    f = os.path.join(THU_MUC_CONG_THUC, TEN_IN + ".json")
    if os.path.exists(f):
        try:
            with open(f, encoding="utf-8") as fh:
                j = json.load(fh)
        except Exception:
            j = {}
        dang_in = {"nguon": j.get("nguon") or "(không tên)",
                   "ngay": time.strftime("%H:%M %d/%m", time.localtime(os.path.getmtime(f)))}
    return {"cai_san": kq, "dang_in": dang_in}


def dem_dang_ky():
    return {k: len(v) for k, v in doc_dang_ky()["vai"].items()}


def ten_an_toan(t):
    return re.sub(r'[\\/:*?"<>|]', "_", t).strip()[:60] or "cong_thuc"


TRANG = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chỉnh ảnh - Loop</title>
<style>
:root{--nen:#16171a;--the:#222429;--the2:#2b2e34;--chu:#e9e9ea;--phu:#9a9ca3;--vien:#34373e;--nhan:#e0a060;--ray:#3a3d44}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,system-ui,sans-serif;background:var(--nen);color:var(--chu);font-size:14px}
.khung{display:flex;height:100vh}
.anh{flex:1;display:flex;align-items:center;justify-content:center;padding:16px;position:relative;overflow:hidden}
#vo{position:relative;line-height:0;display:none}
#hinh{cursor:zoom-in;max-width:calc(100vw - 480px);max-height:calc(100vh - 32px);border-radius:3px;box-shadow:0 6px 30px #000a}
#phu,#luoi{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
#luoi{display:none;background-image:linear-gradient(to right,#fff8 1px,transparent 1px),linear-gradient(to bottom,#fff8 1px,transparent 1px);background-size:10% 10%;outline:1px solid #fff8}
.trong{color:var(--phu);text-align:center;line-height:1.9}
.nhan-goc{position:absolute;top:24px;left:24px;background:#000b;color:#fff;padding:4px 10px;border-radius:4px;font-size:13px;display:none}
.dang{position:absolute;top:24px;right:24px;font-size:13px;color:var(--phu)}
.ben{width:400px;background:var(--the);border-left:1px solid var(--vien);display:flex;flex-direction:column}
.dau{padding:12px 14px 6px}
.hist{position:relative;margin:6px 14px 4px;background:#0d0e10;border-radius:6px;height:118px}
.hist canvas{width:100%;height:100%;display:block}
.cat{position:absolute;top:4px;font-size:11px;padding:2px 6px;border-radius:4px;background:#0009;color:#aaa;cursor:pointer;border:1px solid transparent}
.cat.bat{border-color:#fff;color:#fff}.cat.trai{left:4px}.cat.phai{right:4px}
.tabs{display:flex;flex-wrap:wrap;gap:4px;padding:8px 14px;border-bottom:1px solid var(--vien)}
.tabs button{flex:1 1 22%;padding:7px 4px;font-size:12.5px;background:var(--the2);border:0;color:var(--chu);border-radius:6px;cursor:pointer}
.tabs button.chon{background:var(--nhan);color:#111;font-weight:600}
.than{flex:1;overflow-y:auto;padding:0 14px 14px}
details{border-bottom:1px solid var(--vien);padding:4px 0 10px}
summary{cursor:pointer;font-weight:650;font-size:15px;padding:10px 0 4px;list-style:none}
summary::before{content:"▸ ";color:var(--phu)}details[open] summary::before{content:"▾ "}
.tt{margin:10px 0}.tt label{display:flex;justify-content:space-between;align-items:center;font-size:13.5px;color:#cfd0d4;margin-bottom:4px}
.tt.tat{opacity:.35;pointer-events:none}
input.so{width:64px;background:transparent;border:1px solid transparent;color:var(--chu);text-align:right;font:inherit;font-size:13px;border-radius:4px;padding:1px 4px}
input.so:hover,input.so:focus{border-color:var(--vien);outline:none}
input[type=range]{-webkit-appearance:none;appearance:none;width:100%;height:4px;border-radius:3px;background:var(--ray);outline:none}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:16px;height:16px;border-radius:50%;background:#b9bbc1;border:2px solid #222;cursor:pointer}
.nho{font-weight:650;margin:14px 0 2px}
.ghi{font-size:12px;color:var(--phu);line-height:1.5;margin:6px 0}
.canh{font-size:12.5px;background:var(--the2);padding:8px 10px;border-radius:6px;margin-top:10px;line-height:1.5;overflow-wrap:anywhere}
.doan{display:flex;gap:4px;margin:8px 0}.doan button{flex:1;padding:7px;border:0;border-radius:6px;background:var(--the2);color:var(--chu);cursor:pointer}
.doan button.chon{background:#4a4e57;font-weight:600}
.kenh{display:flex;gap:10px;align-items:center;margin:8px 0}
.kenh span{width:24px;height:24px;border-radius:50%;cursor:pointer;border:3px solid transparent}
.kenh span.chon{border-color:#fff}
.bang{background:#0d0e10;border-radius:6px;display:block;width:100%;touch-action:none}
.hang{display:flex;gap:6px;margin:6px 0}.hang>*{flex:1}
button,select,input[type=text]{font:inherit;font-size:13.5px;padding:7px 9px;border-radius:6px;border:1px solid var(--vien);background:var(--the2);color:var(--chu)}
button{cursor:pointer}button.chinh{background:var(--nhan);color:#111;border:0;font-weight:600}
.cuoi{padding:10px 14px;border-top:1px solid var(--vien)}
.ghichu{font-size:12px;color:var(--phu);margin-top:4px;min-height:14px}
.xe{display:flex;flex-wrap:wrap;justify-content:center;gap:6px 18px;margin-top:6px}
.xe>div{text-align:center;width:150px;font-size:12.5px;color:#cfd0d4}
.xe canvas{width:120px;height:120px;touch-action:none;cursor:crosshair}
.chip{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}
.chip span{width:26px;height:26px;border-radius:50%;cursor:pointer;border:3px solid transparent;outline:1px solid #555}
.chip span.chon{border-color:#fff}
.bat{display:flex;justify-content:space-between;align-items:center;margin:10px 0;font-size:13.5px}
.bat input{width:38px;height:20px}
.trai{width:46px;background:var(--the);border-right:1px solid var(--vien);display:flex;flex-direction:column;transition:width .15s;overflow:hidden}
.trai.mo{width:270px}.trai .dau2{display:flex;align-items:center;gap:8px;padding:12px 10px;cursor:pointer;font-weight:650;white-space:nowrap}
.trai .noi{display:none;padding:0 12px 12px;overflow-y:auto;flex:1}.trai.mo .noi{display:block}
.ct{display:flex;align-items:center;gap:6px;padding:7px 8px;border-radius:6px;background:var(--the2);margin:6px 0;cursor:pointer}
.ct span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.ct b{color:var(--phu);font-weight:400;padding:0 4px}.ct b:hover{color:#f66}
.ct.ctdang{outline:1px solid var(--nhan)}
.muc{font-weight:700;font-size:14px;margin:18px 0 6px;padding-top:12px;border-top:1px solid var(--vien)}
.noi>.muc:first-child{border-top:0;padding-top:0;margin-top:4px}
.ct small{display:block;color:var(--phu);font-size:11.5px}
.ct button{padding:5px 10px;font-size:12.5px}
.hop{background:var(--the2);border-radius:8px;padding:6px 10px;margin:6px 0}
.trai.mo{width:300px}
.cs{background:var(--the2);border-radius:8px;margin:6px 0;overflow:hidden}
.cs.chon{outline:1px solid var(--nhan)}
.csten{padding:9px 10px;cursor:pointer}.cs.chon .csten{color:var(--nhan);font-weight:600}
.csten i{font-style:normal;margin-left:4px}.csten small{display:block;color:var(--phu);font-size:11.5px;font-weight:400}
.csthan{padding:0 10px 10px}
.hopLuu{display:none;position:fixed;inset:0;background:#0009;z-index:50;align-items:center;justify-content:center}
.khungLuu{background:var(--the);border:1px solid var(--vien);border-radius:12px;padding:18px 20px;width:460px;max-height:85vh;overflow:auto}
.khungLuu h3{margin:0 0 10px}
.nhombar{display:flex;flex-wrap:wrap;gap:5px;margin:12px 0 4px}.nhombar button{padding:6px 9px;font-size:12.5px;border:0;border-radius:7px;background:var(--the2);color:var(--chu)}
.nhombar button.chon{background:#4a4e57;outline:1px solid #888;font-weight:600}.nhombar button i{font-style:normal;color:var(--nhan);margin-left:3px}
#khung{position:absolute;inset:0;pointer-events:none}
#khung div{position:absolute;border:2px solid #fff9;border-radius:4px}
#khung div span{position:absolute;left:-2px;top:-20px;font-size:11px;line-height:1;background:#000c;color:#fff;padding:3px 5px;border-radius:3px;white-space:nowrap}
#khung div.vai{border-color:var(--nhan)}#khung div.vai span{background:var(--nhan);color:#111}
.ganbtn{display:flex;flex-wrap:wrap;gap:5px;margin:6px 0}.ganbtn button{font-size:12.5px;padding:6px 9px}
.ganbtn button.chon{background:var(--nhan);color:#111;border-color:var(--nhan)}
</style></head><body><div class="khung">
<div class="trai mo" id="trai">
  <div class="dau2" onclick="$('trai').classList.toggle('mo')">☰ <span style="flex:1">Cài sẵn</span>
    <button class="chinh" style="padding:4px 10px" onclick="event.stopPropagation();moLuu()">＋ Lưu</button></div>
  <div class="noi">
    <div class="ghi">Mới nhất ở trên cùng. Bấm vào tên để áp lên ảnh đang mở.</div>
    <div class="ct" id="khongCS" onclick="boCaiSan()"><span>⊘ Ảnh gốc (không dùng cài sẵn)</span></div>
    <div id="dsCS"></div>
    <div class="muc">★ In tự động đang dùng</div>
    <div id="inDang" class="ghi"></div>
    <div class="ghichu" id="ghiCT"></div>
  </div>
</div>
<div id="hopLuu" class="hopLuu" onclick="if(event.target==this)this.style.display='none'"></div>
<div class="anh">
  <div class="trong" id="trong">Bấm <b>Mở ảnh</b> để chọn ảnh (JPG hoặc RAW .RW2)<br>Bấm vào ảnh để <b>phóng to</b> · giữ <b>Space</b> để xem ảnh gốc</div>
  <div id="vo"><img id="hinh"><canvas id="phu"></canvas><div id="luoi"></div><div id="khung"></div></div>
  <div class="nhan-goc" id="nhanGoc">ẢNH GỐC</div><div class="dang" id="dang"></div>
</div>
<div class="ben">
  <div class="dau">
    <div class="hang"><button class="chinh" onclick="tep.click()">Mở ảnh</button><button id="nutGoc">Xem gốc</button></div>
    <input type="file" id="mauGoc" accept=".jpg,.jpeg,.png,.rw2,.RW2,.cr2,.cr3,.nef,.arw,.dng" style="display:none">
    <input type="file" id="mauChinh" accept=".jpg,.jpeg,.png,.tif,.tiff" style="display:none">
    <input type="file" id="tep" accept=".jpg,.jpeg,.png,.rw2,.RW2,.cr2,.cr3,.nef,.arw,.dng" style="display:none">
    <div class="ghichu" id="thongTin">Bấm đúp thanh trượt để về mặc định</div>
  </div>
  <div class="hist"><canvas id="hist" width="740" height="236"></canvas>
    <span class="cat trai" id="catToi" title="Hiện vùng mất chi tiết tối (xanh)">▲ 0%</span>
    <span class="cat phai" id="catSang" title="Hiện vùng cháy sáng (đỏ)">0% ▲</span></div>
  <div class="tabs" id="tabs"></div>
  <div class="than" id="than"></div>
  <div class="cuoi">
    <div class="hang"><button onclick="datLaiTab()">Đặt lại thẻ này</button><button class="chinh" onclick="xuat()">Xuất TIFF in + JPEG khách</button></div>
    <div class="ghichu" id="ghiXuat"></div>
  </div>
</div></div>
<script>
let GD=[],MD={},HSL=[],CL=[],ts={},hen=null,dangXem=false,zoom=null,tab=null,coDiem=true,loiMP="",pyPath="",goiY=0;
let coPV=false,loiPV="";
let NM=[],VAIS=[],KMAT=new Set(),TABMAT=[],MAT=[],DK={},nhomChon="tat_ca",ganChon=null,ctDang="",loiNhan="";
let histData=null,catT=false,catS=false,kenhMD="rgb",kenhDC="rgb",hslTab="h",scMau="do",moSec={};
const $=id=>document.getElementById(id);
const sao=o=>JSON.parse(JSON.stringify(o));
const MAU_KENH={rgb:"#ddd",r:"#ef4444",g:"#22c55e",b:"#3b82f6"};
// ---------- vẽ giao diện ----------
function veTabs(){$("tabs").innerHTML=GD.map(t=>`<button class="${t.tab==tab?'chon':''}" onclick="chonTab('${t.tab}')">${t.tab}</button>`).join("")}
function chonTab(t){tab=t;veTabs();veThan();veKhung();$("luoi").style.display=(t=="Cắt & Xoay"&&dangXem)?"block":"none";
 $("hinh").style.cursor=t=="Nhận diện"?"crosshair":(zoom?"zoom-out":"zoom-in")}
function soHien(v,b){return b<1?(+v).toFixed(b<0.1?2:1):Math.round(v)}
function trongNhom(k){return KMAT.has(k)&&nhomChon!="tat_ca"&&TABMAT.includes(tab)}
function layGT(k){if(k=="__tong"){const c=(ts.nhom||{})[nhomChon];return c?c.tong:100}if(trongNhom(k)){const c=(ts.nhom||{})[nhomChon];if(c&&c.rieng&&k in c.rieng)return c.rieng[k]}return ts[k]}
function slider(it){const v=layGT(it.k);const tat=it.lm&&!coDiem;const rieng=trongNhom(it.k)&&((ts.nhom[nhomChon]||{}).rieng||{})[it.k]!==undefined;
 return `<div class="tt ${tat?'tat':''}"><label>${it.nhan}${rieng?' <b style="color:var(--nhan)">•</b>':''}<span><input class="so" id="s_${it.k}" value="${soHien(v,it.buoc)}" onchange="doi('${it.k}',this.value,1)">${it.dv||''}</span></label>
 <input type="range" id="t_${it.k}" min="${it.min}" max="${it.max}" step="${it.buoc}" value="${v}" style="${it.nen?'background:'+it.nen:''}"
 oninput="doi('${it.k}',this.value)" ondblclick="doi('${it.k}',MD['${it.k}'],1)"></div>`}
function ve1(it){
 if(it.t=="slider")return slider(it);
 if(it.t=="chon")return `<div class="tt"><label>${it.nhan}</label><div class="doan">${it.chon.map((c,i)=>`<button class="${ts[it.k]==i?'chon':''}" onclick="doi('${it.k}',${i},1);veThan()">${c}</button>`).join("")}</div></div>`;
 if(it.t=="bat")return `<div class="bat"><span>${it.nhan}</span><input type="checkbox" ${ts[it.k]?'checked':''} onchange="doi('${it.k}',this.checked?1:0)"></div>`;
 if(it.t=="ghi"&&it.id=="mauInfo")return `<div class="ghi">${ts.lut?`Bảng màu học được: <b>${ts.lut.replace(/\.cube$/,'')}</b>`:'Chưa dùng màu học từ ảnh mẫu. Học ở thẻ <b>Học màu</b>, hoặc chọn một cài sẵn có 🎨 ở cột trái.'}</div>`;
 if(it.t=="ghi"){if(it.id=="goiYXoay")return `<div class="hang"><button onclick="ts.xoay=goiY;veThan();capNhat()">Gợi ý xoay tự động${dangXem?' ('+goiY+'°)':''}</button></div>`;
   return `<div class="ghi" ${it.id?'id="'+it.id+'"':''}>${it.text||''}</div>`}
 if(it.t=="nho")return `<div class="nho">${it.nhan}</div>`;
 if(it.t=="muc_do")return veMucDo();
 if(it.t=="duong_cong")return veDCHtml();
 if(it.t=="hsl")return veHSL();
 if(it.t=="banh_xe")return `<div class="xe">${[["trung","Vùng trung tính"],["toi","Vùng tối"],["sang","Vùng sáng"]].map(([v,n])=>`<div>${n}<br><canvas id="xe_${v}" width="240" height="240"></canvas>${slider({k:`cg_${v}_l`,nhan:"Độ sáng",min:-100,max:100,buoc:1})}</div>`).join("")}</div>`;
 if(it.t=="chon_loc")return veChonLoc();
 if(it.t=="nhan_dien")return veNhanDien();
 if(it.t=="hoc_mau")return veHocMau();
 if(it.t=="may_in"){const c=MI.cai_dat||{};const yd=[["perceptual","Cảm nhận (mềm, giữ chuyển màu)"],["relative","Đo màu tương đối (giữ màu chính xác)"],["saturation","Bão hoà"],["absolute","Đo màu tuyệt đối"]];
  return `<div class="tt"><label>Hồ sơ màu máy in (ICC)</label><select style="width:100%" onchange="doiMI('icc',this.value)"><option value="">— Chưa chọn —</option>${(MI.ds||[]).map(f=>`<option ${c.icc==f?'selected':''}>${f}</option>`).join("")}</select></div>
  ${(MI.ds||[]).length?'':'<div class="canh">Chưa thấy hồ sơ ICC nào. Tải hồ sơ của DNP DS-RX1 (đúng loại giấy) rồi chép vào thư mục <b>Claude/ICC</b>, sau đó tắt mở lại phần mềm.</div>'}
  <div class="tt"><label>Cách chuyển màu</label><select style="width:100%" onchange="doiMI('y_dinh',this.value)">${yd.map(([k,n])=>`<option value="${k}" ${c.y_dinh==k?'selected':''}>${n}</option>`).join("")}</select></div>
  <div class="bat"><span>Xem thử như bản in (màn hình hiện đúng màu sẽ in)</span><input type="checkbox" ${c.xem_thu?'checked':''} onchange="doiMI('xem_thu',this.checked?1:0)"></div>
  <div class="bat"><span>Chuyển màu theo máy in khi xuất file in</span><input type="checkbox" ${c.chuyen_khi_in?'checked':''} onchange="doiMI('chuyen_khi_in',this.checked?1:0)"></div>
  <div class="ghi">File in: <b>TIFF</b> 8 bit nén LZW, 300 dpi. File gửi khách: <b>JPEG</b> chất lượng 97, đủ độ phân giải máy ảnh (khoảng 6–8 MB). Chỉ bật "Chuyển màu theo máy in" khi driver máy in không tự quản lý màu — in thử cả 2 cách rồi chọn.</div>`}
 if(it.t=="ai_gfpgan")return `<div class="ghi">Đưa từng khuôn mặt qua mô hình AI GFPGAN: mặt nhỏ trong ảnh nhóm ra nét mắt, môi, da mịn. <b>Chậm</b> (khoảng 0.5 giây mỗi mặt) và có thể làm mặt hơi khác người thật — nên để 30–60 và kiểm tra kỹ.</div>
  <div class="ghi" id="ttGfp">${GFP.co?'✓ Đã có model.':(GFP.dang_tai?'Đang tải… '+GFP.da_tai_mb+' / 340 MB':'Chưa có model (340 MB).')}${GFP.loi?' <span style="color:#f99">'+GFP.loi+'</span>':''}</div>
  ${GFP.co||GFP.dang_tai?'':'<div class="hang"><button onclick="taiGfp()">Tải model AI (340 MB)</button></div>'}`;
 return ""}
function nhomCuaMat(m){const c=ts.nhom||{};const gv={};VAIS.forEach(([k,,g])=>gv[k]=g);
 for(const g of [gv[m.vai],m.nhom])if(g&&g!="tat_ca"&&c[g])return g;return "tat_ca"}
function nhanNhom(m){const tv={};VAIS.forEach(([k,n])=>tv[k]=n);const tn={};NM.forEach(([k,n])=>tn[k]=n);
 return [m.vai?tv[m.vai]:"",m.nhom?tn[m.nhom]:""].filter(x=>x).join(" · ")}
function veNhomBar(){const dem={};MAT.forEach(m=>{dem[m.nhom]=(dem[m.nhom]||0)+1;const gv={};VAIS.forEach(([k,,g])=>gv[k]=g);if(m.vai)dem[gv[m.vai]]=(dem[gv[m.vai]]||0)+1});
 const cfg=(ts.nhom||{})[nhomChon];let h=`<div class="nhombar">${NM.map(([k,n])=>`<button class="${k==nhomChon?'chon':''}" onclick="nhomChon='${k}';veThan()">${n}${k=='tat_ca'?`<i>${MAT.length}</i>`:(dem[k]?`<i>${dem[k]}</i>`:'')}</button>`).join("")}</div>`;
 h+=slider({k:"__tong",nhan:"Thanh trượt tổng (%)",min:0,max:200,buoc:1});
 if(nhomChon!="tat_ca")h+=cfg?`<div class="hang"><button onclick="delete ts.nhom[nhomChon];veThan();capNhat()">Bỏ chỉnh riêng nhóm này (về Tất cả)</button></div>`
   :`<div class="ghi">Nhóm này đang dùng thông số của <b>Tất cả</b>. Kéo bất kỳ thanh nào bên dưới để chỉnh riêng cho nhóm.</div>`;
 return h}
function veNhanDien(){const tv=VAIS.map(([k,n])=>`<button class="${ganChon&&ganChon.loai=='vai'&&ganChon.gt==k?'chon':''}" onclick="ganChon={loai:'vai',gt:'${k}'};veThan()">${n}${DK[k]?' ✓'+DK[k]:''}</button>`).join("");
 const tn=NM.filter(([k])=>!["tat_ca","co_dau","chu_re","co_dau_chu_re","bo_me"].includes(k)).map(([k,n])=>`<button class="${ganChon&&ganChon.loai=='nhom'&&ganChon.gt==k?'chon':''}" onclick="ganChon={loai:'nhom',gt:'${k}'};veThan()">${n}</button>`).join("");
 return `<div class="nho">Cách 1 (nên dùng): thư mục NHẬN DIỆN</div>
 <div class="ghi">Đầu buổi chụp, chụp riêng cô dâu, chú rể, bố mẹ (chụp cận, mỗi ảnh chỉ có những người đó), rồi chép ảnh vào đúng thư mục con trong <b>${ND.thu_muc||'SAMSUNG DO/NHAN DIEN'}</b>. Cả phần mềm chỉnh ảnh và dây chuyền chọn ảnh đều tự đọc thư mục này.</div>
 <div class="ghi">${Object.keys(ND.dem||{}).length?Object.entries(ND.dem).map(([k,v])=>`📁 ${k}: <b>${v}</b> ảnh`).join("<br>"):(ND.co?'(các thư mục con đang trống)':'⚠ Chưa thấy thư mục — kiểm tra ổ SAMSUNG DO')}</div>
 <div class="hang"><button onclick="quetND()">Quét lại thư mục</button></div>
 <div class="nho" style="margin-top:14px">Cách 2: đăng ký bằng tay trên ảnh đang mở</div>
 <div class="ghi"><b>1. Đăng ký người quan trọng</b> (làm 1 lần đầu tiệc): chọn vai rồi bấm vào khuôn mặt người đó trên ảnh. Máy sẽ tự nhận ra họ trong mọi ảnh sau, kể cả khi in tự động. Đăng ký 2–3 ảnh khác nhau cho mỗi người sẽ nhận chính xác hơn.</div>
 <div class="ganbtn">${tv}</div>
 <div class="ghi"><b>2. Gán nhóm cho ảnh đang mở</b> (chỉ ảnh này): chọn nhóm rồi bấm vào khuôn mặt.</div>
 <div class="ganbtn">${tn}<button class="${ganChon&&ganChon.gt==''?'chon':''}" onclick="ganChon={loai:'nhom',gt:''};veThan()">Bỏ gán nhóm</button></div>
 ${loiNhan?`<div class="canh">Nhận diện người chưa chạy: ${loiNhan}</div>`:''}
 <div class="hang" style="margin-top:14px"><button onclick="xoaDK()">Xoá danh sách người quan trọng (tiệc mới)</button></div>
 <div class="ghi">Sau khi gán, sang thẻ <b>Da</b>, <b>Khuôn mặt</b>, <b>Mắt & Răng</b> → chọn nhóm (Cô dâu, Chú rể, Nam, Nữ...) để chỉnh mức độ riêng.</div>`}
let ND={},GFP={},MI={};
async function taiMI(){MI=await(await fetch("/may_in")).json();if(tab=="Chi tiết")veThan()}
async function doiMI(k,v){const c=Object.assign({},MI.cai_dat||{});c[k]=v;MI=await(await fetch("/may_in",{method:"POST",body:JSON.stringify(c)})).json();veThan();capNhat()}
async function ttGfp(tai){GFP=await(await fetch("/gfpgan"+(tai?"?tai=1":""))).json();if(tab=="Da")veThan();if(GFP.dang_tai)setTimeout(()=>ttGfp(),3000)}
function taiGfp(){ttGfp(true)}
async function quetND(ep){ND=await(await fetch("/nhan_dien_tm"+(ep===false?"":"?quet=1"))).json();if(tab=="Nhận diện")veThan()}
function veThan(){const t=GD.find(x=>x.tab==tab);let h="";
 if(TABMAT.includes(tab))h+=veNhomBar();
 if(tab=="Da"&&dangXem&&!coPV)h+=`<div class="canh">Mịn da cổ/vai/tay và Tóc cần mô hình phân vùng. Lý do chưa chạy: <b>${loiPV||"chưa rõ"}</b></div>`;
 if(t.sections.some(s=>s.items.some(i=>i.lm))&&!coDiem)h+=`<div class="canh">Các thanh mờ cần bộ nhận diện điểm mặt MediaPipe.<br>Lý do: <b>${loiMP||"chưa mở ảnh"}</b></div>`;
 t.sections.forEach((s,i)=>{const id=tab+"|"+s.title;const mo=moSec[id]??(i<2);
  h+=`<details ${mo?'open':''} ontoggle="moSec['${id}']=this.open;veCanvas()"><summary>${s.title}</summary>${s.items.map(ve1).join("")}</details>`});
 $("than").innerHTML=h;veCanvas()}
function veCanvas(){if($("mdHist"))veMDHist();if($("dc"))veDC();["trung","toi","sang"].forEach(v=>{if($("xe_"+v))veXe(v)})}
function cauHinhNhom(g){ts.nhom=ts.nhom||{};if(!ts.nhom[g])ts.nhom[g]={tong:100,rieng:{}};return ts.nhom[g]}
function doi(k,v,dat){
 if(k=="__tong"){cauHinhNhom(nhomChon).tong=+v;const s=$("s___tong");if(s)s.value=Math.round(v);capNhat();return}
 if(trongNhom(k)){const moi=!(ts.nhom||{})[nhomChon];cauHinhNhom(nhomChon).rieng[k]=+v;if(moi){veThan();capNhat();return}}else{ts[k]=+v;if(k.startsWith("ev_")&&k!="ev_bat"&&k!="ev_tong"&&+v&&!ts.ev_bat){ts.ev_bat=1;addEventListener("pointerup",()=>setTimeout(veThan,50),{once:true})}}const r=$("t_"+k),s=$("s_"+k);
 if(r&&dat)r.value=v; if(s){const it=timIt(k);s.value=soHien(v,it?it.buoc:1)} capNhat();
 if(k.startsWith("lv_"))veMDHist()}
function timIt(k){for(const t of GD)for(const s of t.sections)for(const i of s.items)if(i.k==k)return i;return null}
// ---------- Mức độ ----------
function veMucDo(){const c=kenhMD;const o=(k,n,mn,mx)=>slider({k:`lv_${c}_${k}`,nhan:n,min:mn,max:mx,buoc:1});
 return `<div class="kenh">${["rgb","r","g","b"].map(k=>`<span class="${k==c?'chon':''}" style="background:${k=='rgb'?'conic-gradient(#ef4444,#22c55e,#3b82f6,#ef4444)':MAU_KENH[k]}" onclick="kenhMD='${k}';veThan()"></span>`).join("")}</div>
 <canvas id="mdHist" class="bang" width="740" height="200"></canvas>
 ${o("ra_den","Đầu ra: đen",0,254)}${o("ra_trang","Đầu ra: trắng",1,255)}
 ${o("den","Vùng tối (điểm đen)",0,254)}${o("trung","Vùng trung tính",-100,100)}${o("trang","Vùng sáng (điểm trắng)",1,255)}`}
function veMDHist(){const cv=$("mdHist");if(!cv)return;const g=cv.getContext("2d"),W=cv.width,H=cv.height;g.clearRect(0,0,W,H);
 veCot(g,W,H,kenhMD,MAU_KENH[kenhMD]+"99");const c=kenhMD,d=ts[`lv_${c}_den`],t=ts[`lv_${c}_trang`],m=ts[`lv_${c}_trung`];
 const gm=Math.pow(2,-m/100*1.5),giua=d+(t-d)*Math.pow(.5,1/gm);
 [[d,"#000"],[giua,"#999"],[t,"#fff"]].forEach(([x,col])=>{const X=x/255*W;g.strokeStyle=col=="#000"?"#777":col;g.lineWidth=3;g.beginPath();g.moveTo(X,0);g.lineTo(X,H);g.stroke();
  g.fillStyle=col;g.beginPath();g.moveTo(X-9,H);g.lineTo(X+9,H);g.lineTo(X,H-14);g.fill()})}
function veCot(g,W,H,kenh,mau){if(!histData)return;const h=histData[kenh];const mx=Math.max(...h.slice(2,254))||1;
 g.fillStyle=mau;g.beginPath();g.moveTo(0,H);for(let i=0;i<256;i++)g.lineTo(i/255*W,H-Math.min(1,h[i]/mx)*H*.95);g.lineTo(W,H);g.fill()}
// ---------- Đường cong ----------
function veDCHtml(){return `<div class="kenh">${["rgb","r","g","b"].map(k=>`<span class="${k==kenhDC?'chon':''}" style="background:${k=='rgb'?'#fff':MAU_KENH[k]}" onclick="kenhDC='${k}';veThan()"></span>`).join("")}
 <button style="margin-left:auto" onclick="ts.duong_cong[kenhDC]=[[0,0],[255,255]];veDC();capNhat()">Đặt lại kênh</button></div>
 <canvas id="dc" class="bang" width="600" height="600"></canvas><div class="ghi">Bấm để thêm điểm · kéo để chỉnh · bấm đúp vào điểm để xoá</div>`}
function pchip(pts){const P=[...pts].sort((a,b)=>a[0]-b[0]);const x=P.map(p=>p[0]),y=P.map(p=>p[1]),n=x.length;
 const h=[],d=[];for(let i=0;i<n-1;i++){h.push(Math.max(1e-6,x[i+1]-x[i]));d.push((y[i+1]-y[i])/h[i])}
 const m=new Array(n).fill(0);m[0]=d[0];m[n-1]=d[n-2];
 for(let i=1;i<n-1;i++){if(d[i-1]*d[i]>0){const w1=2*h[i]+h[i-1],w2=h[i]+2*h[i-1];m[i]=(w1+w2)/(w1/d[i-1]+w2/d[i])}}
 return X=>{if(X<=x[0])return y[0];if(X>=x[n-1])return y[n-1];let i=0;while(X>x[i+1])i++;const t=(X-x[i])/h[i];
  return (2*t**3-3*t**2+1)*y[i]+(t**3-2*t**2+t)*h[i]*m[i]+(-2*t**3+3*t**2)*y[i+1]+(t**3-t**2)*h[i]*m[i+1]}}
function veDC(){const cv=$("dc");if(!cv)return;const g=cv.getContext("2d"),S=cv.width;g.clearRect(0,0,S,S);
 g.strokeStyle="#333";g.lineWidth=1;for(let i=1;i<4;i++){g.beginPath();g.moveTo(i*S/4,0);g.lineTo(i*S/4,S);g.moveTo(0,i*S/4);g.lineTo(S,i*S/4);g.stroke()}
 veCot(g,S,S,kenhDC,"#ffffff22");g.strokeStyle="#555";g.beginPath();g.moveTo(0,S);g.lineTo(S,0);g.stroke();
 const pts=ts.duong_cong[kenhDC],f=pchip(pts);g.strokeStyle=MAU_KENH[kenhDC];g.lineWidth=3;g.beginPath();
 for(let i=0;i<=255;i++){const yv=Math.max(0,Math.min(255,f(i)));i?g.lineTo(i/255*S,S-yv/255*S):g.moveTo(0,S-yv/255*S)}g.stroke();
 g.fillStyle="#fff";pts.forEach(p=>{g.beginPath();g.arc(p[0]/255*S,S-p[1]/255*S,9,0,7);g.fill()});ganDC(cv)}
function ganDC(cv){if(cv.dataset.gan)return;cv.dataset.gan=1;let keo=-1;
 const toaDo=e=>{const r=cv.getBoundingClientRect();return[Math.max(0,Math.min(255,(e.clientX-r.left)/r.width*255)),Math.max(0,Math.min(255,255-(e.clientY-r.top)/r.height*255))]};
 cv.onpointerdown=e=>{const[x,y]=toaDo(e),pts=ts.duong_cong[kenhDC];keo=pts.findIndex(p=>Math.hypot(p[0]-x,p[1]-y)<10);
  if(keo<0){pts.push([x,pchip(pts)(x)]);pts.sort((a,b)=>a[0]-b[0]);keo=pts.findIndex(p=>p[0]==x)}cv.setPointerCapture(e.pointerId);veDC()};
 cv.onpointermove=e=>{if(keo<0)return;const[x,y]=toaDo(e),pts=ts.duong_cong[kenhDC];
  const tr=keo>0?pts[keo-1][0]+1:0,ph=keo<pts.length-1?pts[keo+1][0]-1:255;pts[keo]=[Math.max(tr,Math.min(ph,x)),y];veDC();capNhat()};
 cv.onpointerup=()=>{keo=-1};
 cv.ondblclick=e=>{const[x,y]=toaDo(e),pts=ts.duong_cong[kenhDC];const i=pts.findIndex(p=>Math.hypot(p[0]-x,p[1]-y)<10);
  if(i>0&&i<pts.length-1){pts.splice(i,1);veDC();capNhat()}}}
// ---------- HSL ----------
function veHSL(){const ten={h:"Hue",s:"Độ bão hoà",l:"Độ chói"};let h=`<div class="doan">${["h","s","l"].map(k=>`<button class="${k==hslTab?'chon':''}" onclick="hslTab='${k}';veThan()">${ten[k]}</button>`).join("")}</div>`;
 HSL.forEach(([k,n,hue],i)=>{const c=`hsl(${hue},85%,55%)`,tr=`hsl(${HSL[(i+7)%8][2]},85%,55%)`,ph=`hsl(${HSL[(i+1)%8][2]},85%,55%)`;
  const nen=hslTab=="h"?`linear-gradient(90deg,${tr},${c},${ph})`:hslTab=="s"?`linear-gradient(90deg,#888,${c})`:`linear-gradient(90deg,hsl(${hue},70%,15%),${c},hsl(${hue},70%,88%))`;
  h+=slider({k:`hsl_${hslTab}_${k}`,nhan:n,min:-100,max:100,buoc:1,nen})});return h}
// ---------- Bánh xe màu ----------
function veXe(v){const cv=$("xe_"+v),g=cv.getContext("2d"),S=cv.width,c=S/2,R=S/2-14;g.clearRect(0,0,S,S);
 const gr=g.createConicGradient(0,c,c);for(let d=0;d<=360;d+=30)gr.addColorStop(d/360,`hsl(${(360-d)%360},90%,55%)`);
 g.fillStyle=gr;g.beginPath();g.arc(c,c,R,0,7);g.fill();const rg=g.createRadialGradient(c,c,0,c,c,R);rg.addColorStop(0,"#2b2e34");rg.addColorStop(1,"#2b2e3400");
 g.fillStyle=rg;g.beginPath();g.arc(c,c,R,0,7);g.fill();g.strokeStyle="#555";g.lineWidth=2;g.beginPath();g.arc(c,c,R,0,7);g.stroke();
 const h=ts[`cg_${v}_h`]*Math.PI/180,s=ts[`cg_${v}_s`]/100;const x=c+Math.cos(h)*s*R,y=c-Math.sin(h)*s*R;
 g.fillStyle="#fff";g.strokeStyle="#000";g.lineWidth=3;g.beginPath();g.arc(x,y,10,0,7);g.fill();g.stroke();
 if(cv.dataset.gan)return;cv.dataset.gan=1;let keo=false;
 const dat=e=>{const r=cv.getBoundingClientRect(),dx=(e.clientX-r.left)/r.width*S-c,dy=c-(e.clientY-r.top)/r.height*S;
  ts[`cg_${v}_h`]=Math.round((Math.atan2(dy,dx)*180/Math.PI+360)%360);ts[`cg_${v}_s`]=Math.round(Math.min(1,Math.hypot(dx,dy)/R)*100);veXe(v);capNhat()};
 cv.onpointerdown=e=>{keo=true;cv.setPointerCapture(e.pointerId);dat(e)};cv.onpointermove=e=>{if(keo)dat(e)};cv.onpointerup=()=>keo=false;
 cv.ondblclick=()=>{ts[`cg_${v}_s`]=0;veXe(v);capNhat()}}
// ---------- Màu sắc chọn lọc ----------
function veChonLoc(){let h=`<div class="chip">${CL.map(([k,n,c])=>`<span title="${n}" class="${k==scMau?'chon':''}" style="background:${c}" onclick="scMau='${k}';veThan()"></span>`).join("")}</div>`;
 const ds=[["c","Xanh lơ","linear-gradient(90deg,#ef4444,#888,#22d3ee)"],["m","Hồng sẫm","linear-gradient(90deg,#22c55e,#888,#d946ef)"],["y","Vàng","linear-gradient(90deg,#3b82f6,#888,#facc15)"],["k","Đen","linear-gradient(90deg,#fff,#888,#000)"]];
 return h+ds.map(([c,n,nen])=>slider({k:`sc_${scMau}_${c}`,nhan:n,min:-100,max:100,buoc:1,nen})).join("")}
// ---------- Ảnh, biểu đồ, cảnh báo cháy ----------
function capNhat(){clearTimeout(hen);hen=setTimeout(taiXem,200)}
async function taiXem(){if(!dangXem)return;$("dang").textContent="Đang xử lý…";
 const r=await fetch("/xem",{method:"POST",body:JSON.stringify(Object.assign({zoom},ts))});
 if(r.ok){const tt=decodeURIComponent(r.headers.get("X-Tu-Dong")||"");if($("tomTat"))$("tomTat").textContent=tt||"Gốc ảnh: không áp dụng chỉnh tự động.";
  $("hinh").src=URL.createObjectURL(await r.blob())}$("dang").textContent=""}
$("hinh").onload=()=>{tinhHist();vePhu();veKhung()};
function veKhung(){const k=$("khung");if(!k)return;if(zoom||!(tab=="Nhận diện"||TABMAT.includes(tab))){k.innerHTML="";return}
 k.innerHTML=MAT.map((m,i)=>{const n=nhanNhom(m);return `<div class="${m.vai?'vai':''}" style="left:${m.x*100}%;top:${m.y*100}%;width:${m.w*100}%;height:${m.h*100}%">${n?`<span>${n}</span>`:''}</div>`}).join("")}
async function xoaDK(){if(!confirm("Xoá toàn bộ người đã đăng ký (dùng khi sang tiệc mới)?"))return;
 const j=await(await fetch("/xoa_dang_ky",{method:"POST",body:JSON.stringify({vai:"*"})})).json();MAT=j.mat;DK=j.dang_ky;veThan();veKhung();capNhat()}
function tinhHist(){const im=$("hinh"),s=Math.min(1,400/im.naturalWidth),w=Math.round(im.naturalWidth*s),h=Math.round(im.naturalHeight*s);
 const c=document.createElement("canvas");c.width=w;c.height=h;const g=c.getContext("2d");g.drawImage(im,0,0,w,h);const d=g.getImageData(0,0,w,h).data;
 const H={rgb:new Array(256).fill(0),r:new Array(256).fill(0),g:new Array(256).fill(0),b:new Array(256).fill(0)};let sang=0,toi=0,n=d.length/4;
 for(let i=0;i<d.length;i+=4){const R=d[i],G=d[i+1],B=d[i+2];H.r[R]++;H.g[G]++;H.b[B]++;H.rgb[Math.round(.2126*R+.7152*G+.0722*B)]++;
  if(R>=254||G>=254||B>=254)sang++;if(R<=2&&G<=2&&B<=2)toi++}
 histData=H;$("catSang").textContent=(sang/n*100).toFixed(1)+"% ▲";$("catToi").textContent="▲ "+(toi/n*100).toFixed(1)+"%";
 const cv=$("hist"),g2=cv.getContext("2d");g2.clearRect(0,0,cv.width,cv.height);g2.globalCompositeOperation="lighter";
 [["r","#ef444488"],["g","#22c55e88"],["b","#3b82f688"]].forEach(([k,m])=>veCot(g2,cv.width,cv.height,k,m));
 g2.globalCompositeOperation="source-over";veCot(g2,cv.width,cv.height,"rgb","#ffffff30");veCanvas()}
function vePhu(){const cv=$("phu"),im=$("hinh");cv.width=im.naturalWidth;cv.height=im.naturalHeight;const g=cv.getContext("2d");g.clearRect(0,0,cv.width,cv.height);
 if(!(catT||catS))return;const c=document.createElement("canvas");c.width=cv.width;c.height=cv.height;const gc=c.getContext("2d");gc.drawImage(im,0,0);
 const src=gc.getImageData(0,0,c.width,c.height),d=src.data,o=g.createImageData(c.width,c.height),od=o.data;
 for(let i=0;i<d.length;i+=4){const R=d[i],G=d[i+1],B=d[i+2];
  if(catS&&(R>=254||G>=254||B>=254)){od[i]=255;od[i+1]=40;od[i+2]=40;od[i+3]=210}
  else if(catT&&R<=2&&G<=2&&B<=2){od[i]=40;od[i+1]=110;od[i+2]=255;od[i+3]=210}}
 g.putImageData(o,0,0)}
$("catSang").onclick=()=>{catS=!catS;$("catSang").classList.toggle("bat",catS);vePhu()};
$("catToi").onclick=()=>{catT=!catT;$("catToi").classList.toggle("bat",catT);vePhu()};
$("tep").onchange=async e=>{const f=e.target.files[0];if(!f)return;$("thongTin").textContent="Đang mở "+f.name+"…";
 const j=await(await fetch("/mo",{method:"POST",headers:{"X-Ten":encodeURIComponent(f.name)},body:f})).json();
 if(!j.ok){$("thongTin").textContent="Lỗi: "+j.loi;return}
 coDiem=j.co_diem;loiMP=j.loi_mp;pyPath=j.python;goiY=j.goi_y_xoay;zoom=null;
 csChon=null;ts=sao(MD);if(CS.length)veCS();$("ghiCT").textContent="Ảnh gốc nguyên bản. Chọn một cài sẵn bên trái hoặc tự chỉnh.";MAT=j.mat||[];DK=j.dang_ky||{};loiNhan=j.loi_nhan||"";coPV=!!j.co_phan_vung;loiPV=j.loi_phan_vung||"";
 $("thongTin").textContent=`${f.name} · ${j.rong}×${j.cao} · ${j.so_mat} khuôn mặt`+(j.co_diem?"":" (nhận diện cơ bản)");
 dangXem=true;$("trong").style.display="none";$("vo").style.display="inline-block";chonTab(tab);taiXem()};
async function xemGoc(bat){if(!dangXem)return;$("nhanGoc").style.display=bat?"block":"none";
 if(bat){const r=await fetch("/goc",{method:"POST",body:JSON.stringify({zoom})});$("hinh").dataset.sau=$("hinh").src;$("hinh").src=URL.createObjectURL(await r.blob())}
 else if($("hinh").dataset.sau)$("hinh").src=$("hinh").dataset.sau}
$("hinh").onclick=async e=>{
 if(tab=="Nhận diện"&&!zoom){if(!ganChon){alert("Chọn vai hoặc nhóm ở bên phải trước, rồi bấm vào khuôn mặt.");return}
  const r=$("hinh").getBoundingClientRect(),x=(e.clientX-r.left)/r.width,y=(e.clientY-r.top)/r.height;
  let tot=-1,kc=1e9;MAT.forEach((m,i)=>{const d=Math.hypot(m.x+m.w/2-x,m.y+m.h/2-y);if(d<kc&&d<Math.max(m.w,m.h)*1.2){kc=d;tot=i}});
  if(tot<0){$("dang").textContent="Không có khuôn mặt nào ở chỗ vừa bấm";return}
  const j=await(await fetch("/gan",{method:"POST",body:JSON.stringify({i:tot,loai:ganChon.loai,gia_tri:ganChon.gt})})).json();
  if(!j.ok){alert(j.loi);return}MAT=j.mat;DK=j.dang_ky;veThan();veKhung();capNhat();return}
 if(zoom)zoom=null;else{const r=$("hinh").getBoundingClientRect();zoom=[(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height]}
 $("hinh").style.cursor=zoom?"zoom-out":"zoom-in";taiXem()};
$("nutGoc").onmousedown=()=>xemGoc(true);$("nutGoc").onmouseup=$("nutGoc").onmouseleave=()=>xemGoc(false);
let sp=false;document.onkeydown=e=>{if(e.code=="Space"&&!sp&&!["INPUT","SELECT"].includes(e.target.tagName)){sp=true;e.preventDefault();xemGoc(true)}};
document.onkeyup=e=>{if(e.code=="Space"&&sp){sp=false;xemGoc(false)}};
// ---------- công thức, xuất ----------
let mauDaChon={goc:null,chinh:null},baoCaoHTML="",dangHoc=false;
function veHocMau(){const g=mauDaChon.goc,c=mauDaChon.chinh;
 return `<div class="ghi">Chỉnh 1 tấm cho thật ưng (Evoto, Lightroom...), rồi đưa cả <b>ảnh gốc</b> và <b>ảnh đã chỉnh</b> vào đây. Máy học cách chỉnh rồi lưu thành một <b>cài sẵn 🎨</b> ở đầu danh sách cột trái. Sau đó bạn vẫn chỉnh tiếp tay ở các thẻ khác và bấm <b>＋ Lưu</b> để lưu bản đã chỉnh thêm.</div>
 <div class="nho">① Ảnh gốc</div><div class="hang"><button onclick="$('mauGoc').click()">${g?'✓ '+g.name:'Chọn ảnh gốc (RW2 / JPG)'}</button></div>
 <div class="nho">② Ảnh đã chỉnh</div><div class="hang"><button onclick="$('mauChinh').click()">${c?'✓ '+c.name:'Chọn ảnh đã chỉnh (JPG)'}</button></div>
 <div class="nho">③ Tên màu</div><div class="hang"><input type="text" id="tenMau" placeholder="để trống = Mẫu 1, Mẫu 2… (không ghi đè mẫu cũ)" value="${$('tenMau')?$('tenMau').value:''}"></div>
 <div class="hang" style="margin-top:12px"><button class="chinh" onclick="hocMau()" ${dangHoc?'disabled':''}>${dangHoc?'Đang học…':'④ Bắt đầu học'}</button></div>
 <div class="ghi" id="baoCao">${baoCaoHTML}</div>`}
$("mauGoc").onchange=e=>{mauDaChon.goc=e.target.files[0];if(tab=="Học màu")veThan()};
$("mauChinh").onchange=e=>{mauDaChon.chinh=e.target.files[0];if(tab=="Học màu")veThan()};
function veBaoCao(b){const ab=(x,n)=>x?`${n} ${x[0]>0?'+':''}${x[0]}→${x[1]>0?'+':''}${x[1]}`:'';const ct=b.chi_tiet;
 return `<b>Đã học xong "${b.ten}"</b> (${b.giay} giây)<br>
 Độ giống: ΔE ${b.de_truoc} → <b>${b.de_sau}</b> · ${b.duoi3}% điểm ảnh gần như y hệt<br>
 Độ sáng L* ${b.L[0]} → ${b.L[1]}<br>Màu trung tính: ${ab(b.trung_tinh_a,'a*')} · ${ab(b.trung_tinh_b,'b*')}<br>
 Bão hoà ×${b.bao_hoa} · bù tối góc ${b.bu_goc>0?'+':''}${b.bu_goc}<br>
 Chi tiết: nhỏ ${ct[0]>0?'+':''}${ct[0]}%, kết cấu ${ct[1]>0?'+':''}${ct[1]}%, độ rõ ${ct[2]>0?'+':''}${ct[2]}%, vùng lớn ${ct[3]>0?'+':''}${ct[3]}%<br>
 Da mặt (${b.so_mat} mặt): sáng da ${b.sang_da}, hồng da ${b.hong_da}<br>Ảnh mẫu được xoay ${b.xoay}° so với gốc (không áp cho ảnh khác).`}
function baoHoc(t){baoCaoHTML=t;if($("baoCao"))$("baoCao").innerHTML=t}
async function hocMau(){if(!mauDaChon.goc||!mauDaChon.chinh){alert("Chọn đủ ảnh gốc và ảnh đã chỉnh");return}
 const ten=$("tenMau").value.trim();dangHoc=true;veThan();baoHoc("Đang tải ảnh lên…");
 for(const[loai,f]of[["goc",mauDaChon.goc],["chinh",mauDaChon.chinh]]){
  const j=await(await fetch("/mau_tep?loai="+loai,{method:"POST",headers:{"X-Ten":encodeURIComponent(f.name)},body:f})).json();
  if(!j.ok){dangHoc=false;veThan();baoHoc("Lỗi: "+j.loi);return}}
 baoHoc("Đang học… (khoảng 20–60 giây, đừng đóng cửa sổ)");
 const j=await(await fetch("/hoc_mau",{method:"POST",body:JSON.stringify({ten})})).json();
 dangHoc=false;
 if(!j.ok){veThan();baoHoc("Lỗi: "+j.loi);return}
 await napCT(j.ten);
 baoHoc(veBaoCao(j.bao_cao)+`<div class="hang" style="margin-top:8px"><button class="chinh" onclick="dungChoIn(csChon?csChon.ten:'')">Dùng cài sẵn này để in tự động</button></div>`);veThan()}
// ====================== CÀI SẴN (preset) ======================
let CS=[],csChon=null,dangIn=null;
const KHONG_TRON=new Set(["che_do","hoc_can_sang","hoc_L_goc","khu_nhieu_nc","xoay","phong","dich_ngang","dich_doc","lut","nhom","duong_cong"]);
function gioiHan(k,v){const it=timIt(k);if(!it||it.t!="slider")return v;return Math.max(it.min,Math.min(it.max,v))}
function apMucDo(base,kcd,kms){ // kcd: chân dung 0..1, kms: màu sắc 0..2 -> trộn giữa ảnh gốc và cài sẵn
 const t=sao(base);
 for(const k in MD){if(KHONG_TRON.has(k)||typeof MD[k]!="number"||typeof base[k]!="number")continue;
  const kk=(KMAT.has(k)||k=="keo_chan"||k=="thon_nguoi"||k=="xoa_nhan")?kcd:kms;
  if(k=="hoc_muc"){t[k]=base[k]*kms;continue}
  t[k]=gioiHan(k,MD[k]+(base[k]-MD[k])*kk);if(k.startsWith("lv_"))t[k]=Math.round(Math.max(0,Math.min(255,t[k])))}
 if(base.duong_cong){t.duong_cong={};for(const ch in base.duong_cong)t.duong_cong[ch]=base.duong_cong[ch].map(([x,y])=>[x,Math.max(0,Math.min(255,x+(y-x)*kms))])}
 if(base.nhom){t.nhom={};for(const g in base.nhom){const c=base.nhom[g];const r={};for(const k in (c.rieng||{}))r[k]=MD[k]+(c.rieng[k]-MD[k])*kcd;t.nhom[g]={tong:c.tong,rieng:r}}}
 return t}
function tinhLaiCS(){if(!csChon)return;ts=apMucDo(csChon.base,csChon.kcd/100,csChon.kms/100);veThan();capNhat()}
function veCS(){$("khongCS").classList.toggle("ctdang",!csChon);
 $("dsCS").innerHTML=CS.map((c,i)=>{const chon=csChon&&csChon.ten==c.ten;
  const bad=(c.mau?' 🎨':'')+(dangIn&&dangIn.nguon==c.ten?' ★':'');
  let h=`<div class="cs ${chon?'chon':''}"><div class="csten" onclick="chonCS(${i})">${chon?'':''}${c.ten}<i>${bad}</i><small>${c.ngay}${c.de!=null?' · giống mẫu ΔE '+c.de:''}</small></div>`;
  if(chon)h+=`<div class="csthan">
   <div class="tt"><label>Mức độ chỉnh chân dung<span><input class="so" value="${csChon.kcd}" onchange="csChon.kcd=+this.value;tinhLaiCS();veCS()"></span></label>
    <input type="range" min="0" max="100" value="${csChon.kcd}" oninput="csChon.kcd=+this.value;this.parentNode.querySelector('.so').value=this.value;tinhLaiCS()" ondblclick="csChon.kcd=100;tinhLaiCS();veCS()"></div>
   <div class="tt"><label>Mức độ màu sắc<span><input class="so" value="${csChon.kms}" onchange="csChon.kms=+this.value;tinhLaiCS();veCS()"></span></label>
    <input type="range" min="0" max="200" value="${csChon.kms}" oninput="csChon.kms=+this.value;this.parentNode.querySelector('.so').value=this.value;tinhLaiCS()" ondblclick="csChon.kms=100;tinhLaiCS();veCS()"></div>
   <div class="hang"><button onclick="dungChoIn('${c.ten.replace(/'/g,"\\'")}')">★ Dùng để in tự động</button></div>
   <div class="hang"><button onclick="moLuu('${c.ten.replace(/'/g,"\\'")}')">Lưu đè</button><button onclick="xoaCS('${c.ten.replace(/'/g,"\\'")}')">✕ Xoá</button></div>
   <div class="ghi">Kéo 2 thanh mức độ sẽ tính lại từ cài sẵn (những chỉnh tay sau khi áp sẽ bị thay).</div></div>`;
  return h+`</div>`}).join("")||'<div class="ghi">Chưa có cài sẵn. Chỉnh ảnh xong bấm <b>＋ Lưu</b>.</div>';
 $("inDang").innerHTML=dangIn?`<b>${dangIn.nguon}</b><br>đặt lúc ${dangIn.ngay}`:'Chưa đặt — ảnh in ra sẽ giữ nguyên gốc.'}
async function dsCT(){const m=await(await fetch("/ds_mau")).json();CS=m.cai_san;dangIn=m.dang_in;veCS();return}
async function chonCS(i){const c=CS[i];const base=Object.assign(sao(MD),await(await fetch("/cong_thuc?ten="+encodeURIComponent(c.ten))).json());
 csChon={ten:c.ten,base,kcd:100,kms:100};ts=sao(base);veThan();capNhat();veCS();$("ghiCT").textContent="Đang áp: "+c.ten}
async function napCT(ten){await dsCT();const i=CS.findIndex(c=>c.ten==ten);if(i>=0)await chonCS(i)}
function boCaiSan(){csChon=null;ts=sao(MD);veThan();capNhat();veCS();$("ghiCT").textContent="Ảnh gốc"}
async function xoaCS(t){if(!confirm("Xoá cài sẵn '"+t+"'?"))return;await fetch("/xoa_cong_thuc",{method:"POST",body:JSON.stringify({ten:t})});
 if(csChon&&csChon.ten==t)csChon=null;dsCT()}
async function dungChoIn(nguon){nguon=nguon||(csChon?csChon.ten:"Chỉnh tay");if(!confirm("Dùng '"+nguon+"' (đúng như đang hiện trên màn hình) cho mọi ảnh in tự động?"))return;
 await fetch("/dung_cho_in",{method:"POST",body:JSON.stringify({ts,nguon})});await dsCT();$("ghiCT").textContent="★ In tự động đang dùng: "+nguon}
// ---------- Lưu cài sẵn: kiểm tra lỗi trước ----------
function kiemTra(){const loi=[],tot=[];
 if(!dangXem)loi.push("Chưa mở ảnh nào để xem thử kết quả.");
 const doi=[];for(const t of GD)for(const s of t.sections)for(const it of s.items)if(it.t=="slider"&&ts[it.k]!=MD[it.k]){doi.push([t.tab,it]);
   const nua=(it.max-it.min)/2,lech=Math.abs(ts[it.k]-MD[it.k]);if(lech>0.8*nua&&!["hoc_muc"].includes(it.k))loi.push(`<b>${it.nhan}</b> (${t.tab}) đang ở mức rất mạnh: ${soHien(ts[it.k],it.buoc)}`);
   if(it.lm&&!coDiem)loi.push(`<b>${it.nhan}</b> không có tác dụng vì chưa có điểm mặt MediaPipe.`)}
 const khac=Object.keys(MD).filter(k=>k.match(/^(lv_|hsl_|sc_|cg_)/)&&ts[k]!=MD[k]).length+(JSON.stringify(ts.duong_cong)!=JSON.stringify(MD.duong_cong)?1:0)+(ts.lut?1:0)+(ts.nhom&&Object.keys(ts.nhom).length?1:0);
 if(!doi.length&&!khac)loi.push("Chưa chỉnh gì: cài sẵn này sẽ giữ nguyên ảnh gốc.");
 const s=parseFloat($("catSang").textContent),t=parseFloat($("catToi").textContent);
 if(s>0.5)loi.push(`${s}% điểm ảnh bị <b>cháy sáng</b> (bấm ô % góc phải biểu đồ để xem chỗ nào).`);
 if(t>0.5)loi.push(`${t}% điểm ảnh <b>mất chi tiết vùng tối</b>.`);
 const theoTab={};doi.forEach(([tb])=>theoTab[tb]=(theoTab[tb]||0)+1);
 for(const tb in theoTab)tot.push(`${tb}: ${theoTab[tb]} thông số`);if(khac)tot.push(`Mức độ / đường cong / HSL / màu chọn lọc / phân loại màu / màu mẫu / nhóm: ${khac} mục`);
 return{loi,tot}}
function moLuu(ten){const{loi,tot}=kiemTra();
 $("hopLuu").innerHTML=`<div class="khungLuu"><h3>Lưu cài sẵn</h3>
  <div class="tt"><label>Tên cài sẵn</label><input type="text" id="tenLuu" style="width:100%" value="${ten||(csChon?csChon.ten:'')}" placeholder="vd: DAI HY PALACE 25.10"></div>
  <div class="nho">Kiểm tra trước khi lưu</div>
  ${loi.length?loi.map(x=>`<div class="canh">⚠ ${x}</div>`).join(""):'<div class="ghi" style="color:#7bd88f">✓ Không thấy lỗi nào.</div>'}
  <div class="nho">Kiểm tra ảnh sau khi chỉnh (so với ảnh gốc)</div><div id="qcKq" class="ghi">${dangXem?'Đang kiểm tra ảnh… (vài giây)':'(chưa mở ảnh)'}</div>
  <div class="ghi" style="margin-top:8px">Những gì sẽ lưu: ${tot.join(" · ")||"(không có)"}</div>
  <div class="ghi">Nên mở thêm 2–3 ảnh khác (sáng, tối, ảnh nhóm), áp cài sẵn này để xem thử trước khi dùng cho in tự động.</div>
  <div class="hang" style="margin-top:12px"><button class="chinh" onclick="luuCS(false)">Lưu</button><button class="chinh" onclick="luuCS(true)">Lưu & dùng để in tự động</button></div>
  <div class="hang"><button onclick="$('hopLuu').style.display='none'">Huỷ</button></div></div>`;
 $("hopLuu").style.display="flex";$("tenLuu").focus();
 if(dangXem)fetch("/kiem_tra",{method:"POST",body:JSON.stringify(ts)}).then(r=>r.json()).then(j=>{if(!$("qcKq"))return;
  $("qcKq").innerHTML=(j.loi||[]).length?j.loi.map(l=>`<div class="canh">${l.nang?'⛔':'⚠'} <b>${l.ten}</b>${l.chi_tiet?' — '+l.chi_tiet:''}</div>`).join(""):'<span style="color:#7bd88f">✓ Không thấy lỗi: ánh sáng, màu, khuôn mặt đều ổn.</span>'})}
async function luuCS(choIn){const t=$("tenLuu").value.trim();if(!t){alert("Nhập tên cài sẵn");return}
 if(CS.some(c=>c.ten==t)&&!(csChon&&csChon.ten==t)&&!confirm("Đã có cài sẵn '"+t+"'. Ghi đè?"))return;
 await fetch("/luu_cong_thuc",{method:"POST",body:JSON.stringify({ten:t,ts})});
 if(choIn)await fetch("/dung_cho_in",{method:"POST",body:JSON.stringify({ts,nguon:t})});
 $("hopLuu").style.display="none";await dsCT();csChon={ten:t,base:sao(ts),kcd:100,kms:100};veCS();
 $("ghiCT").textContent="Đã lưu: "+t+(choIn?" · đang dùng cho in tự động":"")}
function macDinh(){boCaiSan()}
function datLaiTab(){const t=GD.find(x=>x.tab==tab);
 const pre={"Màu sắc":["lv_","hsl_","sc_","cg_","duong_cong"]}[tab]||[];
 t.sections.forEach(s=>s.items.forEach(i=>{if(i.k)ts[i.k]=sao(MD[i.k])}));
 Object.keys(MD).forEach(k=>{if(pre.some(p=>k.startsWith(p)))ts[k]=sao(MD[k])});veThan();capNhat()}
async function xuat(){if(!dangXem)return;$("ghiXuat").textContent="Đang xuất…";
 const j=await(await fetch("/xuat",{method:"POST",body:JSON.stringify(ts)})).json();$("ghiXuat").textContent=j.ok?"Đã lưu: "+j.duong_dan:"Lỗi: "+j.loi}
(async()=>{const j=await(await fetch("/mac_dinh")).json();GD=j.giao_dien;MD=j.mac_dinh;MD.__tong=100;HSL=j.hsl;CL=j.chon_loc;NM=j.nhom_mat;VAIS=j.vai;KMAT=new Set(j.k_mat);TABMAT=j.tab_mat;ts=sao(MD);tab=GD[0].tab;veTabs();veThan();dsCT();quetND(false);ttGfp();taiMI()})();
</script></body></html>
"""


class XuLy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def gui(self, ma, du_lieu, kieu):
        self.send_response(ma)
        self.send_header("Content-Type", kieu)
        self.send_header("Content-Length", str(len(du_lieu)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(du_lieu)

    def gui_json(self, obj, ma=200):
        self.gui(ma, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def doc_than(self):
        n = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(n) if n else b""

    def do_GET(self):
        if self.path == "/":
            return self.gui(200, TRANG.encode("utf-8"), "text/html; charset=utf-8")
        if self.path == "/mac_dinh":
            return self.gui_json({"giao_dien": GIAO_DIEN, "mac_dinh": MAC_DINH, "hsl": MAU_HSL, "chon_loc": MAU_CHON_LOC,
                                  "nhom_mat": NHOM_MAT, "vai": VAI, "k_mat": K_MAT, "tab_mat": TAB_MAT})
        if self.path.startswith("/nhan_dien_tm"):
            dang_ky_tu_thu_muc(THU_MUC_GOC, ep="quet=1" in self.path)
            return self.gui_json({"thu_muc": THU_MUC_NHAN_DIEN, "co": os.path.isdir(THU_MUC_NHAN_DIEN),
                                  "dem": _ND["dem"], "loi": _NHAN.get("loi", "")})
        if self.path == "/may_in":
            return self.gui_json({"cai_dat": doc_may_in(), "ds": sorted(ds_icc())})
        if self.path.startswith("/gfpgan"):
            if "tai=1" in self.path:
                tai_gfpgan(THU_MUC_GOC)
            co = os.path.exists(os.path.join(THU_MUC_GOC, GFP_TEN))
            dang = os.path.join(THU_MUC_GOC, GFP_TEN + ".part")
            return self.gui_json({"co": co, "dang_tai": _GFP["dang_tai"], "loi": _GFP["loi"],
                                  "da_tai_mb": round(os.path.getsize(dang) / 1e6) if os.path.exists(dang) else 0})
        if self.path == "/ds_mau":
            return self.gui_json(ds_mau())
        if self.path == "/dang_ky":
            return self.gui_json({"dem": dem_dang_ky(), "loi": _NHAN.get("loi", "")})
        if self.path.startswith("/cong_thuc"):
            os.makedirs(THU_MUC_CONG_THUC, exist_ok=True)
            m = re.search(r"ten=([^&]+)", self.path)
            if m:
                try:
                    with open(os.path.join(THU_MUC_CONG_THUC, ten_an_toan(unquote(m.group(1))) + ".json"),
                              encoding="utf-8") as fh:
                        return self.gui_json(json.load(fh))
                except Exception:
                    return self.gui_json({})
            ds = sorted(os.path.splitext(f)[0] for f in os.listdir(THU_MUC_CONG_THUC)
                        if f.endswith(".json") and not f.startswith("."))
            return self.gui_json({"ds": ds})
        self.gui(404, b"", "text/plain")

    def do_POST(self):
        try:
            if self.path == "/mo":
                ten = unquote(self.headers.get("X-Ten", "anh.jpg"))
                img = doc_anh_bytes(self.doc_than(), ten)
                if img is None:
                    return self.gui_json({"ok": False, "loi": "không đọc được ảnh"})
                with TT.khoa:
                    TT.ten = os.path.splitext(ten)[0]
                    TT.goc = img
                    TT.xem = thu_nho(img, CANH_DAI_XEM)
                    TT.anh_in = thu_nho(img, CANH_DAI_IN)
                    tim = thu_nho(img, CANH_DAI_TIM_MAT)
                    mats_tim = nhan_dien_vai(tim, tim_mat(tim, THU_MUC_GOC), THU_MUC_GOC)
                    mats_tim = phan_vung_nguoi(tim, mats_tim, THU_MUC_GOC)
                    mats_tim = phan_vung_than(tim, mats_tim, THU_MUC_GOC)
                    TT.mats = doi_ty_le(mats_tim, max(img.shape[:2]) / max(tim.shape[:2]))
                    TT.nghieng = do_nghieng(img)
                h, w = img.shape[:2]
                return self.gui_json({"ok": True, "rong": w, "cao": h, "so_mat": len(TT.mats),
                                      "co_diem": any(f["lm"] is not None for f in TT.mats),
                                      "loi_mp": _LM.get("loi", "") or _LM.get("ghi", ""), "python": sys.executable,
                                      "goi_y_xoay": round(-TT.nghieng, 1), "mat": thong_tin_mat(),
                                      "dang_ky": dem_dang_ky(), "loi_nhan": _NHAN.get("loi", ""),
                                      "co_phan_vung": any(f.get("seg") is not None for f in TT.mats),
                                      "loi_phan_vung": _SEG.get("loi", "")})

            if self.path in ("/xem", "/goc"):
                d = json.loads(self.doc_than() or b"{}")
                p = doc_tham_so(d)
                zoom = d.get("zoom")
                with TT.khoa:
                    if TT.xem is None:
                        return self.gui(404, b"", "text/plain")
                    src = TT.anh_in if zoom else TT.xem
                    tom_tat = ""
                    if self.path == "/goc":
                        out = src
                    else:
                        out, tom_tat = chinh(src.copy(), mats_cho(src), p, TT.nghieng, tra_tom_tat=True)
                        try:
                            out = xem_thu_in(out)
                        except Exception as e:
                            tom_tat = (tom_tat + " | Lỗi xem thử bản in: " + str(e)).strip()
                if zoom:
                    H, W = out.shape[:2]
                    cw, ch = min(W, 840), min(H, 560)
                    x0 = min(max(0, int(zoom[0] * W) - cw // 2), W - cw)
                    y0 = min(max(0, int(zoom[1] * H) - ch // 2), H - ch)
                    out = out[y0:y0 + ch, x0:x0 + cw]
                du_lieu = jpg(out, 92)
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(du_lieu)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Tu-Dong", quote(tom_tat))
                self.end_headers()
                self.wfile.write(du_lieu)
                return

            if self.path.startswith("/mau_tep"):
                loai = "goc" if "loai=goc" in self.path else "chinh"
                ten = unquote(self.headers.get("X-Ten", "anh.jpg"))
                img = doc_anh_bytes(self.doc_than(), ten)
                if img is None:
                    return self.gui_json({"ok": False, "loi": "không đọc được " + ten})
                setattr(TT, "mau_goc" if loai == "goc" else "mau_chinh", img)
                return self.gui_json({"ok": True, "kich_thuoc": [img.shape[1], img.shape[0]]})

            if self.path == "/hoc_mau":
                d = json.loads(self.doc_than())
                if TT.mau_goc is None or TT.mau_chinh is None:
                    return self.gui_json({"ok": False, "loi": "Chưa chọn đủ 2 ảnh"})
                os.makedirs(THU_MUC_CONG_THUC, exist_ok=True)
                ten = ten_an_toan(d.get("ten") or "MAU")
                try:
                    bc = hoc_tu_mau(TT.mau_goc, TT.mau_chinh, ten, THU_MUC_CONG_THUC)
                except Exception as e:
                    return self.gui_json({"ok": False, "loi": str(e)})
                return self.gui_json({"ok": True, "bao_cao": bc, "ten": ten})

            if self.path == "/kiem_tra":
                p = doc_tham_so(json.loads(self.doc_than() or b"{}"))
                with TT.khoa:
                    if TT.goc is None:
                        return self.gui_json({"ok": False, "loi": [{"nang": True, "ten": "Chưa mở ảnh", "chi_tiet": ""}]})
                    src = TT.anh_in
                    mats = mats_cho(src)
                    out = chinh(src.copy(), mats, p, TT.nghieng)
                    qc = kiem_tra_chat_luong(src, out, mats, THU_MUC_GOC)
                return self.gui_json({"ok": True, "loi": qc["loi"]})

            if self.path == "/may_in":
                return self.gui_json({"cai_dat": luu_may_in(json.loads(self.doc_than())), "ds": sorted(ds_icc())})

            if self.path == "/gan":
                # gán vai (đăng ký cô dâu / chú rể / bố mẹ) hoặc gán nhóm (nam, nữ, trẻ em...) cho 1 khuôn mặt
                d = json.loads(self.doc_than())
                with TT.khoa:
                    f = TT.mats[int(d["i"])]
                    if d["loai"] == "vai":
                        vai = d["gia_tri"]
                        if f.get("emb") is None:
                            return self.gui_json({"ok": False, "loi": "Không lấy được đặc trưng khuôn mặt này "
                                                  "(mặt quá nhỏ / nghiêng, hoặc chưa có model nhận diện). " + _NHAN.get("loi", "")})
                        dk = doc_dang_ky()
                        ds = dk["vai"].setdefault(vai, [])
                        ds.append([float(x) for x in f["emb"]])
                        dk["vai"][vai] = ds[-5:]                     # giữ tối đa 5 ảnh mẫu mỗi người
                        luu_dang_ky(dk)
                        for g in TT.mats:
                            if g.get("vai") == vai:
                                g["vai"] = ""
                        f["vai"] = vai
                    else:
                        f["nhom"] = d["gia_tri"]
                return self.gui_json({"ok": True, "mat": thong_tin_mat(), "dang_ky": dem_dang_ky()})

            if self.path == "/xoa_dang_ky":
                d = json.loads(self.doc_than() or b"{}")
                dk = doc_dang_ky()
                if d.get("vai") in (None, "*"):
                    dk = {"vai": {}}
                else:
                    dk["vai"].pop(d["vai"], None)
                luu_dang_ky(dk)
                with TT.khoa:
                    for g in TT.mats:
                        if d.get("vai") in (None, "*") or g.get("vai") == d.get("vai"):
                            g["vai"] = ""
                return self.gui_json({"ok": True, "mat": thong_tin_mat() if TT.goc is not None else [], "dang_ky": dem_dang_ky()})

            if self.path == "/xoa_cong_thuc":
                d = json.loads(self.doc_than())
                ten = ten_an_toan(d["ten"])
                f = os.path.join(THU_MUC_CONG_THUC, ten + ".json")
                if os.path.exists(f):
                    os.remove(f)
                # chỉ xoá bảng màu .cube khi không còn cài sẵn nào (kể cả bản in tự động) dùng nó
                cube = ten + ".cube"
                con_dung = False
                for g in os.listdir(THU_MUC_CONG_THUC):
                    if g.endswith(".json") and not g.startswith("."):
                        try:
                            with open(os.path.join(THU_MUC_CONG_THUC, g), encoding="utf-8") as fh:
                                con_dung |= json.load(fh).get("lut") == cube
                        except Exception:
                            pass
                if not con_dung and os.path.exists(os.path.join(THU_MUC_CONG_THUC, cube)):
                    os.remove(os.path.join(THU_MUC_CONG_THUC, cube))
                return self.gui_json({"ok": True})

            if self.path == "/dung_cho_in":
                # lưu thiết lập hiện tại thành công thức "IN LAY LIEN" cho dây chuyền in tự động
                d = json.loads(self.doc_than())
                os.makedirs(THU_MUC_CONG_THUC, exist_ok=True)
                p = doc_tham_so(d["ts"])
                p["nguon"] = d.get("nguon") or ""
                with open(os.path.join(THU_MUC_CONG_THUC, TEN_IN + ".json"), "w", encoding="utf-8") as fh:
                    json.dump(p, fh, ensure_ascii=False, indent=2)
                return self.gui_json({"ok": True, **ds_mau()})

            if self.path == "/luu_cong_thuc":
                d = json.loads(self.doc_than())
                os.makedirs(THU_MUC_CONG_THUC, exist_ok=True)
                with open(os.path.join(THU_MUC_CONG_THUC, ten_an_toan(d["ten"]) + ".json"), "w", encoding="utf-8") as fh:
                    json.dump(doc_tham_so(d["ts"]), fh, ensure_ascii=False, indent=2)
                return self.gui_json({"ok": True})

            if self.path == "/xuat":
                p = doc_tham_so(json.loads(self.doc_than() or b"{}"))
                with TT.khoa:
                    if TT.goc is None:
                        return self.gui_json({"ok": False, "loi": "chưa mở ảnh"})
                    out = chinh(TT.anh_in.copy(), mats_cho(TT.anh_in), p, TT.nghieng)
                    lon = chinh(TT.goc.copy(), mats_cho(TT.goc), p, TT.nghieng)      # đủ độ phân giải cho khách
                    ten = TT.ten
                os.makedirs(THU_MUC_XUAT, exist_ok=True)
                goc_ten = os.path.join(THU_MUC_XUAT, f"{ten}_{time.strftime('%H%M%S')}")
                with open(goc_ten + "_IN.tif", "wb") as fh:
                    fh.write(tiff_in_bytes(out))
                with open(goc_ten + "_KHACH.jpg", "wb") as fh:
                    fh.write(jpg_khach_bytes(lon))
                mb = os.path.getsize(goc_ten + "_KHACH.jpg") / 1e6
                return self.gui_json({"ok": True, "duong_dan": f"{goc_ten}_IN.tif + _KHACH.jpg ({mb:.1f} MB)"})
        except Exception as e:
            return self.gui_json({"ok": False, "loi": str(e)}, 500)
        self.gui(404, b"", "text/plain")


if __name__ == "__main__":
    url = f"http://localhost:{CONG}"
    try:
        may = ThreadingHTTPServer(("127.0.0.1", CONG), XuLy)
    except OSError:
        print("Phần mềm đã đang chạy - mở lại trình duyệt.")
        webbrowser.open(url)
        sys.exit(0)
    print(f"Phần mềm chỉnh ảnh đang chạy: {url}  (đóng cửa sổ này để tắt)")
    if "--khong-mo" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        may.serve_forever()
    except KeyboardInterrupt:
        pass
