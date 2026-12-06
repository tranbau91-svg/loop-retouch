"""[PHN-07] Góp ý khách: yêu cầu sửa của cô dâu chú rể / khách mời cho từng ảnh, lưu theo dự án.

Mỗi yêu cầu = nút có sẵn (mã trong DANH_MUC) + mức (nhẹ / vừa / mạnh) + ghi chú + người gửi.
Mức A đổi thông số Loop trong giới hạn (cộng thêm vào thông số studio đã chỉnh, không đè);
mức B đổi thông số nhưng phải xem kỹ; mức C (và B không có thanh) chỉ ghi lại để làm tay.
Lời khách gõ là dữ liệu: KHÔNG bao giờ thành lệnh hay thông số, chỉ hiện ra cho người chỉnh đọc.
Tệp: <du_an>/gop_y_khach.json = {"phien_ban": 1, "anh": {"<tên ảnh không đuôi>": [yêu cầu…]}}
Tệp nhập (từ trang khách sau này): {"yeu_cau": [{"anh": "DSC06478.jpg", "nut": ["sang_hon"], "muc": "vua",
"ghi_chu": "…", "nguoi": "co_dau_chu_re" | "khach_moi" | "studio"}]} – tên ảnh khớp theo tên không đuôi.
"""
import json
import os
import threading
import time
import uuid

# mã, nhãn, nhóm (A tự động / B bán tự động / C làm tay), [(thanh, lượng "vừa")] hoặc thanh theo Da mới / da cũ
# "da": (thanh khi Da mới bật, lượng, thanh khi da cũ, lượng)
DANH_MUC = [
    ("sang_hon", "Sáng hơn", "A", [("phoi_sang", 0.3)]),
    ("toi_hon", "Tối bớt", "A", [("phoi_sang", -0.3)]),
    ("am_hon", "Ấm hơn", "A", [("nhiet_do_k", 400)]),
    ("lanh_hon", "Bớt vàng / lạnh hơn", "A", [("nhiet_do_k", -400)]),
    ("tuoi_hon", "Màu tươi hơn", "A", [("do_tuoi", 20)]),
    ("nhat_hon", "Màu nhạt bớt", "A", [("do_tuoi", -20)]),
    ("tuong_phan", "Đậm nét hơn (tương phản)", "A", [("tuong_phan", 15)]),
    ("min_da", "Da mịn hơn", "A", {"da": ("dm_min", 30, "min_da", 20)}),
    ("sang_da", "Da / mặt sáng hơn", "A", {"da": ("dm_sang", 30, "sang_da", 20)}),
    ("hong_da", "Da hồng hào", "A", [("hong_da", 20)]),
    ("quang_tham", "Bớt quầng thâm", "A", [("quang_tham", 35)]),
    ("mat_sang", "Mắt sáng hơn", "A", [("mat_sang", 30)]),
    ("trang_rang", "Răng trắng hơn", "A", [("trang_rang", 35)]),
    ("thon_mat", "Thon mặt", "B", [("thon_mat", 20)]),
    ("v_line", "Gọt cằm", "B", [("v_line", 20)]),
    ("mat_to", "Mắt to hơn", "B", [("mat_to", 15)]),
    ("thon_nguoi", "Thon người", "B", [("lam_thon", 20)]),
    ("xoay", "Xoay thẳng", "B", []),
    ("cat_lai", "Cắt lại khung", "B", []),
    ("xoa_vat", "Xoá người / vật", "B", []),
    ("mo_mat", "Mở mắt nhắm", "C", []),
    ("ghep_mat", "Ghép mặt", "C", []),
    ("khac", "Khác (xem ghi chú)", "C", []),
]
THEO_MA = {m[0]: m for m in DANH_MUC}
MUC = {"nhe": 0.5, "vua": 1.0, "manh": 1.6}
NGUOI = {"co_dau_chu_re": "Cô dâu chú rể", "khach_moi": "Khách mời", "studio": "Studio"}
TRANG_THAI = {"cho": "Chờ sửa", "da_ap": "Đã áp – chờ duyệt", "lam_tay": "Làm tay", "xong": "Xong", "tu_choi": "Từ chối"}
# giới hạn TỔNG sau khi cộng (để nhiều lần góp ý không đẩy quá xa)
GIOI_HAN = {"phoi_sang": (-2.0, 2.0), "nhiet_do_k": (2500, 9000), "do_tuoi": (-60, 60), "tuong_phan": (-50, 50),
            "dm_min": (0, 200), "min_da": (0, 80), "dm_sang": (0, 200), "sang_da": (-60, 60), "hong_da": (-60, 60),
            "quang_tham": (0, 90), "mat_sang": (0, 80), "trang_rang": (0, 80), "thon_mat": (-60, 60),
            "v_line": (-60, 60), "mat_to": (-50, 50), "lam_thon": (-60, 60)}
_KHOA = threading.Lock()


