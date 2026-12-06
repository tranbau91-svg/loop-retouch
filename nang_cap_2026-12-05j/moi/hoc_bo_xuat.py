"""[EVO-17] HỌC TỪ ẢNH EVOTO ĐÃ XUẤT – không lái Evoto, không chụp màn hình.

Bạn xuất cùng một lô ảnh từ Evoto ở 3 giai đoạn, mỗi giai đoạn một thư mục con trong MỘT thư mục bộ:
    A_mau   – chỉ màu (tắt chân dung)          -> Loop học MÀU (so với RAW)
    B_da    – màu + da (thanh dáng về 0)        -> Loop học DA (so với A)
    C_full  – đầy đủ như khi giao khách          -> Loop học DÁNG / bóp hình (so với B)
Thiếu B hoặc A vẫn chạy (chỉ có C = học như một khung Evoto thường). Thư mục bộ chỉ có ảnh, không thư mục con
-> coi là C. Tên file xuất phải giữ tên RAW (DSC06351.jpg, DSC06351-Edit.jpg… đều nhận).

Mỗi ảnh khớp tên trong dự án đang mở: đọc file xuất (sRGB; Display P3 tự đổi), thu về cỡ học 2600 px, gọi đúng
hàm học Evoto hiện có (lay_mau_evoto.hoc_tron_bo: màu từ A, da từ B, dáng từ C, kiểm kết quả như cũ) rồi áp vào ảnh.
Ảnh đã chỉnh tay giữ nguyên. Ảnh lỗi chỉ ghi vào danh sách, không dừng lượt.

Kèm mỗi ảnh: nhãn MÔI TRƯỜNG (ISO, tốc độ, khẩu, flash, độ sáng, ấm / lạnh) -> CAI SAN/_hoc_anh/bo_xuat/<bộ>.json,
để bước sau chọn bộ học gần nhất cho dự án khác (chưa làm ở bước này).
"""
import json
import os
import re
import threading
import time
import unicodedata

import cv2
import numpy as np

import lay_mau_evoto as lme
import video_mau as vm

DUOI = (".jpg", ".jpeg", ".tif", ".tiff", ".png")
CANH_HOC = 2600                     # = cỡ RAW Loop dựng để học (lme._doc_goc) – ảnh xuất to hơn không thêm gì
GIAI_DOAN = ("mau", "da", "full")
_TU = {"mau": {"a", "mau", "color", "colour", "chimau"},
       "da": {"b", "da", "skin", "mauda"},
       "full": {"c", "full", "day", "daydu", "du", "final", "hoantat", "xong"}}


def _bo_dau(s):
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def loai_thu_muc(ten):
    """'mau' | 'da' | 'full' | None theo tên thư mục con (A_mau, B da, 3-full, Color…)."""
    tu = [t for t in re.split(r"[^a-z0-9]+", _bo_dau(ten)) if t]
    if not tu:
        return None
    for loai in GIAI_DOAN:                               # chữ đầu A / B / C, hoặc 1 / 2 / 3
        if tu[0] == "abc"[GIAI_DOAN.index(loai)] or tu[0] == "123"[GIAI_DOAN.index(loai)]:
            return loai
    for loai in GIAI_DOAN:
        if any(t in _TU[loai] for t in tu):
            return loai
    return None


def _co_anh(d):
    try:
        return any(x.lower().endswith(DUOI) and not x.startswith(".") for x in os.listdir(d))
    except OSError:
        return False


def quet(thu_muc):
    """{'mau': thư mục, 'da': …, 'full': …} (thiếu giai đoạn nào thì không có khoá đó)."""
    thu_muc = os.path.expanduser(str(thu_muc or "")).rstrip("/")
    if not os.path.isdir(thu_muc):
        return {}
    gd = {}
    for x in sorted(os.listdir(thu_muc)):
        d = os.path.join(thu_muc, x)
        if x.startswith(".") or not os.path.isdir(d) or not _co_anh(d):
            continue
        loai = loai_thu_muc(x)
        if loai and loai not in gd:
            gd[loai] = d
    if not gd and _co_anh(thu_muc):
        gd["full"] = thu_muc
    return gd


