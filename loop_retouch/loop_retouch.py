#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
loop_retouch.py – Loop Retouch: giao diện chỉnh ảnh kiểu Evoto cho phần mềm chỉnh ảnh của Loop.

Phần mềm ĐỘC LẬP. Lõi xử lý ảnh (loi_chinh_anh.py) là bản sao từ phần mềm chỉnh ảnh cũ để học tính năng; mọi
dữ liệu, cài sẵn, mô hình nằm trong thư mục này và ~/Library/Application Support/LoopRetouch.
File này thêm:
  - giao diện mới (loop_retouch_ui.html) dùng lại JavaScript chức năng của lõi;
  - làm việc theo THƯ MỤC: dải ảnh, ảnh thu nhỏ, mở ảnh từ đĩa (không phải tải lên);
  - phiên chỉnh của từng ảnh (tự lưu, đánh dấu đã chỉnh), Đồng bộ thiết lập cho ảnh đã chọn;
  - xuất cả bộ chạy nền (TIFF in + JPEG khách như nút Xuất cũ).

Chạy:  python3 loop_retouch.py   -> trình duyệt mở http://localhost:8765
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import cv2
import numpy as np

THU_MUC_GOC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THU_MUC_GOC)
import loi_chinh_anh as ca  # noqa: E402

TT = ca.TT
CONG = ca.CONG

# ===================== Học phong cách từ nhiều ảnh mẫu (engine Loop AI Style Learning) =====================
THU_MUC_STYLE = os.environ.get("LOOP_STYLE_CODE", os.path.dirname(THU_MUC_GOC))   # package loop_style ở thư mục cha
_LS = {"lib": None, "loi": ""}


def thu_vien_phong_cach():
    """StyleLibrary dùng chung dữ liệu với ứng dụng AI Style Learning (~/Library/Application Support/LoopStyleLearning)."""
    if _LS["lib"] is None and not _LS["loi"]:
        try:
            if THU_MUC_STYLE not in sys.path:
                sys.path.insert(0, THU_MUC_STYLE)
            from loop_style.engine import StyleTransferEngine
            from loop_style.library import StyleLibrary
            _LS["lib"], _LS["eng"] = StyleLibrary(), StyleTransferEngine()
        except Exception as e:  # thiếu engine -> phần mềm vẫn chạy, chỉ tắt mục này
            _LS["loi"] = f"Không nạp được engine học phong cách: {e}"
    return _LS["lib"]


# Thông số mới (mặc định TẮT): thêm vào MAC_DINH trong bộ nhớ để doc_tham_so giữ lại. Cài sẵn không có các khoá
# này -> kết quả y hệt lõi gốc.
ca.MAC_DINH.setdefault("ls_phong_cach", "")
ca.MAC_DINH.setdefault("ls_muc", 80)
for _tab in ca.GIAO_DIEN:
    if _tab["tab"] == "Học màu" and not any(sec.get("id") == "ls" for sec in _tab["sections"]):
        _tab["sections"].insert(0, {"id": "ls", "title": "Học phong cách từ nhiều ảnh mẫu", "items": [{"t": "phong_cach"}]})
        _tab["sections"][1]["title"] = "Học từ cặp ảnh (gốc + đã chỉnh cùng tấm)"