def khoa_anh(ten):
    return os.path.splitext(os.path.basename(str(ten)))[0].strip().lower()


def danh_muc():
    return [{"ma": m, "nhan": n, "nhom": g, "thanh": bool(t)} for m, n, g, t in DANH_MUC]


def _tep(thu_muc_da):
    return os.path.join(thu_muc_da, "gop_y_khach.json")


def doc(thu_muc_da):
    try:
        with open(_tep(thu_muc_da), encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("anh"), dict):
            return d
    except (OSError, ValueError):
        pass
    return {"phien_ban": 1, "anh": {}}


def _ghi(thu_muc_da, d):
    os.makedirs(thu_muc_da, exist_ok=True)
    t = _tep(thu_muc_da) + ".tam"
    with open(t, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(t, _tep(thu_muc_da))


def _sach(yc):
    """Chỉ giữ trường biết; lời khách cắt ngắn, chỉ là chữ."""
    nut = [m for m in (yc.get("nut") or []) if m in THEO_MA][:12]
    muc = yc.get("muc") if yc.get("muc") in MUC else "vua"
    nguoi = yc.get("nguoi") if yc.get("nguoi") in NGUOI else "co_dau_chu_re"
    tt = yc.get("trang_thai") if yc.get("trang_thai") in TRANG_THAI else "cho"
    ghi = str(yc.get("ghi_chu") or "")[:500]
    return {"id": str(yc.get("id") or uuid.uuid4().hex[:10])[:20], "luc": str(yc.get("luc") or time.strftime("%d/%m/%Y %H:%M"))[:20],
            "nut": nut, "muc": muc, "nguoi": nguoi, "ghi_chu": ghi, "trang_thai": tt,
            "ap": {k: v for k, v in (yc.get("ap") or {}).items() if k in GIOI_HAN and isinstance(v, (int, float))}}


def luu(thu_muc_da, ten_anh, yc):
    """Thêm / sửa một yêu cầu (theo id). Không có nút lẫn ghi chú -> lỗi."""
    yc = _sach(yc)
    if not yc["nut"] and not yc["ghi_chu"].strip():
        return {"ok": False, "loi": "Chọn ít nhất một nút hoặc ghi chú"}
    with _KHOA:
        d = doc(thu_muc_da)
        ds = d["anh"].setdefault(khoa_anh(ten_anh), [])
        for i, x in enumerate(ds):
            if x.get("id") == yc["id"]:
                ds[i] = yc
                break
        else:
            ds.append(yc)
        _ghi(thu_muc_da, d)
    return {"ok": True, "yc": yc}


def xoa(thu_muc_da, ten_anh, id_):
    with _KHOA:
        d = doc(thu_muc_da)
        k = khoa_anh(ten_anh)
        d["anh"][k] = [x for x in d["anh"].get(k, []) if x.get("id") != id_]
        if not d["anh"][k]:
            d["anh"].pop(k)
        _ghi(thu_muc_da, d)
    return {"ok": True}


def de_xuat(yc, ts, md):
    """Thông số mới (chỉ các thanh bị đổi) = thông số hiện tại + lượng theo mức, kẹp trong GIOI_HAN."""
    he = MUC.get(yc.get("muc"), 1.0)
    da_moi = float(ts.get("da_moi", md.get("da_moi", 0)) or 0) > 0
    them = {}
    for m in yc.get("nut", []):
        t = THEO_MA.get(m)
        if not t or t[2] == "C":
            continue
        cap = t[3]
        if isinstance(cap, dict):
            k1, v1, k2, v2 = cap["da"]
            cap = [(k1, v1)] if da_moi else [(k2, v2)]
        for k, v in cap:
            them[k] = them.get(k, 0) + v * he
    moi = {}
    for k, v in them.items():
        if k not in md:
            continue
        lo, hi = GIOI_HAN[k]
        cu = float(ts.get(k, md[k]) if isinstance(ts.get(k, md[k]), (int, float)) else md[k])
        x = min(hi, max(lo, cu + v))
        moi[k] = round(x, 2) if k == "phoi_sang" else round(x)
    return moi


def can_lam_tay(yc):
    return [THEO_MA[m][1] for m in yc.get("nut", []) if m in THEO_MA and (THEO_MA[m][2] == "C" or not THEO_MA[m][3])]


def nhap(thu_muc_da, du_lieu, ten_cac_anh):
    """Nhập tệp từ trang khách. Ảnh không có trong dự án -> báo, không ghi."""
    ds = du_lieu.get("yeu_cau") if isinstance(du_lieu, dict) else du_lieu
    if not isinstance(ds, list):
        return {"ok": False, "loi": "Tệp không đúng dạng: cần {\"yeu_cau\": [...]}"}
    co = {khoa_anh(t) for t in ten_cac_anh}
    vao, thieu = 0, []
    with _KHOA:
        d = doc(thu_muc_da)
        for x in ds[:5000]:
            if not isinstance(x, dict):
                continue
            k = khoa_anh(x.get("anh", ""))
            if k not in co:
                thieu.append(str(x.get("anh", ""))[:80])
                continue
            yc = _sach(dict(x, trang_thai="cho", ap={}))
            if not yc["nut"] and not yc["ghi_chu"].strip():
                continue
            l = d["anh"].setdefault(k, [])
            if any(y.get("id") == yc["id"] for y in l):      # nhập lại cùng tệp: không nhân đôi
                continue
            l.append(yc)
            vao += 1
        _ghi(thu_muc_da, d)
    return {"ok": True, "vao": vao, "thieu": thieu[:50], "so_thieu": len(thieu)}


# ---------------------------------------------------------------- [XUA-13] giao lại ảnh đã sửa theo góp ý
DUOI_GIAO = (".jpg", ".jpeg", ".png", ".tif", ".tiff")
DANG_THEO_DUOI = {".jpg": "jpg", ".jpeg": "jpg", ".png": "png", ".tif": "tif", ".tiff": "tif"}


def thu_muc_giao(thu_muc_da):
    return str(doc(thu_muc_da).get("thu_muc_giao") or "")


def dat_thu_muc_giao(thu_muc_da, duong):
    with _KHOA:
        d = doc(thu_muc_da)
        d["thu_muc_giao"] = str(duong or "")
        _ghi(thu_muc_da, d)


def chi_muc_giao(thu_muc):
    """{tên không đuôi viết thường: [đường file ảnh]} – chỉ tầng đầu của thư mục giao, bỏ file ẩn / tạm."""
    ra = {}
    try:
        ds = sorted(os.listdir(thu_muc))
    except OSError:
        return ra
    for t in ds:
        f = os.path.join(thu_muc, t)
        if t.startswith(".") or os.path.splitext(t)[1].lower() not in DUOI_GIAO or not os.path.isfile(f):
            continue
        ra.setdefault(khoa_anh(t), []).append(f)
    return ra


def da_sua_xong(ds_yc):
    """Ảnh được giao lại khi mọi yêu cầu (trừ Từ chối) đã Đã áp / Xong và có ít nhất một yêu cầu như vậy."""
    con = [y for y in ds_yc if y.get("trang_thai") != "tu_choi"]
    return bool(con) and all(y.get("trang_thai") in ("da_ap", "xong") for y in con)


# ---------------------------------------------------------------- [PHN-16] phản hồi khách: chọn / tim / khen (từ trang khách)
LOAI_PH = {"tim": "Trái tim", "chon": "Chọn", "khen": "Khen"}
HAU_TO_XUAT = ("_loop", "_khach", "_in")         # tên ảnh Loop xuất: DSC0123_KHACH.jpg -> khớp DSC0123


def khoa_khach(ten):
    """Tên ảnh khách gửi lại (thường là tên file đã xuất) -> khoá ảnh gốc: bỏ đuôi và hậu tố Loop thêm khi xuất."""
    k = khoa_anh(ten)
    for h in HAU_TO_XUAT:
        if k.endswith(h) and len(k) > len(h):
            return k[:-len(h)]
    return k


def them_phan_hoi(thu_muc_da, ds):
    """ds: [(khoá ảnh, {loai, ghi_chu, nguoi, id})]. Nhập lại cùng tệp (cùng id) không cộng hai lần. Lời khách chỉ là chữ."""
    vao = 0
    with _KHOA:
        d = doc(thu_muc_da)
        ph = d.setdefault("phan_hoi", {})
        for k, x in ds:
            loai = x.get("loai")
            if loai not in LOAI_PH:
                continue
            m = ph.setdefault(k, {"tim": 0, "chon": 0, "khen": [], "id": []})
            ma = str(x.get("id") or "")[:40]
            if ma and ma in m["id"]:
                continue
            if ma:
                m["id"] = (m["id"] + [ma])[-200:]
            if loai == "khen":
                m["khen"].append({"ghi_chu": str(x.get("ghi_chu") or "")[:500], "luc": time.strftime("%d/%m/%Y %H:%M"),
                                  "nguoi": x.get("nguoi") if x.get("nguoi") in NGUOI else "co_dau_chu_re"})
                m["khen"] = m["khen"][-50:]
            else:
                m[loai] = int(m.get(loai, 0)) + 1
            vao += 1
        _ghi(thu_muc_da, d)
    return vao


def tom_phan_hoi(d, k):
    """{tim, chon, khen, gy (yêu cầu còn chờ), gy_tat} cho một ảnh – hiện dấu trên dải ảnh."""
    m = (d.get("phan_hoi") or {}).get(k) or {}
    yc = (d.get("anh") or {}).get(k) or []
    r = {"tim": int(m.get("tim", 0)), "chon": int(m.get("chon", 0)), "khen": len(m.get("khen") or []),
         "gy": sum(1 for y in yc if y.get("trang_thai") == "cho"), "gy_tat": len(yc)}
    return r if any(r.values()) else None