def chi_muc(d):
    """{tên gốc viết thường: [đường dẫn…]} các ảnh trong thư mục d."""
    m = {}
    for x in os.listdir(d):
        if x.startswith(".") or not x.lower().endswith(DUOI):
            continue
        m.setdefault(os.path.splitext(x)[0].lower(), []).append(os.path.join(d, x))
    return m


def tim(cm, ten_raw):
    """File xuất của ảnh RAW ten_raw: cùng tên, hoặc tên + đuôi ngăn bởi dấu (DSC06351-Edit, DSC06351_1, 'DSC06351 (2)').
    DSC0635 không ăn nhầm DSC06351 (sau tên phải là dấu, không phải chữ / số)."""
    k = os.path.splitext(os.path.basename(ten_raw))[0].lower()
    if k in cm:
        return sorted(cm[k])[0]
    hop = [p for s, ds in cm.items() if s.startswith(k) and not s[len(k)].isalnum() for p in ds]
    return min(hop, key=lambda p: (len(os.path.basename(p)), p)) if hop else None


def he_mau(p):
    """Tên hệ màu nhúng trong file ('' nếu không có = coi là sRGB)."""
    try:
        from PIL import Image, ImageCms
        with Image.open(p) as im:
            icc = im.info.get("icc_profile")
        if not icc:
            return ""
        import io
        return ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc))).strip()
    except Exception:                                    # noqa: BLE001
        return ""


def doc_xuat(p, canh=CANH_HOC):
    """Ảnh xuất -> BGR 8 bit sRGB, cạnh dài tối đa `canh`. (ảnh, ghi chú hệ màu) hoặc (None, lý do)."""
    a = cv2.imread(p, cv2.IMREAD_COLOR | cv2.IMREAD_ANYDEPTH)   # IMREAD_COLOR: xoay theo EXIF như ảnh RAW đã dựng
    if a is None:
        return None, "không đọc được file"
    if a.dtype == np.uint16:
        a = (a.astype(np.float32) / 257.0 + 0.5).astype(np.uint8)
    elif a.dtype != np.uint8:
        a = np.clip(a.astype(np.float32) * (255.0 if a.max() <= 1.0 else 1.0), 0, 255).astype(np.uint8)
    s = canh / max(a.shape[:2])
    if s < 1:
        a = cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    hm = he_mau(p)
    t = _bo_dau(hm)
    if "p3" in t:
        a = vm.p3_sang_srgb(a)
        return a, "Display P3 → sRGB"
    if "adobe" in t or "prophoto" in t:
        return a, f"⚠ hệ màu {hm} – nên xuất sRGB"
    return a, ""


def _exif(f):
    try:
        import CoreFoundation
        import Quartz
        u = CoreFoundation.CFURLCreateWithFileSystemPath(None, f, 0, False)
        ng = Quartz.CGImageSourceCreateWithURL(u, None)
        tc = Quartz.CGImageSourceCopyPropertiesAtIndex(ng, 0, None) or {}
        return dict(tc.get("{Exif}") or {}), dict(tc.get("{TIFF}") or {})
    except Exception:                                    # noqa: BLE001
        return {}, {}


