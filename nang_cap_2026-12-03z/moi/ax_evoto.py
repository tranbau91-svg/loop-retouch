#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ax_evoto.py – ĐỌC GIAO DIỆN EVOTO qua Trợ năng (Accessibility) của macOS: tên nhãn, giá trị thanh trượt, công tắc.

Dùng pyobjc lõi (objc.loadBundleFunctions) – không cần gói pyobjc-framework-ApplicationServices. Chỉ ĐỌC, không bấm.
Cần quyền Trợ năng cho Loop Retouch (cùng quyền dùng để gửi phím vào Evoto).
"""
import mac_bo_nho as mbn
import objc
from Foundation import NSBundle

_AX = {}


def _nap():
    if _AX:
        return _AX
    b = NSBundle.bundleWithPath_("/System/Library/Frameworks/ApplicationServices.framework")
    g = {}
    objc.loadBundleFunctions(b, g, [
        ("AXUIElementCreateApplication", b"@i"),
        ("AXUIElementCopyAttributeValue", b"i@@o^@"),
        ("AXUIElementCopyAttributeNames", b"i@o^@"),
        ("AXValueGetValue", b"Z@Io^{CGPoint=dd}"),
    ])
    _AX.update(g)
    return _AX


def _thuoc_tinh(el, ten):
    ax = _nap()
    try:
        loi, v = ax["AXUIElementCopyAttributeValue"](el, ten, None)
    except Exception:                                      # noqa: BLE001
        return None, -1
    return (v if loi == 0 else None), loi


def _vi_tri(el):
    v, loi = _thuoc_tinh(el, "AXPosition")
    if v is None:
        return None
    try:
        ok, p = _nap()["AXValueGetValue"](v, 1, None)          # kAXValueCGPointType = 1
        return (round(p.x), round(p.y)) if ok else None
    except Exception:                                      # noqa: BLE001
        return None


def _kich_thuoc(el):
    v, loi = _thuoc_tinh(el, "AXSize")
    if v is None:
        return None
    try:
        g = {}
        objc.loadBundleFunctions(NSBundle.bundleWithPath_("/System/Library/Frameworks/ApplicationServices.framework"),
                                 g, [("AXValueGetValue", b"Z@Io^{CGSize=dd}")])
        ok, s = g["AXValueGetValue"](v, 2, None)               # kAXValueCGSizeType = 2
        return (round(s.width), round(s.height)) if ok else None
    except Exception:                                      # noqa: BLE001
        return None


@mbn.co_ho
def kiem_tra(pid):
    """0 = đọc được; -25211 = chưa có quyền Trợ năng; mã khác = lỗi khác."""
    app = _nap()["AXUIElementCreateApplication"](pid)
    _, loi = _thuoc_tinh(app, "AXRole")
    return loi


@mbn.co_ho
def cay(pid, sau_toi_da=60, toi_da=4000):
    """Duyệt cây giao diện Evoto. Trả về danh sách nút theo thứ tự duyệt (cha trước con):
    {role, title, desc, value, help, pos, size, sau}."""
    app = _nap()["AXUIElementCreateApplication"](pid)
    ra = []

    def chu(v):
        if v is None:
            return None
        try:
            return str(v)
        except Exception:                                  # noqa: BLE001
            return None

    def di(el, sau):
        if len(ra) >= toi_da or sau > sau_toi_da:
            return
        nut = {"sau": sau}
        for k, a in (("role", "AXRole"), ("title", "AXTitle"), ("desc", "AXDescription"), ("value", "AXValue"),
                     ("help", "AXHelp")):
            nut[k] = chu(_thuoc_tinh(el, a)[0])
        nut["pos"], nut["size"] = _vi_tri(el), _kich_thuoc(el)
        ra.append(nut)
        if nut["role"] in ("AXMenuBar", "AXMenu"):
            return                                        # bỏ cây menu (hàng nghìn mục, làm chậm & đầy giới hạn)
        con, _ = _thuoc_tinh(el, "AXChildren")
        for c in (con or []):
            di(c, sau + 1)

    di(app, 0)
    return ra


def _tim_phan_tu(pid, tieu_de, vai_tro):
    """Phần tử giao diện Evoto đầu tiên có vai trò 'vai_tro' và tiêu đề 'tieu_de' (None nếu không có)."""
    ax = _nap()
    if "AXUIElementPerformAction" not in ax:
        g = {}
        objc.loadBundleFunctions(NSBundle.bundleWithPath_("/System/Library/Frameworks/ApplicationServices.framework"),
                                 g, [("AXUIElementPerformAction", b"i@@")])
        ax.update(g)
    app = ax["AXUIElementCreateApplication"](pid)
    tim = []

    def di(el, sau):
        if tim or sau > 40:
            return
        r, _ = _thuoc_tinh(el, "AXRole")
        if r == vai_tro and tieu_de in (str(_thuoc_tinh(el, "AXTitle")[0] or ""), str(_thuoc_tinh(el, "AXDescription")[0] or "")):   # [EVO-11] Evoto mới để tên ở Description
            tim.append(el)
            return
        if r in ("AXMenuBar", "AXMenu"):
            return
        con, _ = _thuoc_tinh(el, "AXChildren")
        for c in (con or []):
            di(c, sau + 1)

    di(app, 0)
    return tim[0] if tim else None


def chon_bang(pid, tieu_de):
    """Mở bảng chỉnh của Evoto (thẻ ở cột phải – AXCheckBox, vd. "Chỉnh màu AI") nếu chưa mở. Chỉ đổi bảng đang HIỆN,
    không đổi thông số ảnh; bảng đang mở thì không bấm (bấm lại có thể đóng bảng). True nếu bảng đang mở."""
    el = _tim_phan_tu(pid, tieu_de, "AXCheckBox")
    if el is None:
        return False
    try:
        if int(_thuoc_tinh(el, "AXValue")[0] or 0) == 1:
            return True
    except (TypeError, ValueError):
        pass
    try:
        return _nap()["AXUIElementPerformAction"](el, "AXPress") == 0
    except Exception:                                      # noqa: BLE001
        return False


@mbn.co_ho
def bam_nut(pid, tieu_de, vai_tro="AXButton"):
    """Bấm (AXPress) nút có tiêu đề 'tieu_de' trong Evoto – dùng cho nút hiển thị như "Vừa khung" (không đổi thông số
    ảnh). True nếu bấm được."""
    ax = _nap()
    if "AXUIElementPerformAction" not in ax:
        g = {}
        objc.loadBundleFunctions(NSBundle.bundleWithPath_("/System/Library/Frameworks/ApplicationServices.framework"),
                                 g, [("AXUIElementPerformAction", b"i@@")])
        ax.update(g)
    app = ax["AXUIElementCreateApplication"](pid)
    tim = []

    def di(el, sau):
        if tim or sau > 40:
            return
        r, _ = _thuoc_tinh(el, "AXRole")
        if r == vai_tro and str(_thuoc_tinh(el, "AXTitle")[0] or "") == tieu_de:
            tim.append(el)
            return
        if r in ("AXMenuBar", "AXMenu"):
            return
        con, _ = _thuoc_tinh(el, "AXChildren")
        for c in (con or []):
            di(c, sau + 1)

    di(app, 0)
    if not tim:
        return False
    try:
        return ax["AXUIElementPerformAction"](tim[0], "AXPress") == 0
    except Exception:                                      # noqa: BLE001
        return False


def thanh_truot(nodes):
    """Ghép mỗi thanh trượt (AXSlider) với nhãn gần nhất phía trên cùng cột, và ô số giá trị (nếu có) bên phải.
    Trả về [{nhan, gia_tri, y}] theo thứ tự từ trên xuống."""
    chu = [n for n in nodes if n["role"] == "AXStaticText" and n["pos"] and (n["value"] or n["title"])]
    ra = []
    for s in (n for n in nodes if n["role"] == "AXSlider" and n["pos"]):
        x, y = s["pos"]
        tren = [t for t in chu if 0 < y - t["pos"][1] < 40 and abs(t["pos"][0] - x) < 260]
        nhan = min(tren, key=lambda t: y - t["pos"][1]) if tren else None
        try:
            gt = float(s["value"])
        except (TypeError, ValueError):
            gt = None
        ra.append({"nhan": (nhan["value"] or nhan["title"]) if nhan else None, "gia_tri": gt, "y": y})
    return sorted(ra, key=lambda r: r["y"])


# ---------------------------------------------------------------- đọc có cấu trúc bảng "Chỉnh sửa chân dung"
def _so(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def doc_chan_dung(nodes):
    """Từ cây giao diện -> {"<Mục>/<Nhóm>/[<Thanh mẹ>/]<Tên>": giá trị} cho mọi thanh trượt của bảng bên phải.
    - Cặp Trái / Phải gộp thành một khoá (trung bình), tên theo nhãn nhỏ phía trên.
    - Thanh có công tắc bật/tắt (ô 12×12) là THANH MẸ; các thanh con ngay dưới nó (trong cây giao diện đứng
      liền TRƯỚC thanh mẹ) có khoá "<Thanh mẹ>/<Tên>". Thanh mẹ đang TẮT -> nó và các con = 0.
    - Công tắc gạt (28×16) không có thanh trượt -> 1 / 0.
    Thêm "_kieu_nhan_vat" (Nữ, Nam…) và "_tong" (Thanh trượt tổng)."""
    ok = [n for n in nodes if n["pos"] and n["size"] and 1380 <= n["pos"][0] < 1690
          and n["role"] not in ("AXMenuItem", "AXMenu", "AXMenuBarItem")]
    chu = lambda n: (n["value"] or n["title"] or "").strip()
    gat = [n for n in ok if n["role"] == "AXCheckBox" and list(n["size"]) == [28, 16]]
    bat = [n for n in ok if n["role"] == "AXCheckBox" and list(n["size"]) == [12, 12]]
    dau_muc = sorted([(n["pos"][1], chu(n)) for n in ok if n["role"] == "AXStaticText" and n["size"][1] == 44
                      and n["pos"][0] == 1408 and chu(n)])
    co_gat = lambda y: any(abs(c["pos"][1] - y) <= 2 for c in gat)
    nhom = sorted([(n["pos"][1], chu(n)) for n in ok if n["role"] == "AXStaticText" and n["size"][1] == 16
                   and n["pos"][0] == 1396 and chu(n) and not co_gat(n["pos"][1])])
    nho = sorted([(n["pos"][1], chu(n)) for n in ok if n["role"] == "AXStaticText" and n["size"][1] == 13
                  and n["pos"][0] == 1396 and chu(n)])
    nhan = [n for n in ok if n["role"] == "AXStaticText" and n["size"][1] == 20 and chu(n)]

    def muc_cua(y):
        m = [t for yy, t in dau_muc if yy <= y]
        return m[-1] if m else ""

    def nhom_cua(y):
        m = [t for yy, t in nhom if yy < y and muc_cua(yy) == muc_cua(y)]
        return m[-1] if m else ""

    muc = []                                              # các thanh theo THỨ TỰ CÂY giao diện
    for s in (n for n in ok if n["role"] == "AXSlider"):
        x, y = s["pos"]
        nn = [t for t in nhan if abs(t["pos"][0] - x) < 4 and 0 < y - t["pos"][1] <= 24]
        ten = chu(nn[0]) if nn else ""
        cb = [c for c in bat if nn and abs(c["pos"][1] - (nn[0]["pos"][1] + 3)) <= 4]
        if ten in ("Trái", "Phải") or not ten:
            tren = [t for yy, t in nho if 0 < y - yy <= 45]
            ten = tren[-1] if tren else (ten or "?")
        muc.append({"y": y, "ten": ten, "gt": _so(s["value"]), "me": bool(cb),
                    "bat": (str(cb[0]["value"]) == "1") if cb else True})
    for j, m in enumerate(muc):                           # gắn thanh con cho thanh mẹ
        if not m["me"]:
            continue
        k = j - 1
        while k >= 0 and not muc[k]["me"] and muc[k].get("cha") is None and 0 < muc[k]["y"] - m["y"] <= 260 \
                and nhom_cua(muc[k]["y"]) == nhom_cua(m["y"]):
            muc[k]["cha"] = m
            k -= 1
    ra, dem = {}, {}
    for m in muc:
        cha = m.get("cha")
        bat_ = m["bat"] and (cha is None or cha["bat"])
        g = nhom_cua(m["y"])
        k = "/".join(p for p in (muc_cua(m["y"]), g, cha["ten"] if cha else "", m["ten"]) if p)
        gt = (m["gt"] if bat_ else 0.0)
        if k in ra and ra[k] is not None and gt is not None:          # cặp trái / phải
            dem[k] = dem.get(k, 1) + 1
            ra[k] = ra[k] + (gt - ra[k]) / dem[k]
        else:
            ra[k] = gt
    for c in gat:
        y = c["pos"][1]
        tt = [t for t in ok if t["role"] == "AXStaticText" and t["pos"][0] == 1396 and abs(t["pos"][1] - y) <= 2
              and chu(t)]
        if tt:
            ra["/".join(p for p in (muc_cua(y), nhom_cua(y), chu(tt[0])) if p)] = 1.0 if str(c["value"]) == "1" else 0.0
    kieu = [n for n in ok if n["role"] == "AXRadioButton" and n["pos"][1] in (132, 160) and str(n["value"]) == "1"]
    ra["_kieu_nhan_vat"] = (kieu[0]["title"] or "") if kieu else ""
    ra["_tong"] = next((v for k, v in ra.items() if k.endswith("Thanh trượt tổng")), 100.0)
    return ra


# ---------------------------------------------------------------- [EVO-11] bấm thẳng phần tử, không cần phím / chuột / Evoto ở trước
def bam_o_dai(pid, chon, lech):
    """AXPress một ô trên dải ảnh. chon: chỉ số ô đang chọn trong các ô HIỆN TRỌN (trái -> phải); lech: muốn đi mấy ảnh.
    Xa quá dải đang hiện thì bấm ô ngoài cùng phía đó. Trả về số ảnh đã đi (0 = không bấm được)."""
    _tim_phan_tu(pid, "\0", "AXButton")                    # nạp AXUIElementPerformAction
    app = _nap()["AXUIElementCreateApplication"](pid)
    tim = []

    def di(el, sau):
        if tim or sau > 14:
            return
        r, _ = _thuoc_tinh(el, "AXRole")
        if r in ("AXMenuBar", "AXMenu"):
            return
        if r == "AXList":
            k, v = _kich_thuoc(el), _vi_tri(el)
            if k and v and k[0] >= 400 and 60 <= k[1] <= 400:
                tim.append((el, v, k))
                return
        for c in (_thuoc_tinh(el, "AXChildren")[0] or []):
            di(c, sau + 1)

    di(app, 0)
    if not tim:
        return 0
    el, v, k = tim[0]
    o = []
    for c in (_thuoc_tinh(el, "AXChildren")[0] or []):
        a, b = _vi_tri(c), _kich_thuoc(c)
        if a and b and 40 <= b[0] <= 400 and a[0] >= v[0] - 2 and a[0] + b[0] <= v[0] + k[0] + 2:
            o.append((a[0], c))
    o.sort(key=lambda x: x[0])
    dich = max(0, min(len(o) - 1, chon + lech))
    if not 0 <= chon < len(o) or dich == chon:
        return 0
    try:
        return dich - chon if _nap()["AXUIElementPerformAction"](o[dich][1], "AXPress") == 0 else 0
    except Exception:                                      # noqa: BLE001
        return 0


def bang_dang_mo(pid, ds):
    """Tên bảng chỉnh đang mở trong ds (None nếu không thấy)."""
    for t in ds:
        el = _tim_phan_tu(pid, t, "AXCheckBox")
        try:
            if el is not None and int(_thuoc_tinh(el, "AXValue")[0] or 0) == 1:
                return t
        except (TypeError, ValueError):
            pass
    return None


def _bang_trong(nut, ten):
    """[EVO-14] Bảng 'ten' có THẬT hiện không: tên bảng là chữ ở đầu cột phải (cao ~40); riêng Chân dung phải có thanh trượt / con mắt."""
    td = [x for x in nut if x.get("role") == "AXStaticText" and x.get("value") == ten and x.get("size") and x.get("pos")
          and 34 <= x["size"][1] <= 46]
    if not td:
        return False
    if ten != "Chỉnh sửa chân dung":
        return True
    x0 = td[0]["pos"][0] - 40
    return any(x.get("pos") and x["pos"][0] >= x0 and (x.get("role") == "AXSlider" or str(x.get("desc") or x.get("title") or "").startswith(
        "Nhấn và giữ biểu tượng mắt")) for x in nut)


def bang_hien(pid, ten):
    return _bang_trong(cay(pid), ten)


def tam_o_bang(pid, ten):
    """[EVO-14] Tâm biểu tượng mở bảng 'ten' ở cột phải (điểm màn hình), None nếu không thấy."""
    el = _tim_phan_tu(pid, ten, "AXCheckBox")
    p, k = (_vi_tri(el), _kich_thuoc(el)) if el is not None else (None, None)
    return (p[0] + k[0] / 2, p[1] + k[1] / 2) if p and k else None


def mat_cua_muc(pid, muc):
    """[EVO-12] Nút con mắt "Nhấn và giữ … để ẩn các điều chỉnh" cùng hàng với mục 'muc' ở bảng chân dung -> (tâm x, tâm y)
    điểm màn hình. None nếu không có / bị cuộn khuất."""
    nut = cay(pid)
    duoi = [x["pos"][1] for x in nut if x.get("pos") and "Lưu cài sẵn mới" in (x.get("title"), x.get("desc"))]
    for x in nut:
        if x.get("role") != "AXStaticText" or muc not in (x.get("title"), x.get("desc"), x.get("value")) or not x.get("pos") or not x.get("size"):
            continue
        y = x["pos"][1] + x["size"][1] / 2
        for n in nut:
            if n.get("role") == "AXButton" and n.get("pos") and n.get("size") and n["pos"][0] > x["pos"][0] \
                    and str(n.get("title") or n.get("desc") or "").startswith("Nhấn và giữ biểu tượng mắt") \
                    and abs(n["pos"][1] + n["size"][1] / 2 - y) <= 6:
                if duoi and y >= min(duoi) - 8:
                    return None
                return n["pos"][0] + n["size"][0] / 2, n["pos"][1] + n["size"][1] / 2
    return None
