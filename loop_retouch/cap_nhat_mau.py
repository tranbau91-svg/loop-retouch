#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cap_nhat_mau.py – NGUỒN CẬP NHẬT gói mẫu Màu AI của Loop Retouch.

Ý tưởng: một máy / phiên Claude bên ngoài soạn gói mẫu màu mới (file .json, chỉ chứa thông số thanh trượt) và đặt
vào một NGUỒN dùng chung; Loop Retouch tự kiểm tra nguồn đó (mỗi ngày một lần hoặc khi bấm) rồi cài gói mới.

Nguồn là một trong hai:
  - thư mục  : ổ mạng / NAS / iCloud Drive / Google Drive đồng bộ về máy … (đọc file trực tiếp);
  - url      : địa chỉ https chứa muc_luc.json và các file gói (vd GitHub raw, máy chủ của studio).
Trong nguồn có muc_luc.json (tạo bằng cong_cu/xuat_muc_luc.py):
  {"ten_nguon": "...", "goi": [{"tep": "xu_huong_2026.json", "phien_ban": "2", "sha256": "...", "mo_ta": "..."}]}
Thư mục không có muc_luc.json thì đọc thẳng mọi *.json.

An toàn: gói chỉ là DỮ LIỆU (không chạy mã); chỉ nhận các thông số màu & sáng có thật trong phần mềm, giá trị bị
kẹp trong giới hạn thanh trượt; sai mã sha256 / quá lớn / sai cấu trúc thì bỏ qua và ghi lỗi. Gói cũ khi bị thay
hoặc gỡ được cất vào _cu/ (không xoá hẳn). Chỉ kết nối mạng tới đúng địa chỉ người dùng đã nhập.
"""
import hashlib
import json
import os
import re
import shutil
import time
import urllib.parse
import urllib.request

import loi_chinh_anh as ca
import lop_chinh as lc

CO_TOI_DA = 512 * 1024
SO_MAU_TOI_DA = 100
_TEN_TEP = re.compile(r"^[A-Za-z0-9_\-]{1,60}\.json$")
_ID = re.compile(r"^[A-Za-z0-9_\-]{1,40}$")
# không nhận: bảng màu học (file .cube), chế độ tự động kiểu cũ, các mục học từ ảnh mẫu (gắn với 1 ảnh cụ thể)
_KHONG_NHAN = {"lut", "che_do", "hoc_muc", "hoc_can_sang", "hoc_L_goc", "hoc_d1", "hoc_d2", "hoc_d3", "hoc_d4",
               "hoc_bu_goc", "duong_cong"}


def khoa_duoc_phep():
    """Các thông số một gói mẫu được phép đặt: mọi thông số số của thẻ Màu sắc (trừ phần học từ ảnh mẫu)."""
    ks = set()
    for nhom, ds in lc.khoa_nhom().items():
        if nhom.startswith("Màu sắc|"):
            ks.update(ds)
    return sorted(k for k in ks if k not in _KHONG_NHAN and isinstance(ca.MAC_DINH.get(k), (int, float)))


def _kep(k, v):
    if k.startswith("lv_"):
        return float(min(255, max(0, v)))
    lo, hi = lc._gioi_han(k)
    if k.startswith("cg_") and k.endswith("_h"):
        lo, hi = 0, 360                                            # cg_*_h là góc màu
    return float(min(hi, max(lo, v)))


def phien_ban_so(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or "0"))[:4]) or (0,)


def lam_sach_goi(d):
    """Gói đọc từ nguồn -> (gói sạch, danh sách cảnh báo). Gói sạch None nếu không dùng được."""
    if not isinstance(d, dict) or not isinstance(d.get("mau"), list):
        return None, ["không đúng cấu trúc gói (thiếu danh sách 'mau')"]
    cho = set(khoa_duoc_phep())
    canh, mau = [], []
    for m in d["mau"][:SO_MAU_TOI_DA]:
        if not isinstance(m, dict) or not _ID.match(str(m.get("id", ""))) or not isinstance(m.get("ts"), dict):
            canh.append(f"bỏ mẫu sai cấu trúc: {str(m)[:40]}")
            continue
        ts = {}
        for k, v in m["ts"].items():
            if k in cho and isinstance(v, (int, float)) and not isinstance(v, bool) and v == v:
                ts[k] = _kep(k, float(v))
            else:
                canh.append(f"{m['id']}: bỏ thông số '{k}'")
        if ts:
            mau.append({"id": str(m["id"]), "ten": str(m.get("ten") or m["id"])[:60],
                        "nhom": str(m.get("nhom") or "")[:40], "mo_ta": str(m.get("mo_ta") or "")[:200], "ts": ts})
    if not mau:
        return None, canh + ["gói không có mẫu dùng được"]
    return {"goi": str(d.get("goi") or "Gói mẫu")[:80], "phien_ban": str(d.get("phien_ban") or "1")[:20],
            "nguon": str(d.get("nguon") or "")[:120], "ghi_chu": str(d.get("ghi_chu") or "")[:400], "mau": mau}, canh


# ===================== đọc nguồn =====================
def _url_hop_le(u):
    p = urllib.parse.urlparse(u)
    return p.scheme == "https" or (p.scheme == "http" and p.hostname in ("127.0.0.1", "localhost"))


def _doc(nguon, ten):
    """Đọc 1 file từ nguồn -> bytes (giới hạn cỡ)."""
    if nguon.get("loai") == "url":
        goc = nguon["duong"].rstrip("/") + "/"
        u = urllib.parse.urljoin(goc, urllib.parse.quote(ten))
        if not _url_hop_le(u):
            raise ValueError("chỉ nhận địa chỉ https://")
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "LoopRetouch"}), timeout=15) as r:
            b = r.read(CO_TOI_DA + 1)
    else:
        f = os.path.join(nguon["duong"], ten)
        if os.path.getsize(f) > CO_TOI_DA:
            raise ValueError("file quá lớn")
        with open(f, "rb") as fh:
            b = fh.read(CO_TOI_DA + 1)
    if len(b) > CO_TOI_DA:
        raise ValueError("file quá lớn")
    return b


def muc_luc(nguon):
    """Danh sách gói của nguồn: [{tep, phien_ban, sha256?, mo_ta?}], tên nguồn."""
    if nguon.get("loai") not in ("thu_muc", "url") or not nguon.get("duong"):
        raise ValueError("Chưa đặt nguồn cập nhật")
    if nguon["loai"] == "url" and not _url_hop_le(nguon["duong"]):
        raise ValueError("Địa chỉ nguồn phải bắt đầu bằng https://")
    if nguon["loai"] == "thu_muc" and not os.path.isdir(nguon["duong"]):
        raise ValueError("Không thấy thư mục nguồn (ổ chưa cắm / chưa đồng bộ?)")
    try:
        d = json.loads(_doc(nguon, "muc_luc.json").decode("utf-8"))
    except FileNotFoundError:
        d = None
    except Exception as e:
        if nguon["loai"] == "url":
            raise ValueError(f"Không đọc được muc_luc.json: {e}")
        d = None
    if isinstance(d, dict) and isinstance(d.get("goi"), list):
        ds = [g for g in d["goi"] if isinstance(g, dict) and _TEN_TEP.match(str(g.get("tep", "")))]
        return ds, str(d.get("ten_nguon") or "")
    ds = []                                   # thư mục không có mục lục: đọc thẳng các file .json
    for ten in sorted(os.listdir(nguon["duong"])):
        if _TEN_TEP.match(ten) and ten != "muc_luc.json":
            ds.append({"tep": ten})
    return ds, ""


def goi_da_cai(thu_muc):
    """{tên file: gói đã cài} trong thư mục gói tải về."""
    kq = {}
    if os.path.isdir(thu_muc):
        for ten in sorted(os.listdir(thu_muc)):
            if _TEN_TEP.match(ten):
                try:
                    with open(os.path.join(thu_muc, ten), encoding="utf-8") as fh:
                        g, _ = lam_sach_goi(json.load(fh))
                except (OSError, ValueError):
                    g = None
                if g:
                    kq[ten] = g
    return kq


def _cat_cu(thu_muc, ten, phien_ban):
    f = os.path.join(thu_muc, ten)
    if os.path.exists(f):
        cu = os.path.join(thu_muc, "_cu")
        os.makedirs(cu, exist_ok=True)
        shutil.move(f, os.path.join(cu, f"{ten[:-5]}.v{phien_ban}.{time.strftime('%Y%m%d-%H%M%S')}.json"))


def cap_nhat(nguon, thu_muc, phien_ban_co_san=None):
    """Kiểm tra nguồn, cài gói mới / mới hơn vào thu_muc. Trả về báo cáo.
    phien_ban_co_san: {tên file: phiên bản} của gói kèm phần mềm (không tải lại gói không mới hơn)."""
    bc = {"luc": time.strftime("%Y-%m-%d %H:%M:%S"), "them": [], "sua": [], "giu": [], "loi": [], "canh_bao": []}
    ds, bc["ten_nguon"] = muc_luc(nguon)
    co = goi_da_cai(thu_muc)
    for g in ds:
        ten = g["tep"]
        dang = co.get(ten)
        ban_dang = dang["phien_ban"] if dang else (phien_ban_co_san or {}).get(ten)
        if ban_dang is not None and g.get("phien_ban") and phien_ban_so(g["phien_ban"]) <= phien_ban_so(ban_dang):
            bc["giu"].append(ten)
            continue
        try:
            b = _doc(nguon, ten)
            if g.get("sha256") and hashlib.sha256(b).hexdigest() != str(g["sha256"]).lower():
                raise ValueError("sai mã kiểm tra sha256 (file bị đổi / tải hỏng)")
            sach, canh = lam_sach_goi(json.loads(b.decode("utf-8")))
            if sach is None:
                raise ValueError("; ".join(canh[-3:]))
        except Exception as e:
            bc["loi"].append(f"{ten}: {e}")
            continue
        if ban_dang is not None and phien_ban_so(sach["phien_ban"]) <= phien_ban_so(ban_dang):
            bc["giu"].append(ten)
            continue
        os.makedirs(thu_muc, exist_ok=True)
        if dang:
            _cat_cu(thu_muc, ten, dang["phien_ban"])
        sach["tai_luc"] = bc["luc"]
        with open(os.path.join(thu_muc, ten + ".tmp"), "w", encoding="utf-8") as fh:
            json.dump(sach, fh, ensure_ascii=False, indent=1)
        os.replace(os.path.join(thu_muc, ten + ".tmp"), os.path.join(thu_muc, ten))
        (bc["sua"] if dang or ban_dang else bc["them"]).append(f'{sach["goi"]} v{sach["phien_ban"]} ({len(sach["mau"])} mẫu)')
        bc["canh_bao"] += [f"{ten}: {c}" for c in canh[:5]]
    return bc


def go_goi(thu_muc, ten):
    """Gỡ gói đã tải (cất vào _cu/, không xoá hẳn)."""
    if not _TEN_TEP.match(ten or ""):
        raise ValueError("Tên gói không hợp lệ")
    g = goi_da_cai(thu_muc).get(ten)
    if not g:
        raise ValueError("Không có gói này")
    _cat_cu(thu_muc, ten, g["phien_ban"])