def moi_truong(f, goc):
    """Nhãn môi trường của một ảnh (EXIF + RAW đã dựng): để chọn bộ học gần nhất về sau."""
    e, tf = _exif(f)
    iso = e.get("ISOSpeedRatings")
    if iso is not None and not isinstance(iso, (int, float)):   # Quartz trả NSArray (không phải list)
        try:
            iso = list(iso)[0]
        except (TypeError, IndexError):
            iso = None
    d = {"iso": int(iso) if isinstance(iso, (int, float)) else None,
         "toc": float(e["ExposureTime"]) if isinstance(e.get("ExposureTime"), (int, float)) else None,
         "khau": float(e["FNumber"]) if isinstance(e.get("FNumber"), (int, float)) else None,
         "flash": bool(int(e["Flash"]) & 1) if isinstance(e.get("Flash"), (int, float)) else None,
         "may": str(tf.get("Model") or "")}
    try:
        n = cv2.resize(goc, (256, round(256 * goc.shape[0] / goc.shape[1])), interpolation=cv2.INTER_AREA)
        lab = cv2.cvtColor(n, cv2.COLOR_BGR2LAB).astype(np.float32)
        d["sang"] = round(float(lab[..., 0].mean()) * 100 / 255, 1)                # L 0–100
        d["am"] = round(float(lab[..., 2].mean() - 128), 1)                       # b*: + ấm (vàng), − lạnh (xanh)
        d["tuong_phan"] = round(float(lab[..., 0].std()) * 100 / 255, 1)
    except Exception:                                    # noqa: BLE001
        pass
    if d.get("flash"):
        d["nhan"] = "flash"
    elif d.get("sang") is not None and d["sang"] < 28:
        d["nhan"] = "tối"
    elif d.get("iso") and d["iso"] >= 3200:
        d["nhan"] = "trong nhà thiếu sáng"
    elif d.get("am") is not None and d["am"] > 18:
        d["nhan"] = "ánh vàng"
    elif d.get("sang") is not None and d["sang"] > 62:
        d["nhan"] = "sáng / ngoài trời"
    else:
        d["nhan"] = "thường"
    return d


def ghep_du_an(gd, ds_tep):
    """[(vị trí trong dự án, file RAW, {giai đoạn: file xuất})] – ảnh có ít nhất một file xuất. Ảnh chỉ có A hoặc B
    (thiếu C) vẫn học: khung đầy đủ lấy giai đoạn muộn nhất có."""
    cm = {k: chi_muc(d) for k, d in gd.items()}
    ra = []
    for i, f in enumerate(ds_tep):
        tep = {k: p for k in GIAI_DOAN if k in cm and (p := tim(cm[k], f))}
        if tep:
            ra.append((i, f, tep))
    return ra


def xem_truoc(thu_muc, ds_tep):
    """Đếm trước khi chạy: thư mục từng giai đoạn, số file, số ảnh khớp tên dự án, ví dụ tên không khớp."""
    gd = quet(thu_muc)
    if not gd:
        return {"ok": False, "loi": "Không thấy ảnh xuất trong thư mục (cần thư mục con A_mau / B_da / C_full, "
                                    "hoặc ảnh nằm thẳng trong thư mục)"}
    cm = {k: chi_muc(d) for k, d in gd.items()}
    hop = ghep_du_an(gd, ds_tep)
    ten_da = {os.path.splitext(os.path.basename(f))[0].lower() for f in ds_tep}
    le = sorted({s for m in cm.values() for s in m if not any(s == t or (s.startswith(t) and not s[len(t)].isalnum())
                                                               for t in ten_da)})
    return {"ok": True, "giai_doan": {k: {"thu_muc": os.path.basename(d), "so": sum(len(v) for v in cm[k].values())}
                                      for k, d in gd.items()},
            "khop": len(hop), "du_3": sum(1 for *_, t in hop if len(t) == 3),
            "khong_khop": len(le), "vi_du_khong_khop": le[:5]}


def _ghi_bo(mt, ten_bo, dong):
    thu = os.path.join(mt["thu_muc_cs"](), lme.THU_MUC_HOC, "bo_xuat")
    os.makedirs(thu, exist_ok=True)
    tep = os.path.join(thu, re.sub(r"[^\w\-]+", "_", ten_bo)[:80] + ".json")
    cu = lme.doc_json_an_toan(tep) or {}
    anh = dict(cu.get("anh") or {})
    anh.update(dong)
    d = {"ten": ten_bo, "cap_nhat": time.strftime("%Y-%m-%d %H:%M:%S"), "anh": anh}
    lme._ghi_json(tep, d)
    return tep


