#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chan_dung_evoto.py – BẢNG "CHÂN DUNG" GIỐNG EVOTO cho Loop Retouch.

Cùng TÊN MỤC, TÊN THANH, THANG SỐ như bảng "Chỉnh sửa chân dung" của Evoto -> lấy mẫu từ Evoto chép thẳng số
(Làm mịn da có kết cấu 61 -> 61), người dùng chỉnh tiếp theo đúng tên quen thuộc.

Mỗi thanh là một khoá ev_* trong thông số ảnh (mặc định 0 / tắt). Khi bật bảng (ev_bat = 1), lúc dựng ảnh các
giá trị ev_* được ĐỔI sang thanh xử lý sẵn có của Loop Retouch (sang_loop) và THAY các thanh Da / Khuôn mặt /
Mắt & Răng / Dáng tương ứng. Tắt bảng (mặc định) -> ảnh y hệt trước khi có bảng này.

Hệ số đổi được hiệu chuẩn bằng cách so ảnh Evoto ở 1:1 với ảnh Loop Retouch (xem evoto_ban_do.json -> hieu_chuan).
Chỉ đưa vào những thanh Loop Retouch làm được thật; màu da (đồng nhất màu, hồng hào…) không có ở đây vì màu đã
học trực tiếp từ ảnh Evoto.
"""

# (khoá, nhãn như Evoto, min, max, hậu tố khoá đọc từ Evoto qua Trợ năng)
CAY = [
    ("Xoá khuyết điểm", [
        ("Tinh chỉnh khuôn mặt", [
            ("ev_tn_mun", "Xoá tàn nhang và mụn trứng cá", 0, 100, "Tinh chỉnh khuôn mặt/Xoá tàn nhang và mụn trứng cá"),
            ("ev_tan_nhang", "Xoá tàn nhang", 0, 100, "Xoá tàn nhang và mụn trứng cá/Xoá tàn nhang"),
            ("ev_mun", "Xoá mụn", 0, 100, "Xoá tàn nhang và mụn trứng cá/Xoá mụn"),
            ("ev_bong_mat_da", "Giảm Độ Bóng Khuôn Mặt", 0, 100, "Tinh chỉnh khuôn mặt/Giảm Độ Bóng Khuôn Mặt"),
            ("ev_quang_tham", "Xoá quầng thâm", 0, 100, "Tinh chỉnh khuôn mặt/Xoá quầng thâm"),
            ("ev_bong_mat", "Loại bỏ Bọng mắt", 0, 100, "Tinh chỉnh khuôn mặt/Loại bỏ Bọng mắt"),
        ]),
        ("Nếp nhăn mặt", [
            ("ev_nhan_tran", "Xoá nếp nhăn trên trán", 0, 100, "Nếp nhăn mặt/Xoá nếp nhăn trên trán"),
            ("ev_nhan_may", "Nếp nhăn giữa lông mày", 0, 100, "Nếp nhăn mặt/Nếp nhăn giữa lông mày"),
            ("ev_nhan_mat", "Xóa nếp nhăn vùng mắt", 0, 100, "Nếp nhăn mặt/Xóa nếp nhăn vùng mắt"),
            ("ev_nhan_mui", "Nếp nhăn sống mũi", 0, 100, "Nếp nhăn mặt/Nếp nhăn sống mũi"),
            ("ev_ranh_cuoi", "Xoá rãnh cười", 0, 100, "Nếp nhăn mặt/Xoá rãnh cười"),
            ("ev_nhan_ma", "Nếp nhăn má", 0, 100, "Nếp nhăn mặt/Nếp nhăn má"),
            ("ev_nhan_mieng", "Nếp nhăn quanh miệng", 0, 100, "Nếp nhăn mặt/Nếp nhăn quanh miệng"),
        ]),
    ]),
    ("Điều chỉnh da", [
        ("Da mặt", [
            ("ev_min_db", "Làm mịn da với Dodge & Burn", 0, 100, "Da mặt/Làm mịn da với Dodge & Burn"),
            ("ev_khoi_db", "Tạo khối với Dodge & Burn", 0, 100, "Da mặt/Tạo khối với Dodge & Burn"),
            ("ev_ngu_quan", "Ngũ quan", 0, 100, "Tạo khối với Dodge & Burn/Ngũ quan"),
            ("ev_duong_net", "Đường nét", 0, 100, "Tạo khối với Dodge & Burn/Đường nét"),
            ("ev_min_ket_cau", "Làm mịn da có kết cấu", 0, 100, "Da mặt/Làm mịn da có kết cấu"),
            ("ev_min_am", "Da mịn ẩm", 0, 100, "Da mặt/Da mịn ẩm"),
        ]),
        ("Da cơ thể", [
            ("ev_min_than", "Da mịn ẩm", 0, 100, "Da cơ thể/Da mịn ẩm"),
        ]),
        ("Màu da", [
            ("ev_hong_hao", "Màu da hồng hào", -100, 100, "Màu da/Màu da hồng hào"),
        ]),
        ("Kết cấu da", [
            ("ev_do_bong", "Độ bóng", 0, 100, "Kết cấu da/Độ bóng"),
            ("ev_ket_cau_van", "Kết cấu vân", 0, 100, "Kết cấu da/Kết cấu vân"),
            ("ev_do_net", "Độ nét", 0, 100, "Kết cấu da/Độ nét"),
        ]),
    ]),
    ("Sửa dạng khuôn mặt", [
        ("Hình dạng khuôn mặt", [
            ("ev_thon_mat", "Làm thon mặt", -100, 100, "Hình dạng khuôn mặt/Làm thon mặt"),
            ("ev_go_ma", "Gò má", -100, 100, "Hình dạng khuôn mặt/Gò má"),
            ("ev_ham_duoi", "Hàm dưới", -100, 100, "Hình dạng khuôn mặt/Hàm dưới"),
            ("ev_kich_thuoc_mat", "Kích thước khuôn mặt", -100, 100, "Hình dạng khuôn mặt/Kích thước khuôn mặt"),
            ("ev_v_line", "Mặt V-line", -100, 100, "Hình dạng khuôn mặt/Mặt V-line"),
            ("ev_dai_ham", "Chiều dài hàm dưới", -100, 100, "Hình dạng khuôn mặt/Chiều dài hàm dưới"),
            ("ev_rong_mat", "Bề rộng mặt", -100, 100, "Hình dạng khuôn mặt/Bề rộng mặt"),
            ("ev_dai_cam", "Độ dài cằm", -100, 100, "Hình dạng khuôn mặt/Độ dài cằm"),
        ]),
    ]),
    ("Mắt", [
        (None, [
            ("ev_sang_mat", "Độ sáng mắt", 0, 100, "Mắt/Độ sáng mắt"),
            ("ev_mong_mat", "Mống mắt", 0, 100, "Mắt/Mống mắt"),
            ("ev_long_trang", "Lòng trắng mắt", 0, 100, "Mắt/Lòng trắng mắt"),
            ("ev_to_mau", "Loại bỏ sợi tơ máu trong mắt", 0, 100, "Tăng cường mắt trắng/Loại bỏ sợi tơ máu trong mắt"),
            ("ev_sach_long_trang", "Làm sạch lòng trắng mắt", 0, 100, "Tăng cường mắt trắng/Làm sạch lòng trắng mắt"),
        ]),
    ]),
    ("Răng", [
        (None, [
            ("ev_trang_rang", "Trắng răng", 0, 100, "Răng/Trắng răng"),
        ]),
    ]),
    ("Điều chỉnh tóc", [
        (None, [
            ("ev_diem_hoi", "Làm đầy điểm hói", 0, 100, "Chỉnh sửa hình dáng tóc/Làm đầy điểm hói"),
            ("ev_toc_gay", "Loại bỏ tóc gãy", 0, 100, "Hoàn thiện tóc/Loại bỏ tóc gãy"),
            ("ev_muot_toc", "Làm mượt tóc", 0, 100, "Hoàn thiện tóc/Làm mượt tóc"),
            ("ev_bong_toc", "Tăng độ bóng cho tóc", 0, 100, "Hoàn thiện tóc/Tăng độ bóng cho tóc"),
        ]),
    ]),
    ("Chỉnh sửa toàn thân", [
        ("Toàn thân", [
            ("ev_ai_dang", "AI tạo hình", -100, 100, "Toàn thân/AI tạo hình"),
            ("ev_dang_mem", "Dáng người mềm mại", 0, 100, "Dáng người mềm mại"),
            ("ev_dau", "Đầu", -100, 100, "Toàn thân/Đầu"),
            ("ev_lam_thon", "Làm thon", -100, 100, "Toàn thân/Làm thon"),
            ("ev_chieu_cao", "Chiều cao", 0, 100, "Toàn thân/Chiều cao"),
        ]),
        ("Nửa thân trên", [
            ("ev_than_tren", "Chiều dài thân trên", -100, 100, "Nửa thân trên/Chiều dài thân trên"),
            ("ev_dai_co", "Chiều dài cổ", -100, 100, "Nửa thân trên/Chiều dài cổ"),
            ("ev_thon_tay", "Thon cánh tay", -100, 100, "Nửa thân trên/Thon cánh tay"),
            ("ev_nang_nguc", "Nâng ngực", -100, 100, "Nửa thân trên/Nâng ngực"),
            ("ev_day_mong", "Đầy mông", -100, 100, "Nửa thân trên/Đầy mông"),
        ]),
        ("Thon chân", [
            ("ev_thon_dui", "Đùi", -100, 100, "Thon chân/Đùi"),
            ("ev_thon_bap", "Bắp chân", -100, 100, "Thon chân/Bắp chân"),
            ("ev_keo_chan", "Kéo dài chân", 0, 100, "Thon chân/Kéo dài chân"),
        ]),
    ]),
]

THANH = [t for _, nhom in CAY for _, ds in nhom for t in ds]
KHOA = [t[0] for t in THANH]
MAC_DINH = {k: 0.0 for k in KHOA}
MAC_DINH.update(ev_bat=0, ev_tong=100.0)

# hệ số hiệu chuẩn (đo ảnh Evoto 1:1 so với Loop Retouch) – xem evoto_ban_do.json "hieu_chuan"
# 02/12/2026: 5 khuôn mặt (P1410147, 177, 180, 181, 183) chụp 1:1 trong Evoto, dò lưới thanh Loop -> tổng sai số
# chi tiết da (lỗ chân lông / mụn / sần) 4.0 (cách cũ: Kết cấu vân âm) -> 3.3: Mịn da mạnh hơn + Giữ vân da thấp,
# KHÔNG dùng Kết cấu vân âm (nó làm phẳng khối mặt: sần còn 0.76 so với Evoto 0.94).
# Kiểm tra bằng MẮT (không chỉ số đo): "Mịn da" của Loop ≥ 15 trên mặt lớn phủ lớp xám phẳng có VIỀN quanh mặt -> không
# dùng; "Da mịn ẩm" của Evoto đổi sang "Mềm mượt (toả sáng nhẹ)". "Xoá nếp nhăn" của Loop xử lý cả trán & mắt -> chỉ lấy
# từ nếp nhăn trán / giữa mày / vùng mắt / sống mũi (rãnh cười, má, miệng của Evoto Loop không có vùng tương ứng – kéo
# sang làm trán bị vá lộ viền khi chồng với Xoá mụn + AI da).
# 02/12/2026 sáng: người dùng báo da "mịn bị lỗi" (P1410147): AI da kiểu EVOTO = 100 (×1.65) miết da như sáp, loang
# thành dải sẫm dưới cằm, mảng hồng trên má. So bằng mắt ở 2400 px: 40 + Giữ vân da 30 mịn mà còn vân, không loang.
HS = {"min_ket_cau": 0.65, "min_am_mem": 0.5, "hong_hao": 1.0, "giu_van": 0.55, "do_bong": 0.0, "khoi": 0.0}

# các thanh xử lý của Loop Retouch mà bảng này THAY khi bật
DICH = ["van_da", "da_mem", "hong_da", "xoa_mun", "quang_tham", "bong_mat", "bong_dau", "xoa_nhan_da", "da_evoto", "min_da", "da_than", "do_bong",
        "ket_cau_van", "do_net_da", "khoi_ai", "thon_mat", "v_line", "dai_cam", "mat_sang", "trang_mat", "trong_den",
        "trang_rang", "che_hoi", "don_toc", "toc_muot", "toc_dam", "ai_dang", "dang_mem", "dau", "lam_thon",
        "chieu_cao", "than_tren", "co_dai", "thon_tay", "nang_nguc", "hong", "thon_dui", "thon_bap", "keo_chan"]


def _k(v, lo, hi):
    return float(min(hi, max(lo, v)))


def sang_loop(p):
    """Thông số ev_* (thang Evoto) -> các thanh xử lý của Loop Retouch. Chỉ gọi khi p['ev_bat']."""
    g = lambda k: float(p.get(k, 0) or 0)
    t = g("ev_tong") / 100 if p.get("ev_tong") is not None else 1.0
    r = {
        "xoa_mun": max(g("ev_mun"), g("ev_tan_nhang")) * g("ev_tn_mun") / 100,
        "quang_tham": g("ev_quang_tham"),
        "bong_mat": g("ev_bong_mat"),
        "bong_dau": g("ev_bong_mat_da"),
        "xoa_nhan_da": max(g(k) for k in ("ev_nhan_tran", "ev_nhan_may", "ev_nhan_mat", "ev_nhan_mui")),
        "da_evoto": g("ev_min_ket_cau") * HS["min_ket_cau"],
        "min_da": 0.0,
        "da_mem": max(g("ev_min_am"), g("ev_min_db")) * HS["min_am_mem"],
        "hong_da": float(p.get("hong_da", 0) or 0) + g("ev_hong_hao") * HS["hong_hao"],   # cộng vào hồng hào đã học
        "da_than": g("ev_min_than"),
        "do_bong": g("ev_do_bong") * HS["do_bong"],
        # Evoto "Kết cấu vân" = mức GIỮ vân da khi làm mịn (100 = giữ hết) ~ "Giữ vân da" của Loop (55 = mặc định)
        "van_da": g("ev_ket_cau_van") * HS["giu_van"],
        "ket_cau_van": 0.0,
        "do_net_da": g("ev_do_net"),
        "khoi_ai": g("ev_khoi_db") / 100 * (g("ev_ngu_quan") + g("ev_duong_net")) / 2 * HS["khoi"],
        # Evoto: Làm thon −15 + Kích thước −10 + Bề rộng −5 đo ra mặt gần như không đổi -> thon = thon − kích thước − rộng
        "thon_mat": g("ev_thon_mat") - g("ev_kich_thuoc_mat") - g("ev_rong_mat") + 0.5 * g("ev_go_ma"),
        "v_line": g("ev_v_line") + 0.5 * g("ev_ham_duoi"),
        "dai_cam": g("ev_dai_cam") + 0.5 * g("ev_dai_ham"),
        "mat_sang": g("ev_sang_mat"),
        "trang_mat": max(g("ev_long_trang"), g("ev_sach_long_trang"), 0.5 * g("ev_to_mau")),
        "trong_den": g("ev_mong_mat"),
        "trang_rang": g("ev_trang_rang"),
        "che_hoi": g("ev_diem_hoi"),
        "don_toc": g("ev_toc_gay"),
        "toc_muot": g("ev_muot_toc"),
        "toc_dam": g("ev_bong_toc"),
        "ai_dang": max(0.0, g("ev_ai_dang")),
        "dang_mem": g("ev_dang_mem"),
        "dau": g("ev_dau"), "lam_thon": g("ev_lam_thon"), "chieu_cao": g("ev_chieu_cao"),
        "than_tren": g("ev_than_tren"), "co_dai": g("ev_dai_co"), "thon_tay": g("ev_thon_tay"),
        "nang_nguc": g("ev_nang_nguc"), "hong": g("ev_day_mong"), "thon_dui": g("ev_thon_dui"),
        "thon_bap": g("ev_thon_bap"),
        "keo_chan": g("ev_keo_chan") * 0.12,
    }
    gioi = {"hong_da": (-100, 100), "do_bong": (-100, 100), "ket_cau_van": (-100, 100), "khoi_ai": (-100, 100), "thon_mat": (-100, 100),
            "v_line": (-100, 100), "dai_cam": (-100, 100), "dau": (-100, 100), "lam_thon": (-100, 100),
            "than_tren": (-100, 100), "co_dai": (-100, 100), "thon_tay": (-100, 100), "nang_nguc": (-100, 100),
            "hong": (-100, 100), "thon_dui": (-100, 100), "thon_bap": (-100, 100), "keo_chan": (0, 12)}
    return {k: round(_k(v * (t if k not in ("dang_mem",) else 1.0), *gioi.get(k, (0, 100))), 2) for k, v in r.items()}


def tu_evoto(ev):
    """Thông số đọc từ Evoto (ax_evoto.doc_chan_dung) -> {ev_*: giá trị} + ev_bat = 1. Thanh không đọc được = 0."""
    def lay(hau_to):
        for k, v in ev.items():
            if not k.startswith("_") and v is not None and (k == hau_to or k.endswith("/" + hau_to)):
                return float(v)
        return None
    r = {}
    for k, _, lo, hi, h in THANH:
        v = lay(h)
        r[k] = _k(v, lo, hi) if v is not None else 0.0
    r["ev_tong"] = float(ev.get("_tong") or 100)
    r["ev_bat"] = 1
    return r


def giao_dien(s_):
    """Thẻ giao diện 'Chân dung' (s_ = hàm tạo thanh trượt của lõi)."""
    secs = [{"title": "Chân dung kiểu Evoto", "items": [
        {"t": "ghi", "text": "Cùng tên & thang số với bảng <b>Chỉnh sửa chân dung</b> của Evoto. Bật bảng này thì "
                             "các thanh ở đây <b>thay</b> các thanh Da / Khuôn mặt / Mắt & Răng / Dáng tương ứng. "
                             "Lấy mẫu từ Evoto (thẻ Học màu) điền sẵn đúng số của Evoto."},
        {"t": "bat", "k": "ev_bat", "nhan": "Dùng bảng Chân dung (kiểu Evoto)", "md": 0},
        s_("ev_tong", "Thanh trượt tổng", 0, 100, 100)]}]
    for muc, nhom in CAY:
        items = []
        for ten_nhom, ds in nhom:
            if ten_nhom:
                items.append({"t": "nho", "nhan": ten_nhom})
            for k, nhan, lo, hi, _ in ds:
                items.append(s_(k, nhan, lo, hi, 0, lm=True))
        secs.append({"title": muc, "items": items})
    return {"tab": "Chân dung", "sections": secs}