def ap_phong_cach(bgr, pid, muc):
    lib = thu_vien_phong_cach()
    if lib is None:
        return bgr
    prof = lib.get(pid)
    eng = _LS["eng"]
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    prep = eng.prepare(rgb)
    plan = eng.plan(prep, prof)
    out = eng.render(rgb, plan, prep, muc)
    return cv2.cvtColor((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGB2BGR)


_chinh_goc = ca.chinh


def chinh_mo_rong(img, mats, p, goc_nghieng=0.0, tra_tom_tat=False):
    """ca.chinh + bước phong cách đã học (chỉ khi người dùng chọn hồ sơ)."""
    r = _chinh_goc(img, mats, p, goc_nghieng, tra_tom_tat)
    pid, muc = p.get("ls_phong_cach") or "", float(p.get("ls_muc") or 0)
    if not pid or muc <= 0:
        return r
    out, tom = r if tra_tom_tat else (r, None)
    try:
        out = ap_phong_cach(out, pid, muc / 100.0)
    except Exception as e:
        tom = ((tom or "") + f" | Lỗi phong cách: {e}").strip(" |")
    return (out, tom) if tra_tom_tat else out


ca.chinh = chinh_mo_rong      # các nút Xem / Xuất của lõi gọi tên 'chinh' trong module -> dùng bản mở rộng
DU_LIEU = os.environ.get("LOOP_RETOUCH_DU_LIEU") or os.path.join(os.path.expanduser("~"), "Library", "Application Support", "LoopRetouch")
THU_MUC_PHIEN = os.path.join(DU_LIEU, "phien")
THU_MUC_ANH_NHO = os.path.join(DU_LIEU, "anh_nho")
TEP_CAU_HINH = os.path.join(DU_LIEU, "cau_hinh.json")
DUOI_ANH = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".rw2", ".cr2", ".cr3", ".nef", ".arw", ".dng", ".raf", ".orf"}
CANH_ANH_NHO = 320


# ===================== thư mục & ảnh =====================
class BO:
    """Bộ ảnh đang làm việc (một thư mục)."""
    thu_muc = ""
    tep: list = []
    dang_mo = -1
    khoa = threading.Lock()