def bat_dau(thu_muc, mt, ds_tep):
    """Chạy nền: học từng ảnh khớp tên. Tiến độ hiện ở danh sách Học từ Evoto (lme.TT) như lượt lái Evoto."""
    if lme.TT["dang_chay"] or lme.LM["dang_chay"]:
        return {"ok": False, "loi": "Đang học từ Evoto – bấm Dừng hoặc chờ xong"}
    gd = quet(thu_muc)
    hop = ghep_du_an(gd, ds_tep) if gd else []
    if not hop:
        xt = xem_truoc(thu_muc, ds_tep)
        return {"ok": False, "loi": xt.get("loi") or ("Không ảnh xuất nào trùng tên ảnh trong dự án" + (
            f" (ví dụ: {', '.join(xt['vi_du_khong_khop'][:3])})" if xt.get("vi_du_khong_khop") else ""))}
    with lme._TD_KHOA:                                   # lượt này không ghi vào tiến độ lượt lái Evoto cũ
        lme.TD.clear()
    lme._TD_TEP[0] = None
    ten_bo = os.path.basename(os.path.expanduser(thu_muc).rstrip("/")) or "bo"
    with lme._KHOA:
        lme.TT.update(dang_chay=True, dung=False, buoc=f"Học từ ảnh xuất “{ten_bo}”", tong=len(hop), da_chup=0,
                      da_ap=0, ds=[], loi="", lech=0, phien=lme.TT["phien"] + 1, muon=0,
                      ghi_chu="Giai đoạn có: " + ", ".join({"mau": "A màu", "da": "B da", "full": "C đầy đủ"}[k]
                                                           for k in GIAI_DOAN if k in gd))
    mt = dict(mt, che_do="tron_bo")
    threading.Thread(target=_chay, args=(hop, mt, ten_bo), daemon=True, name="hoc_bo_xuat").start()
    return {"ok": True, "tong": len(hop)}


def _mot_anh(f, tep, mt):
    """Học một ảnh. Trả về (báo cáo, ghi chú)."""
    ghi, anh = [], {}
    for k in GIAI_DOAN:
        if k in tep:
            a, g = doc_xuat(tep[k])
            if a is None:
                ghi.append(f"{k}: {g}")
                continue
            anh[k] = a
            if g:
                ghi.append(g)
    if not anh:
        raise lme.HocSai("không đọc được file xuất nào – " + "; ".join(ghi))
    full = anh.get("full")
    if full is None:                                     # thiếu C: khung đầy đủ = giai đoạn muộn nhất có
        full = anh.get("da", anh.get("mau"))
    vung_mau = anh.get("mau") if "full" in anh or "da" in anh else None
    vung_da = anh.get("da") if "full" in anh else None
    goc = lme._doc_goc(f, mt["doc_anh"])
    bc = lme.hoc_tron_bo(f, full, goc, mt, vung_mau, vung_da)
    return bc, ghi, goc, full


def _chay(hop, mt, ten_bo):
    dong_bo = {}
    try:
        for n, (i, f, tep) in enumerate(hop):
            if lme.TT["dung"]:
                break
            ten = os.path.basename(f)
            lme._ghi(buoc=f"Đang học {ten} ({n + 1}/{len(hop)})", da_chup=n + 1)
            lme._dong(i, n=n + 1, ten=ten, trang_thai="dang_hoc",
                      ghi="có " + " + ".join({"mau": "A", "da": "B", "full": "C"}[k] for k in GIAI_DOAN if k in tep))
            try:
                bc, ghi, goc, full = _mot_anh(f, tep, mt)
                lme._dong(i, anh=lme._anh_nho_b64(full))
                if bc.get("bo_qua"):
                    lme._dong(i, trang_thai="bo_qua", ghi=bc["bo_qua"])
                    dong_bo[ten] = {"kq": "bo_qua", "ghi": bc["bo_qua"]}
                    continue
                t = lme._ghi_tron_bo(bc)
                if "da" not in tep and "full" in tep:
                    t += " · không có B: da học lẫn với dáng"
                lme._dong(i, trang_thai="da_ap", de_truoc=bc.get("de_truoc"), de_sau=bc.get("de_sau"),
                          ghi=" · ".join([t] + ghi))
                with lme._KHOA:
                    lme.TT["da_ap"] += 1
                cd = bc.get("chan_dung") or {}
                dong_bo[ten] = {"kq": "da_ap", "khoa": mt["khoa_anh"](f), "giai_doan": sorted(tep),
                                "de_sau": bc.get("de_sau"), "bop_p95": cd.get("dich_p95_px"),
                                "moi_truong": moi_truong(f, goc)}
            except lme.HocSai as e:
                lme._dong(i, trang_thai="loi", ghi=str(e))
                dong_bo[ten] = {"kq": "loi", "ghi": str(e)[:200]}
            except Exception as e:                       # noqa: BLE001
                import sys
                import traceback
                print(time.strftime("%H:%M:%S"), "Học ảnh xuất – lỗi", ten, file=sys.stderr)
                traceback.print_exc()
                lme._dong(i, trang_thai="loi", ghi=str(e)[:200] or type(e).__name__)
                dong_bo[ten] = {"kq": "loi", "ghi": (str(e) or type(e).__name__)[:200]}
            if len(dong_bo) % 10 == 0:
                try:
                    _ghi_bo(mt, ten_bo, dong_bo)
                except OSError:
                    pass
    finally:
        try:
            if dong_bo:
                _ghi_bo(mt, ten_bo, dong_bo)
        except OSError:
            pass
        with lme._KHOA:
            da, tong = lme.TT["da_ap"], lme.TT["tong"]
            loi = sum(1 for d in lme.TT["ds"] if d.get("trang_thai") == "loi")
            lme.TT.update(dang_chay=False, buoc=(("Đã dừng" if lme.TT["dung"] else "Xong") + f" học từ ảnh xuất: đã áp {da}/{tong}") + (f" · {loi} ảnh lỗi (xem danh sách)" if loi else ""))


