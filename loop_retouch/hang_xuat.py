#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""hang_xuat.py – [XUA-04] HÀNG CHỜ XUẤT (kiểu Queue của Adobe Media Encoder). Mỗi mục = một dự án + thiết lập xuất.
- Dự án đang học từ Evoto / AI tự chỉnh (hoặc lượt học còn dở): mục CHỜ, xong mới tự xuất. Mục khác sẵn sàng thì làm trước.
- Chế độ "ngam": xong mục nào xuất mục đó. "cho_het": chờ mọi mục sẵn sàng rồi mới xuất một lượt.
- Ghi đĩa sau từng ảnh: Dừng, thoát Loop, mất điện -> mở lại chạy tiếp, không xuất lại ảnh đã xong. Ảnh làm trong thư mục tạm
  rồi mới chuyển sang chỗ thật, nên thư mục khách không bao giờ có ảnh dở.
m: module loop_retouch (truyền vào để khỏi nạp vòng)."""
import os
import shutil
import subprocess
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

KHOA = threading.RLock()
HX = {"ds": [], "chay": False, "che_do": "ngam", "nap": False, "dang_lam": None, "dung": False, "dang_truoc": False, "hut": 0,
      "tu_chay": False}
_M = {}
NHIP = 2.0


def gan(m):
    _M["m"] = m
    _nap()


def _tep():
    return os.path.join(_M["m"].DU_LIEU, "hang_xuat.json")


def _nap():
    if HX["nap"]:
        return
    d = _M["m"].doc_json(_tep()) or {}
    HX["ds"] = [x for x in d.get("ds") or [] if isinstance(x, dict) and x.get("id") and x.get("pid")]
    HX["che_do"] = d.get("che_do") if d.get("che_do") in ("ngam", "cho_het") else "ngam"
    HX["dang_truoc"], HX["hut"] = bool(d.get("chay")), int(d.get("hut") or 0)
    for x in HX["ds"]:
        if x.get("tt") == "dang":                  # lần trước thoát giữa chừng
            x["tt"] = "cho"
            x["do_dang"] = True
    HX["nap"] = True


def _luu():
    with KHOA:
        _M["m"].ghi_json(_tep(), {"ds": HX["ds"], "che_do": HX["che_do"], "chay": bool(HX["chay"] and not HX["dung"]),
                                      "hut": HX["hut"]})


def ban(pid):
    """Vì sao dự án này chưa xuất được ('' = sẵn sàng)."""
    m = _M["m"]
    lme = m.lme
    if m.TDAI.dang and m.TDAI.ma == pid:
        return f"AI tự chỉnh đang chạy {m.TDAI.xong}/{m.TDAI.tong}"
    goc = os.path.join(m.THU_MUC_DU_AN, pid)
    dang = lme.TT.get("dang_chay")
    if dang and os.path.dirname(os.path.abspath(lme._TD_TEP[0] or "/x/y")) == os.path.abspath(goc):
        return "Đang học từ Evoto: " + str(lme.TT.get("buoc") or "")
    for t in ("evoto_tien_do.json", "evoto_tien_do_cd.json"):
        td = lme.doc_tien_do(os.path.join(goc, t)) if os.path.isfile(os.path.join(goc, t)) else None
        if td and td["trang_thai"] != "xong" and td["bao_cao"]["con_lai_hoc"]:
            return f"Lượt học Evoto chưa xong (còn {td['bao_cao']['con_lai_hoc']} ảnh) – Chạy tiếp lượt học, hoặc bấm “Xuất luôn”"
    return ""


def _ban_may():
    """Máy đang bận việc khác (học Evoto, AI, người dùng đang chỉnh): xuất ngầm chỉ 1 ảnh một lúc cho nhẹ máy."""
    m = _M["m"]
    return bool(m.lme.TT.get("dang_chay") or m.lme.LM.get("dang_chay") or m.TDAI.dang or m._BAN["dang"]
                or time.time() - m._BAN["luc"] < 8)


def _ly_do(x):
    m = _M["m"]
    if not x.get("luon"):
        b = ban(x["pid"])
        if b:
            return b
    if not os.path.isdir(x["tc"]["thu_muc"]):
        return "Không thấy nơi xuất (ổ chưa cắm?): " + x["tc"]["thu_muc"]
    if shutil.disk_usage(x["tc"]["thu_muc"]).free < 2e9:
        return "Ổ xuất còn dưới 2 GB – dọn bớt để chạy tiếp"
    return "" if m.doc_json(m.tep_du_an(x["pid"])) else "Dự án đã bị xoá"


def _ds_anh(x):
    m = _M["m"]
    anh = list((m.doc_json(m.tep_du_an(x["pid"])) or {}).get("anh") or [])
    if x.get("pham") == "tat":
        return anh, 0

    def sua(f):
        try:
            return m.da_chinh(m.doc_phien(f, x["pid"]))
        except OSError:
            return True                            # mất file: đưa vào để báo lỗi, không lặng lẽ bỏ
    loc = [f for f in anh if sua(f)]
    return loc, len(anh) - len(loc)


def _xuat_anh(x, f, tam_goc, hoc=None):
    m = _M["m"]
    ph = m.doc_phien(f, x["pid"]) or {}
    ts = ph.get("ts") or {}
    ghi = m.kx.truoc(f, ph, hoc or {})             # [XUA-07] vẫn xuất, điều cần xem lại vào báo cáo
    dich = x["dich"]
    tc = dict(x["tc"], thu_muc=dich)
    con = m.ten_thu_muc_da(tc.pop("thu_muc_con")) if tc.get("thu_muc_con") else ""
    if con:
        dich = os.path.join(dich, con)
    if os.path.abspath(dich) == os.path.abspath(os.path.dirname(f)) and not tc.get("hau_to"):
        tc["hau_to"] = "_loop"
    tam = os.path.join(tam_goc, uuid.uuid4().hex[:12])
    os.makedirs(tam)
    try:
        ra = m.xuat_mot(f, m.ca.doc_tham_so(ts), dict(tc, thu_muc=tam), ghi)
        os.makedirs(dich, exist_ok=True)
        for t in ra:
            ten, duoi = os.path.splitext(os.path.basename(t))
            os.replace(t, m.ten_khong_trung(dich, ten, duoi))
        return ghi
    finally:
        shutil.rmtree(tam, ignore_errors=True)


def _lam(x):
    m = _M["m"]
    X = m.XUAT
    anh, bo = _ds_anh(x)
    xong = set(x.get("da") or [])
    con = [f for f in anh if f not in xong]
    x.update(tong=len(anh), bo=bo, loi=[], xong=len(anh) - len(con), bat_dau=time.strftime("%H:%M %d/%m"), do_dang=False)
    if not anh:
        x.update(tt="loi", loi=["Không có ảnh nào để xuất (chưa ảnh nào được chỉnh)"])
        _luu()
        return
    tam = os.path.join(x["tc"]["thu_muc"], ".loop_dang_xuat_" + x["id"])
    n = max(1, min(m.so_luong_xuat(), max(1, len(con))))
    X.xong, X.tong, X.loi, X.thu_muc, X.huy = 0, len(con), [], x["dich"], False
    X.bat_dau, X.so_luong, X.xong_luc = time.time(), n, []
    X.du_an = [{"ten": x["ten"], "thu_muc": x["dich"], "xong": 0, "tong": len(con), "loi": 0}]
    k, dang = threading.Condition(), [0]
    hoc = m.kx.tien_do_hoc(x["pid"])
    x.setdefault("ghi", {})

    def dung():
        return X.huy or HX["dung"] or x.get("huy")

    def mot(f):
        with k:
            while (dang[0] >= (1 if _ban_may() else n) or m.lme.TT.get("nghen") or X.tam_dung) and not dung():   # [EVO-08] Evoto ì: nhường máy · [XUA-12] tạm dừng
                k.wait(0.5)
            if dung():
                return
            dang[0] += 1
        loi, ghi = None, []
        try:
            ghi = _xuat_anh(x, f, tam, hoc)
        except Exception as e:                     # noqa: BLE001
            loi = f"{os.path.basename(f)}: {e}"
        with KHOA:
            X.xong += 1
            X.xong_luc.append(time.time())
            X.du_an[0]["xong"] += 1
            if loi:
                x["loi"].append(loi)
                X.loi.append(x["ten"] + " / " + loi)
                X.du_an[0]["loi"] += 1
            else:
                x.setdefault("da", []).append(f)
                x["ghi"].pop(os.path.basename(f), None)
                if ghi:
                    x["ghi"][os.path.basename(f)] = ghi
                x["xong"] += 1
                HX["hut"] = 0
            _luu()
        with k:
            dang[0] -= 1
            k.notify_all()

    try:
        os.makedirs(x["dich"], exist_ok=True)
        shutil.rmtree(tam, ignore_errors=True)     # phần dở của lần trước (chỉ thư mục tạm của chính mục này)
        with ThreadPoolExecutor(n, thread_name_prefix="hang_xuat") as ex:
            list(ex.map(mot, con))
    except OSError as e:
        x["loi"].append(str(e))
    finally:
        shutil.rmtree(tam, ignore_errors=True)
        if x["xong"] + len(x["loi"]) < x["tong"]:
            x["tt"] = "cho"                        # bị dừng giữa chừng: chạy tiếp lần sau
            x["do_dang"] = True
        else:
            x["tt"] = "loi" if x["loi"] else "xong"
            x["luc_xong"] = time.strftime("%H:%M %d/%m")
        x["bao_cao"] = m.kx.bao_cao(x["pid"], os.path.basename(x["dich"]), x["tc"]["thu_muc"], anh, x["xong"], x["loi"], x["ghi"])
        _luu()


def _bao(chu):
    try:                                           # thông báo macOS (chữ truyền qua tham số, không ghép vào lệnh)
        subprocess.Popen(["/usr/bin/osascript", "-e", 'on run a\ndisplay notification (item 1 of a) with title "Loop Retouch"\nend run',
                          chu], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def _tho():
    m = _M["m"]
    san = {}
    lam_duoc = 0
    while True:
        with KHOA:
            cho = [x for x in HX["ds"] if x["tt"] == "cho"]
            if HX["dung"] or not cho:
                HX["chay"] = False
                HX["tho"] = False
                het = not HX["dung"]
                HX["dung"] = False
                _luu()
                break
        for x in cho:
            x["ly_do"] = _ly_do(x)
            san[x["id"]] = 0 if x["ly_do"] else san.get(x["id"], 0) + 1     # sẵn sàng 2 nhịp liền mới làm
        s = [x for x in cho if san.get(x["id"], 0) >= 2]
        if HX["che_do"] == "cho_het" and len(s) < len(cho):
            for x in s:
                x["ly_do"] = "Sẵn sàng – chờ các dự án khác xong"
            s = []
        x = None
        if s:
            with m.XUAT.khoa:
                if not m.XUAT.dang:
                    m.XUAT.dang = True
                    x = s[0]
        if x is None:
            if s:
                s[0]["ly_do"] = "Chờ lượt xuất khác xong"
            time.sleep(NHIP)
            continue
        try:
            with KHOA:
                x.update(tt="dang", ly_do="", huy=False)
                HX["dang_lam"] = x["id"]
                _luu()
            _lam(x)
            lam_duoc += 1
            if m.XUAT.huy:                         # nút Huỷ trên thanh tiến độ = Dừng hàng chờ
                HX["dung"] = True
        except Exception as e:                     # noqa: BLE001
            x.update(tt="loi", loi=(x.get("loi") or []) + [str(e)])
            _luu()
        finally:
            HX["dang_lam"] = None
            m.XUAT.dang = False
            if x.get("huy"):
                with KHOA:
                    HX["ds"] = [y for y in HX["ds"] if y is not x]
                    _luu()
    if het and lam_duoc:
        loi = sum(1 for x in HX["ds"] if x["tt"] == "loi")
        _bao("Hàng chờ xuất đã xong" + (f" · {loi} dự án có lỗi, mở hàng chờ để xem" if loi else ""))


def chay():
    with KHOA:
        if HX.get("tho"):
            HX["dung"] = False
            _luu()
            return
        HX.update(chay=True, dung=False, tho=True)
        _luu()
    threading.Thread(target=_tho, daemon=True, name="hang_xuat").start()


def tu_chay_tiep(tre=8.0):
    """[XUA-05] Mở Loop: lần trước tắt lúc hàng chờ ĐANG CHẠY thì tự chạy tiếp (bạn đã bấm Dừng thì không). Mở lại 3 lần liền
    mà không xong thêm ảnh nào (xuất làm Loop tắt?) thì thôi, để bạn tự bấm."""
    if not HX["dang_truoc"] or not any(x["tt"] == "cho" for x in HX["ds"]):
        return False
    HX["dang_truoc"] = False
    if HX["hut"] >= 3:
        HX["hut"] = 0
        _luu()
        return False
    HX["hut"] += 1
    HX["tu_chay"] = True

    def bat():
        if HX["tu_chay"]:
            HX["tu_chay"] = False
            chay()
    chay_ = threading.Timer(tre, bat)
    chay_.daemon = True
    with KHOA:                                     # ghi "đang chạy" ngay: tắt lần nữa trong lúc chờ vẫn nhớ
        HX["chay"] = True
        _luu()
        HX["chay"] = False
    chay_.start()
    return True


def them(d):
    m = _M["m"]
    tc = {k: v for k, v in dict(d.get("tuy_chon") or {}).items()}
    goc = str(tc.get("thu_muc") or "").strip()
    if not goc:
        return {"ok": False, "loi": "Chưa chọn thư mục xuất"}
    goc = tc["thu_muc"] = os.path.abspath(os.path.expanduser(goc))
    pham = "tat" if d.get("pham") == "tat" else "da"
    try:
        os.makedirs(goc, exist_ok=True)
    except OSError as e:
        return {"ok": False, "loi": f"Không dùng được thư mục xuất: {e}"}
    them_, trung = 0, []
    with KHOA:
        for pid in dict.fromkeys(d.get("ids") or []):
            da = m.doc_json(m.tep_du_an(pid))
            if not da:
                continue
            if any(x["pid"] == pid and x["tc"] == tc and x["tt"] in ("cho", "dang") for x in HX["ds"]):
                trung.append(da["ten"])
                continue
            ten = co_so = m.ten_thu_muc_da(da["ten"])
            chiem = {x["dich"].casefold() for x in HX["ds"] if x["pid"] != pid}
            k = 2
            while os.path.join(goc, ten).casefold() in chiem:      # dự án khác trùng tên: không trộn ảnh
                ten, k = f"{co_so} ({k})", k + 1
            HX["ds"].append({"id": uuid.uuid4().hex[:10], "pid": pid, "ten": da["ten"], "tc": tc, "pham": pham, "tt": "cho",
                             "dich": os.path.join(goc, ten), "xong": 0, "tong": len(da.get("anh") or []), "loi": [], "da": [],
                             "ly_do": ""})
            them_ += 1
        _luu()
    m.luu_cau_hinh(xuat_nhieu=dict(tc, pham=pham))
    if them_ and d.get("chay", True):
        chay()
    return dict(trang_thai(), them=them_, trung=trung)


def trang_thai():
    m = _M["m"]
    with KHOA:
        ds = []
        for x in HX["ds"]:
            y = {k: v for k, v in x.items() if k not in ("da", "tc", "loi", "ghi")}
            y.update(loi=(x.get("loi") or [])[:30], so_loi=len(x.get("loi") or []), so_ghi=len(x.get("ghi") or {}),
                     ghi=[f"{k}: {'; '.join(v)}" for k, v in sorted((x.get("ghi") or {}).items())][:60], mo_ta=m.mo_ta_xuat(x["tc"]))
            if x["tt"] == "cho" and not HX["chay"]:
                y["ly_do"] = _ly_do(x)
            ds.append(y)
        return {"ok": True, "ds": ds, "chay": HX["chay"], "che_do": HX["che_do"], "dang_dung": HX["dung"], "tu_chay": HX["tu_chay"], "tam_dung": m.XUAT.tam_dung,
                "tien_do": m.tien_do_xuat() if HX["dang_lam"] else None, "nhe": bool(HX["dang_lam"]) and _ban_may()}


def xu_ly(lenh, d):
    if lenh == "them":
        return them(d)
    with KHOA:
        x = next((y for y in HX["ds"] if y["id"] == d.get("id")), None)
        if lenh == "chay":
            chay()
        elif lenh == "dung":
            HX["tu_chay"] = False
            if HX["chay"]:
                HX["dung"] = True
        elif lenh == "che_do" and d.get("che_do") in ("ngam", "cho_het"):
            HX["che_do"] = d["che_do"]
        elif lenh == "don":
            HX["ds"] = [y for y in HX["ds"] if y["tt"] != "xong"]
        elif x is None and lenh != "tt":
            return {"ok": False, "loi": "Mục không còn trong hàng chờ"}
        elif lenh == "xoa":
            if x["tt"] == "dang":
                x["huy"] = True                    # ảnh đang làm dở xong thì gỡ
            else:
                HX["ds"].remove(x)
        elif lenh == "luon":
            x["luon"] = True
        elif lenh == "thu_lai" and x["tt"] in ("loi", "xong"):
            x.update(tt="cho", loi=[])
            chay()
        elif lenh in ("len", "xuong"):
            i = HX["ds"].index(x)
            j = i + (1 if lenh == "xuong" else -1)
            if 0 <= j < len(HX["ds"]):
                HX["ds"][i], HX["ds"][j] = HX["ds"][j], HX["ds"][i]
        if lenh != "tt":
            _luu()
    return trang_thai()