def doc_cau_hinh():
    try:
        with open(TEP_CAU_HINH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def luu_cau_hinh(**kw):
    os.makedirs(DU_LIEU, exist_ok=True)
    d = doc_cau_hinh()
    d.update(kw)
    with open(TEP_CAU_HINH, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1)


def mo_thu_muc(duong):
    if not duong or not os.path.isdir(duong):
        raise ValueError("Không tìm thấy thư mục: " + str(duong))
    ds = sorted(f for f in os.listdir(duong)
                if not f.startswith(".") and not f.startswith("._") and os.path.splitext(f)[1].lower() in DUOI_ANH)
    # Chụp RAW + JPG cùng tên: chỉ hiện 1 tấm (ưu tiên JPG – mở nhanh; RAW vẫn dùng được khi mở riêng)
    theo_ten = {}
    for f in ds:
        goc, duoi = os.path.splitext(f)
        if goc in theo_ten and duoi.lower() not in (".jpg", ".jpeg"):
            continue
        theo_ten[goc] = f
    with BO.khoa:
        BO.thu_muc = duong
        BO.tep = [os.path.join(duong, f) for f in sorted(theo_ten.values())]
        BO.dang_mo = -1
    luu_cau_hinh(thu_muc=duong)
    return BO.tep


def khoa_anh(duong):
    st = os.stat(duong)
    return hashlib.sha1(f"{os.path.abspath(duong)}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:20]


def doc_anh(duong):
    with open(duong, "rb") as fh:
        img = ca.doc_anh_bytes(fh.read(), os.path.basename(duong))
    if img is None:
        raise ValueError("Không đọc được ảnh " + os.path.basename(duong))
    return img


def anh_nho(duong):
    os.makedirs(THU_MUC_ANH_NHO, exist_ok=True)
    tep = os.path.join(THU_MUC_ANH_NHO, khoa_anh(duong) + ".jpg")
    if not os.path.exists(tep):
        img = ca.thu_nho(doc_anh(duong), CANH_ANH_NHO)
        cv2.imwrite(tep, img, [cv2.IMWRITE_JPEG_QUALITY, 82])
    with open(tep, "rb") as fh:
        return fh.read()


# ===================== phiên chỉnh từng ảnh =====================
def tep_phien(duong):
    return os.path.join(THU_MUC_PHIEN, khoa_anh(duong) + ".json")


def doc_phien(duong):
    try:
        with open(tep_phien(duong), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def luu_phien(duong, ts, cs=None):
    os.makedirs(THU_MUC_PHIEN, exist_ok=True)
    d = {"duong": os.path.abspath(duong), "ts": ts, "cs": cs, "luc": time.strftime("%Y-%m-%d %H:%M:%S")}
    tam = tep_phien(duong) + ".tmp"
    with open(tam, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False)
    os.replace(tam, tep_phien(duong))


def da_chinh(ph):
    """Phiên có thông số khác mặc định không."""
    if not ph or not isinstance(ph.get("ts"), dict):
        return False
    p = ca.doc_tham_so(ph["ts"])
    return any(p[k] != ca.MAC_DINH[k] for k in ca.MAC_DINH if k != "nhom") or bool(p.get("nhom"))


# ===================== mở ảnh (giống /mo của chinh_anh, nhưng đọc từ đĩa) =====================
def phan_tich(img):
    tim = ca.thu_nho(img, ca.CANH_DAI_TIM_MAT)
    mats = ca.nhan_dien_vai(tim, ca.tim_mat(tim, ca.THU_MUC_GOC), ca.THU_MUC_GOC)
    mats = ca.phan_vung_nguoi(tim, mats, ca.THU_MUC_GOC)
    mats = ca.phan_vung_than(tim, mats, ca.THU_MUC_GOC)
    return ca.doi_ty_le(mats, max(img.shape[:2]) / max(tim.shape[:2])), ca.do_nghieng(img)


def mo_anh(i):
    with BO.khoa:
        if not (0 <= i < len(BO.tep)):
            raise ValueError("Ảnh không tồn tại")
        duong = BO.tep[i]
    img = doc_anh(duong)
    mats, nghieng = phan_tich(img)
    with TT.khoa:
        TT.ten = os.path.splitext(os.path.basename(duong))[0]
        TT.goc = img
        TT.xem = ca.thu_nho(img, ca.CANH_DAI_XEM)
        TT.anh_in = ca.thu_nho(img, ca.CANH_DAI_IN)
        TT.mats = mats
        TT.nghieng = nghieng
    BO.dang_mo = i
    h, w = img.shape[:2]
    return {"ok": True, "i": i, "ten": os.path.basename(duong), "rong": w, "cao": h, "so_mat": len(TT.mats),
            "co_diem": any(f["lm"] is not None for f in TT.mats),
            "loi_mp": ca._LM.get("loi", "") or ca._LM.get("ghi", ""), "python": sys.executable,
            "goi_y_xoay": round(-TT.nghieng, 1), "mat": ca.thong_tin_mat(), "dang_ky": ca.dem_dang_ky(),
            "loi_nhan": ca._NHAN.get("loi", ""), "co_phan_vung": any(f.get("seg") is not None for f in TT.mats),
            "loi_phan_vung": ca._SEG.get("loi", ""), "phien": doc_phien(duong)}


# ===================== xuất cả bộ (chạy nền) =====================
class XUAT:
    dang = False
    xong = 0
    tong = 0
    loi: list = []
    ket_qua: list = []
    thu_muc = ""


def xuat_mot(duong, p):
    img = doc_anh(duong)
    mats, nghieng = phan_tich(img)
    anh_in = ca.thu_nho(img, ca.CANH_DAI_IN)
    s_in = max(anh_in.shape[:2]) / max(img.shape[:2])
    out = ca.chinh(anh_in.copy(), ca.doi_ty_le(mats, s_in), p, nghieng)
    lon = ca.chinh(img.copy(), ca.doi_ty_le(mats, 1.0), p, nghieng)
    os.makedirs(ca.THU_MUC_XUAT, exist_ok=True)
    ten = os.path.join(ca.THU_MUC_XUAT, os.path.splitext(os.path.basename(duong))[0])
    with open(ten + "_IN.tif", "wb") as fh:
        fh.write(ca.tiff_in_bytes(out))
    with open(ten + "_KHACH.jpg", "wb") as fh:
        fh.write(ca.jpg_khach_bytes(lon))
    return ten


def xuat_bo(ds_i, ts_chung=None):
    with BO.khoa:
        ds = [BO.tep[i] for i in ds_i if 0 <= i < len(BO.tep)]
    XUAT.dang, XUAT.xong, XUAT.tong, XUAT.loi, XUAT.ket_qua = True, 0, len(ds), [], []
    XUAT.thu_muc = ca.THU_MUC_XUAT
    for duong in ds:
        try:
            ph = doc_phien(duong)
            ts = ts_chung if ts_chung is not None else (ph or {}).get("ts") or {}
            with TT.khoa:      # dùng chung mô hình với phần xem trước -> lần lượt, không chạy song song
                XUAT.ket_qua.append(xuat_mot(duong, ca.doc_tham_so(ts)))
        except Exception as e:
            XUAT.loi.append(f"{os.path.basename(duong)}: {e}")
        XUAT.xong += 1
    XUAT.dang = False


def chon_thu_muc_mac():
    """Hộp thoại chọn thư mục của macOS (máy chủ chạy trên chính máy này)."""
    r = subprocess.run(["osascript", "-e", 'POSIX path of (choose folder with prompt "Chọn thư mục ảnh")'],
                       capture_output=True, text=True, timeout=600)
    return r.stdout.strip() if r.returncode == 0 else ""


# ===================== giao diện =====================
def trang():
    """Trang mới = khung Loop Retouch + toàn bộ JavaScript chức năng lấy từ chinh_anh.TRANG (luôn đồng bộ bản mới)."""
    js = re.search(r"<script>(.*)</script>", ca.TRANG, re.S)
    css = re.search(r"<style>(.*?)</style>", ca.TRANG, re.S)
    with open(os.path.join(THU_MUC_GOC, "loop_retouch_ui.html"), encoding="utf-8") as fh:
        khung = fh.read()
    return (khung.replace("/*__CSS_CU__*/", css.group(1) if css else "")
            .replace("/*__JS_CU__*/", js.group(1) if js else ""))


class XuLy(ca.XuLy):
    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == "/":
                return self.gui(200, trang().encode("utf-8"), "text/html; charset=utf-8")
            if u.path == "/bo_anh":
                with BO.khoa:
                    tep = list(BO.tep)
                ds = [{"i": i, "ten": os.path.basename(f), "duoi": os.path.splitext(f)[1][1:].upper(),
                       "da_chinh": da_chinh(doc_phien(f))} for i, f in enumerate(tep)]
                return self.gui_json({"thu_muc": BO.thu_muc, "ds": ds, "dang_mo": BO.dang_mo,
                                      "thu_muc_cu": doc_cau_hinh().get("thu_muc", "")})
            if u.path == "/anh_nho":
                i = int(q.get("i", ["-1"])[0])
                with BO.khoa:
                    duong = BO.tep[i] if 0 <= i < len(BO.tep) else None
                if duong is None:
                    return self.gui(404, b"", "text/plain")
                return self.gui(200, anh_nho(duong), "image/jpeg")
            if u.path == "/chon_thu_muc":
                d = chon_thu_muc_mac()
                if not d:
                    return self.gui_json({"ok": False})
                return self.gui_json({"ok": True, "so_anh": len(mo_thu_muc(d)), "thu_muc": d})
            if u.path == "/ls/ho_so":
                lib = thu_vien_phong_cach()
                if lib is None:
                    return self.gui_json({"ok": False, "loi": _LS["loi"], "ds": []})
                ds = []
                for h in lib.list_profiles():
                    pr = lib.get(h["id"])
                    ds.append({"id": pr.id, "ten": pr.name, "so_anh": len(pr.samples), "dung": len(pr.usable_samples()),
                               "trang_thai": pr.status, "tin_cay": (pr.confidence or {}).get("level"),
                               "canh_bao": pr.warnings, "cap_nhat": pr.updated_at})
                return self.gui_json({"ok": True, "ds": ds})
            if u.path == "/tien_do":
                return self.gui_json({"dang": XUAT.dang, "xong": XUAT.xong, "tong": XUAT.tong, "loi": XUAT.loi,
                                      "thu_muc": XUAT.thu_muc})
        except Exception as e:
            return self.gui_json({"ok": False, "loi": str(e)}, 500)
        return super().do_GET()

    def do_POST(self):
        try:
            if self.path == "/mo_thu_muc":
                d = json.loads(self.doc_than() or b"{}")
                return self.gui_json({"ok": True, "so_anh": len(mo_thu_muc(d.get("thu_muc", "")))})
            if self.path == "/mo_i":
                d = json.loads(self.doc_than() or b"{}")
                return self.gui_json(mo_anh(int(d.get("i", -1))))
            if self.path == "/phien":
                d = json.loads(self.doc_than() or b"{}")
                i = int(d.get("i", -1))
                with BO.khoa:
                    duong = BO.tep[i] if 0 <= i < len(BO.tep) else None
                if duong:
                    luu_phien(duong, d.get("ts") or {}, d.get("cs"))
                return self.gui_json({"ok": bool(duong)})
            if self.path == "/dong_bo":
                d = json.loads(self.doc_than() or b"{}")
                with BO.khoa:
                    ds = [BO.tep[i] for i in d.get("ds", []) if 0 <= i < len(BO.tep)]
                for f in ds:
                    luu_phien(f, d.get("ts") or {}, d.get("cs"))
                return self.gui_json({"ok": True, "so_anh": len(ds)})
            if self.path.startswith("/ls/"):
                lib = thu_vien_phong_cach()
                if lib is None:
                    return self.gui_json({"ok": False, "loi": _LS["loi"]})
                d = json.loads(self.doc_than() or b"{}")
                if self.path == "/ls/tao":
                    pr = lib.create_profile(d.get("ten", ""))
                    return self.gui_json({"ok": True, "id": pr.id})
                if self.path == "/ls/them_anh":
                    if d.get("thu_muc"):
                        tm = chon_thu_muc_mac()
                        if not tm:
                            return self.gui_json({"ok": False, "loi": "Chưa chọn thư mục"})
                        ds = [tm]
                    else:
                        with BO.khoa:
                            ds = [BO.tep[i] for i in d.get("ds", []) if 0 <= i < len(BO.tep)]
                    bc = lib.add_samples(d["id"], ds)
                    return self.gui_json({"ok": True, "them": len(bc["added"]), "trung": len(bc["duplicates"]),
                                          "loi": bc["errors"][:5]})
                if self.path == "/ls/phan_tich":
                    pr = lib.analyze_profile(d["id"], force=bool(d.get("lai")))
                    return self.gui_json({"ok": True, "trang_thai": pr.status, "tin_cay": (pr.confidence or {}).get("level"),
                                          "canh_bao": pr.warnings})
                if self.path == "/ls/xoa":
                    lib.delete_profile(d["id"])
                    return self.gui_json({"ok": True})
            if self.path == "/xuat_bo":
                if XUAT.dang:
                    return self.gui_json({"ok": False, "loi": "Đang xuất bộ khác"})
                d = json.loads(self.doc_than() or b"{}")
                threading.Thread(target=xuat_bo, args=(d.get("ds", []), d.get("ts")), daemon=True).start()
                return self.gui_json({"ok": True})
        except Exception as e:
            return self.gui_json({"ok": False, "loi": str(e)}, 500)
        return super().do_POST()


def main():
    cong = int(os.environ.get("LOOP_RETOUCH_CONG", CONG))
    url = f"http://localhost:{cong}"
    cu = doc_cau_hinh().get("thu_muc")
    if cu and os.path.isdir(cu):
        try:
            mo_thu_muc(cu)
        except Exception:
            pass
    try:
        may = ThreadingHTTPServer(("127.0.0.1", cong), XuLy)
    except OSError:
        print("Phần mềm đã đang chạy - mở lại trình duyệt.")
        webbrowser.open(url)
        return 0
    print(f"Loop Retouch đang chạy: {url}  (đóng cửa sổ này để tắt)")
    if "--khong-mo" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        may.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