# ---------------------------------------------------------------- [EVO-19] áp màu đã học cho các ảnh còn lại
# Ảnh không có file xuất: MƯỢN màu (bảng màu + Da mới; không bóp dáng, không bản đồ vùng) của ảnh đã học thật từ
# Evoto GIỐNG NHẤT trong CẢ dự án (lme.muon_mau với ung_vien) – không chỉ ±60 ảnh như nút ⇄ cũ. Điểm = khác ảnh nhỏ
# + phạt khác môi trường (flash, ISO, máy ảnh) + chút khoảng cách. Không đủ giống -> để trống, liệt kê (nên chỉnh tay).
_EXIF_NHANH = {}


def _mt_nhanh(f):
    if f not in _EXIF_NHANH:
        e, tf = _exif(f)
        iso = e.get("ISOSpeedRatings")
        if iso is not None and not isinstance(iso, (int, float)):
            try:
                iso = list(iso)[0]
            except (TypeError, IndexError):
                iso = None
        _EXIF_NHANH[f] = {"iso": iso if isinstance(iso, (int, float)) and iso > 0 else None,
                          "flash": bool(int(e["Flash"]) & 1) if isinstance(e.get("Flash"), (int, float)) else None,
                          "may": str(tf.get("Model") or "")}
    return _EXIF_NHANH[f]


def phat_moi_truong(a, b):
    """Điểm phạt (cùng thang với độ khác ảnh nhỏ của lme.muon_mau) khi hai ảnh khác môi trường chụp."""
    p = 0.0
    if a["flash"] is not None and b["flash"] is not None and a["flash"] != b["flash"]:
        p += 6.0
    if a["iso"] and b["iso"]:
        p += min(6.0, 1.5 * abs(float(np.log2(a["iso"] / b["iso"]))))
    if a["may"] and b["may"] and a["may"] != b["may"]:
        p += 3.0
    return p


def chia_con_lai(mt, tep):
    """(nguồn {j: dữ liệu học thật}, cần [i ảnh chưa có màu Evoto thật, chưa chỉnh tay], giữ [i đã chỉnh tay / khác])."""
    thu = mt["thu_muc_cs"]()
    nguon, can, giu = {}, [], []
    for i, f in enumerate(tep):
        ts = (mt["doc_phien"](f) or {}).get("ts")
        d = lme._nguon_evoto_that(ts, thu)
        if d is not None:
            if not (d.get("nguon_hoc") or {}).get("can_xem"):
                nguon[i] = d
            continue
        if ts and lme._co_chinh({"ts": ts}, mt) and lme.co_chinh_mau_tay(ts, thu, mt):   # [EVO-20] chỉ chỉnh MÀU tay mới giữ
            giu.append(i)                                # chỉnh màu khác / màu mượn bạn đã chỉnh màu thêm: giữ nguyên
            continue
        can.append(i)
    return nguon, can, giu


