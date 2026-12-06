#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kiem_xuat.py – [XUA-06][XUA-07] Xuất HẾT mọi ảnh; ảnh nào có bước chỉnh chưa áp / khác thường thì vào danh sách xem lại. Trước đây bước nào hỏng lúc dựng (da, chân dung, dáng, nền…)
thì Loop bỏ qua bước đó và vẫn xuất; lỗi chỉ hiện trên giao diện.
- Sổ ghi theo LUỒNG: nhiều ảnh xuất song song + ảnh đang xem dùng chung da._LOI nên đọc thẳng sổ chung sẽ lẫn ảnh.
- Bước hỏng: dựng lại một lần; vẫn hỏng -> VẪN xuất, ghi vào báo cáo (người dùng yêu cầu 04/12: không chặn xuất).
  Chỉ ảnh không thể ra tệp (mất file gốc, ổ đầy…) mới là lỗi.
m: module loop_retouch."""
import collections
import json
import os
import shutil
import sys
import threading
import time
import uuid

import cv2
import numpy as np

TL = threading.local()
_M = {}
TEN = {"da": "da", "hai_hoa": "hài hoà da", "trang_diem": "trang điểm", "khoi": "tạo khối mặt", "chan_dung": "chân dung học từ Evoto",
       "da_moi": "Da mới", "toc": "tóc", "chan_toc": "chân tóc / khuôn mặt", "ap": "dáng người", "chuan_hoa": "chuẩn hoá màu",
       "thich_ung": "màu thích ứng", "nen": "phông nền", "phong_cach": "phong cách đã học", "loi_mat": "Da mới: nét mặt / tóc",
       "loi_than": "Da mới: da thân"}
CANH = {"vision": "Apple Vision không dùng được (nhận người kiểu cơ bản)", "vision_nguoi": "tách người lỗi (dùng cách cơ bản)",
        "vision_tung_nguoi": "tách từng người lỗi (dùng cách cơ bản)", "nguoi": "mặt nạ người lỗi (dùng cách cơ bản)",
        "bao_ve": "không bảo vệ được nền khi uốn dáng"}


class _So(dict):
    """dict ghi thêm vào sổ của luồng đang xuất (nếu có)."""

    def __init__(self, loai, cu):
        super().__init__(cu)
        self._loai = loai

    def _ghi(self, k, v):
        s = getattr(TL, "so", None)
        if s is not None:
            s[self._loai][k] = v

    def __setitem__(self, k, v):
        super().__setitem__(k, v)
        self._ghi(k, v)

    def update(self, *a, **kw):
        for k, v in dict(*a, **kw).items():
            self[k] = v

    def clear(self):
        super().clear()
        s = getattr(TL, "so", None)
        if s is not None:
            s[self._loai].clear()


def gan(m):
    _M["m"] = m
    for mod, ten, loai in ((m.da, "_LOI", "loi"), (m.lc.ma, "_LOI", "loi"), (m.dmoi, "THONG_KE", "dm"), (m.cdh, "THONG_KE", "cd")):
        if mod is not None and not isinstance(getattr(mod, ten), _So):
            setattr(mod, ten, _So(loai, getattr(mod, ten)))

    def in_ra(*a, **kw):                           # lõi chỉ IN lỗi phân vùng rồi bỏ qua người đó
        s = getattr(TL, "so", None)
        if s is not None and a and str(a[0]).startswith("Lỗi"):
            s["in"].append(" ".join(str(x) for x in a))
        print(*a, **kw)
    m.ca.print = in_ra
    if m.mna is not None:
        m.mna.print = in_ra


def _ket_qua(so, p):
    """(bước hỏng, điều đáng ngờ) của lần dựng vừa xong."""
    hong, ghi = [], []
    for k, v in so["loi"].items():
        if v and k not in CANH:
            hong.append(f"{TEN.get(k, k)} ({v})")
        elif v:
            ghi.append(CANH[k])
    for k in ("loi_mat", "loi_than"):
        if so["dm"].get(k):
            hong.append(f"{TEN[k]} ({so['dm'][k]})")
    cd = so["cd"]
    if cd.get("bat") and not cd.get("da_ap") and cd.get("ly_do") not in (None, "đang tắt"):
        hong.append("chân dung học từ Evoto: " + cd["ly_do"])
    if cd.get("bo_sang_toi"):
        ghi.append(cd["bo_sang_toi"])
    dm = so["dm"]
    if dm.get("bat") and dm.get("da_ap") and not dm.get("mo_hinh") and float(p.get("dm_min", 100) or 0) > 0:
        ghi.append("Da mới chạy không có mô hình (bản đơn giản)")
    if p.get("cd_tep") and dm.get("bat") and not dm.get("mat"):
        ghi.append("ảnh học có người nhưng lúc xuất không thấy khuôn mặt nào – Da mới chưa áp")
    return hong, ghi + sorted(set(so["in"]))


def canh(chu):
    """Bước dựng báo điều cần xem lại của ảnh đang xuất ở luồng này."""
    s = getattr(TL, "so", None)
    if s is not None and chu not in s["canh"]:
        s["canh"].append(chu)


def _kiem_tep(f):
    """Tệp vừa xuất đọc lại được, không rỗng. Trả điều đáng ngờ; hỏng thì ném lỗi."""
    try:
        a = cv2.imdecode(np.fromfile(f, np.uint8), cv2.IMREAD_REDUCED_COLOR_8)
    except (cv2.error, OSError):
        a = None
    if a is None or a.size == 0:
        raise ValueError(f"tệp ghi ra không đọc lại được ({os.path.basename(f)})")
    tb, dl = float(a.mean()), float(a.std())
    if dl < 1.5:
        return ["ảnh ra một màu phẳng – cần xem lại"]
    if tb < 14:
        return ["ảnh ra gần như đen – cần xem lại"]
    return ["ảnh ra gần như trắng – cần xem lại"] if tb > 244 else []


def xuat(duong, p, tc, ghi=None):
    """Như xuat_mot cũ nhưng: dựng vào thư mục tạm, kiểm mọi bước, kiểm tệp, đạt mới chuyển ra chỗ thật."""
    m = _M["m"]
    dich, con = tc["thu_muc"], tc.get("thu_muc_con")
    tc = dict(tc)
    if con:
        dich = os.path.join(dich, m.re.sub(r'[\\/:*?"<>|]', "_", str(con).strip()) or "XUAT")
        tc["thu_muc_con"] = ""
    if os.path.abspath(dich) == os.path.abspath(os.path.dirname(duong)) and not tc.get("hau_to"):
        tc["hau_to"] = "_loop"
    os.makedirs(dich, exist_ok=True)
    tam = os.path.join(dich, ".loop_dang_xuat_" + uuid.uuid4().hex[:12])
    try:
        for lan in (0, 1):
            shutil.rmtree(tam, ignore_errors=True)
            os.makedirs(tam)
            TL.so = so = {"loi": {}, "dm": {}, "cd": {}, "in": [], "canh": []}
            try:
                tep = m._xuat_mot_goc(duong, p, dict(tc, thu_muc=tam))
            finally:
                TL.so = None
            hong, dang_ngo = _ket_qua(so, p)
            try:
                for t in tep:
                    dang_ngo += _kiem_tep(t)
            except ValueError as e:
                if lan:
                    raise
                hong.append(str(e))
            if not hong:
                break
            print(time.strftime("%H:%M:%S"), "[xuất]", os.path.basename(duong), "bước hỏng:", "; ".join(hong), file=sys.stderr)
            # [XUA-08] chân dung chép nhầm / thiếu tệp: dựng lại chắc chắn hỏng y hệt -> không dựng lần 2 (ảnh đó xuất nhanh gấp đôi)
            if all(x.startswith("chân dung học từ Evoto: ") for x in hong):
                break
        dang_ngo = so["canh"] + ["CHƯA ÁP ĐƯỢC: " + x for x in hong] + dang_ngo
        ra = []
        de = tc.get("ghi_de_tep")                  # [XUA-13] góp ý khách: ghi đè ĐÚNG file cùng tên trong thư mục giao
        for t in tep:
            if de and len(tep) == 1:
                ra.append(ghi_de_giu_cu(t, de, tc.get("ban_cu_tm"), duong))
                continue
            ten, duoi = os.path.splitext(os.path.basename(t))
            f = m.ten_khong_trung(dich, ten, duoi)
            os.replace(t, f)
            ra.append(f)
        if ghi is not None:
            ghi += dang_ngo
        return ra
    finally:
        shutil.rmtree(tam, ignore_errors=True)


def ghi_de_giu_cu(t, dich, ban_cu, goc):
    """[XUA-13] Chép file cũ sang thư mục bản cũ (không xoá), rồi thay nguyên tử bằng ảnh mới, giữ đúng tên + đuôi.
    Không bao giờ ghi lên ảnh gốc hay file RAW; chép bản cũ hỏng thì KHÔNG ghi đè."""
    rd = os.path.realpath(dich)
    if rd == os.path.realpath(goc) or os.path.splitext(dich)[1].lower() not in (".jpg", ".jpeg", ".png", ".tif", ".tiff"):
        raise ValueError("không ghi đè: " + os.path.basename(dich) + " là ảnh gốc / không phải file giao khách")
    if os.path.isfile(dich):
        ban_cu = ban_cu or os.path.join(os.path.dirname(dich), "_ban_cu_loop", time.strftime("%Y-%m-%d_%H%M%S"))
        os.makedirs(ban_cu, exist_ok=True)
        ten, duoi = os.path.splitext(os.path.basename(dich))
        du, k = os.path.join(ban_cu, ten + duoi), 2
        while os.path.exists(du):
            du, k = os.path.join(ban_cu, f"{ten}_{k}{duoi}"), k + 1
        shutil.copy2(dich, du)
        if os.path.getsize(du) != os.path.getsize(dich):
            raise ValueError("chép bản cũ không đủ – không ghi đè " + os.path.basename(dich))
    os.replace(t, dich)
    return dich


# ---------------------------------------------------------------- trước khi xuất: ảnh đã đủ chỉnh sửa chưa
def tien_do_hoc(pid):
    """{tên ảnh: kết quả} của lượt Học từ Evoto của dự án ({} = dự án không học Evoto)."""
    m = _M["m"]
    ra = {}
    for t in ("evoto_tien_do_cd.json", "evoto_tien_do.json"):
        d = m.lme.doc_json_an_toan(os.path.join(m.THU_MUC_DU_AN, str(pid), t)) or {}
        for x in d.get("ds") or []:
            ra[x] = (d.get("hoc") or {}).get(x) or {}
    return ra


def truoc(duong, ph, hoc):
    """[ghi chú] về ảnh trước khi dựng (chưa học, chưa chỉnh, màu mượn…)."""
    m = _M["m"]
    ts = (ph or {}).get("ts") or {}
    ten, ghi = os.path.basename(duong), []
    sua = bool(ts) and m.da_chinh(ph)
    if ten in hoc and not m.lme.la_mau_evoto(ts):
        ly = hoc[ten].get("ghi") or "chưa tới lượt"
        q = m.ca.doc_tham_so(ts)                   # chỉ có dáng / da / cắt (áp hàng loạt) thì vẫn là CHƯA có màu
        mau = [k for k, v in m.ca.MAC_DINH.items() if q[k] != v and k not in m.ca._K_KHONG_PHAI_MAU and k not in m.ca.K_MAT
               and k not in ("nhom", "xoa_nhan", "xoa_nhan_bo_trang", "thang_xong", "lut_min")]
        if not sua or not mau:
            return [f"CHƯA CÓ MÀU EVOTO ({ly})"]
        ghi.append(f"không có màu Evoto, chỉ có chỉnh sửa khác ({ly})")
    elif not sua:
        ghi.append("ảnh chưa chỉnh gì – ra như ảnh gốc")
    if ts and m.lme.la_mau_muon(ts):
        ghi.append("màu MƯỢN từ ảnh kế bên" + (" – ít giống, cần xem" if m._dau_muon(ph) == 2 else ""))
    return ghi


def chinh_them(pid, ds):
    """Các thanh bị đổi so với lúc học Evoto, gộp theo giá trị -> dòng báo cáo (áp nhầm hàng loạt thì thấy ngay)."""
    m = _M["m"]
    dem = collections.defaultdict(list)
    nhan = {}
    for t in m.ca.GIAO_DIEN:
        for s in t["sections"]:
            for it in s["items"]:
                if it.get("k"):
                    nhan[it["k"]] = f"{t['tab']} · {it.get('nhan') or it['k']}"
    for f in ds:
        ts = (m.doc_phien(f, pid) or {}).get("ts") or {}
        if not m.lme.la_mau_evoto(ts):
            continue
        goc = m.lme.doc_json_an_toan(os.path.join(m.ca.THU_MUC_CONG_THUC, ts["lut"][:-5] + ".json"))
        if not goc:
            continue
        goc = m._ts_tu_mau(goc)
        for k in set(ts) & set(goc):
            if k not in m.lme._BO_QUA_SO and k != "kiem" and ts[k] != goc[k] and json.dumps(ts[k], sort_keys=True) != json.dumps(goc[k], sort_keys=True):
                v = f"{goc[k]} → {ts[k]}" if isinstance(ts[k], (int, float, str)) else "đã đổi"
                dem[nhan.get(k, k), v].append(os.path.basename(f))
    return [f"{k}: {v} – {len(x)} ảnh" + (f" ({', '.join(x)})" if len(x) <= 5 else "")
            for (k, v), x in sorted(dem.items(), key=lambda z: -len(z[1]))]


def bao_cao(pid, ten, thu_muc, ds, so_xong, loi, ghi, luon=True):
    """Ghi '<thu_muc>/BAO CAO XUAT - <tên>.txt'. ghi: {tên ảnh: [ghi chú]}. luon=False: chỉ ghi khi có điều khác thường."""
    m = _M["m"]
    try:
        them = chinh_them(pid, ds)
    except Exception as e:                         # noqa: BLE001
        them = [f"(không đọc được: {e})"]
    ghi = {k: list(dict.fromkeys(v)) for k, v in ghi.items() if v}
    if not (luon or loi or ghi):
        return ""
    d = [f"BÁO CÁO XUẤT – {ten}", time.strftime("%H:%M %d/%m/%Y"), f"Nơi xuất: {thu_muc}",
         f"Đã xuất {so_xong}/{len(ds)} ảnh · không ra được tệp {len(loi)} · cần xem lại {len(ghi)}", ""]
    d += ["KHÔNG RA ĐƯỢC TỆP (sửa xong bấm “Thử lại ảnh lỗi”):"] + ["  - " + x for x in loi] + [""] if loi else []
    d += ["ĐÃ XUẤT – DANH SÁCH CẦN XEM LẠI:"] + [f"  - {k}: {'; '.join(v)}" for k, v in sorted(ghi.items())] + [""] if ghi else []
    d += ["CHỈNH THÊM SAU KHI HỌC EVOTO (kiểm xem có áp nhầm không):"] + ["  - " + x for x in them] + [""] if them else []
    if not loi and not ghi:
        d.append("Mọi ảnh đã áp đủ các bước, không có ảnh khác thường.")
    f = os.path.join(thu_muc, f"BAO CAO XUAT - {m.ten_thu_muc_da(ten)}.txt")
    try:
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("\n".join(d) + "\n")
    except OSError as e:
        print("Không ghi được báo cáo xuất:", e, file=sys.stderr)
        return ""
    return f