def xem_con_lai(mt, tep):
    nguon, can, giu = chia_con_lai(mt, tep)
    muon = sum(1 for i in can if lme.la_mau_muon((mt["doc_phien"](tep[i]) or {}).get("ts")))
    return {"ok": True, "nguon": len(nguon), "can": len(can), "giu": len(giu), "da_muon": muon}


def ap_con_lai(mt, tep):
    if lme.TT["dang_chay"] or lme.LM["dang_chay"]:
        return {"ok": False, "loi": "Đang học từ Evoto – bấm Dừng hoặc chờ xong"}
    nguon, can, giu = chia_con_lai(mt, tep)
    if not nguon:
        return {"ok": False, "loi": "Dự án chưa có ảnh nào học màu thật từ Evoto – học từ thư mục ảnh xuất trước"}
    if not can:
        return {"ok": False, "loi": "Không còn ảnh nào cần áp" + (f" ({len(giu)} ảnh bạn đã chỉnh – giữ nguyên)" if giu else "")}
    with lme._TD_KHOA:
        lme.TD.clear()
    lme._TD_TEP[0] = None
    with lme._KHOA:
        lme.TT.update(dang_chay=True, dung=False, buoc=f"Áp màu đã học cho {len(can)} ảnh còn lại", tong=len(can),
                      da_chup=0, da_ap=0, ds=[], loi="", lech=0, phien=lme.TT["phien"] + 1, muon=0,
                      ghi_chu=f"Mượn từ {len(nguon)} ảnh đã học thật, chọn ảnh giống nhất cả dự án"
                              + (f" · giữ nguyên {len(giu)} ảnh bạn đã chỉnh" if giu else ""))
    threading.Thread(target=_chay_con_lai, args=(mt, list(tep), nguon, can), daemon=True, name="ap_con_lai").start()
    return {"ok": True, "tong": len(can), "nguon": len(nguon)}


def _chay_con_lai(mt, tep, nguon, can):
    dv = {}
    phat = lambda i, j: phat_moi_truong(_mt_nhanh(tep[i]), _mt_nhanh(tep[j]))   # noqa: E731
    try:
        for n, i in enumerate(can):
            if lme.TT["dung"]:
                break
            ten = os.path.basename(tep[i])
            lme._ghi(buoc=f"Đang áp {ten} ({n + 1}/{len(can)})", da_chup=n + 1)
            try:
                kq = lme.muon_mau([i], tep, mt, ung_vien=nguon, them_diem=phat, dv=dv)[0]
            except Exception as e:                       # noqa: BLE001
                import sys
                import traceback
                print(time.strftime("%H:%M:%S"), "Áp ảnh còn lại – lỗi", ten, file=sys.stderr)
                traceback.print_exc()
                kq = {"loi": str(e)[:200] or type(e).__name__}
            if "tu" in kq:
                lme._dong(i, n=n + 1, ten=ten, trang_thai="da_ap",
                          ghi=f"⇄ mượn màu từ {kq['tu']} (giống {kq['giong']}%)"
                              + (" – nên xem lại" if kq["giong"] < 40 else ""))
                with lme._KHOA:
                    lme.TT["da_ap"] += 1
            else:
                lme._dong(i, n=n + 1, ten=ten, trang_thai="loi", ghi=kq.get("loi", "?"))
    finally:
        with lme._KHOA:
            da, tong = lme.TT["da_ap"], lme.TT["tong"]
            loi = sum(1 for d in lme.TT["ds"] if d.get("trang_thai") == "loi")
            lme.TT.update(dang_chay=False, buoc=("Đã dừng" if lme.TT["dung"] else "Xong") + f" áp ảnh còn lại: {da}/{tong}"
                          + (f" · {loi} ảnh để trống (không đủ giống – xem danh sách)" if loi else ""))
