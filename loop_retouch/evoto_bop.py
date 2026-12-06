# -*- coding: utf-8 -*-
"""[EVO-16] Cách học 3 LẦN CHỤP: tạm đưa các thanh BÓP HÌNH của Evoto (dạng mặt, toàn thân…) về 0 để chụp riêng lớp da, rồi TRẢ LẠI
đúng số cũ. An toàn: ghi số cũ ra đĩa TRƯỚC khi đổi, trả xong đọc lại đối chiếu từng thanh; lệch thì báo và dừng lượt. Sập giữa chừng:
lượt sau trả lại trước khi làm gì khác. Chỉ đụng thanh trượt trong MUC_BOP; không bấm nút đặt lại, không dùng Hoàn tác."""
import json
import os
import time

MUC_BOP = ("Sửa dạng khuôn mặt", "Quản lý biểu cảm", "Làm Đẹp Tay", "Chỉnh sửa toàn thân", "Bàn chân")
NHOM = ("Nữ", "Nam", "Trẻ con", "Nữ lớn tuổi", "Nam lớn tuổi")


class KhongDat(Exception):
    """Không đặt được (chưa đổi gì, hoặc đã trả lại đủ) – làm tiếp bằng 2 lần chụp."""


class KhongTra(Exception):
    """Đã đổi mà trả lại KHÔNG khớp – phải dừng cho người dùng xem."""


def _el(pid):
    """Cây phần tử kèm tham chiếu: [{role, chu, gt, pos, size, el}]."""
    import ax_evoto as axe
    app = axe._nap()["AXUIElementCreateApplication"](pid)
    ra = []

    def di(e, sau):
        if sau > 40 or len(ra) > 4000:
            return
        r = axe._thuoc_tinh(e, "AXRole")[0]
        if r in ("AXMenuBar", "AXMenu"):
            return
        if r in ("AXStaticText", "AXSlider", "AXCheckBox", "AXRadioButton", "AXIncrementor"):
            v = axe._thuoc_tinh(e, "AXValue")[0]
            t = axe._thuoc_tinh(e, "AXTitle")[0]
            ra.append({"role": r, "chu": str(t or (v if r == "AXStaticText" else "") or ""), "gt": v, "pos": axe._vi_tri(e),
                       "size": axe._kich_thuoc(e), "el": e})
        for c in (axe._thuoc_tinh(e, "AXChildren")[0] or []):
            di(c, sau + 1)

    di(app, 0)
    return [x for x in ra if x["pos"] and x["size"]]


def _bam(el):
    import ax_evoto as axe
    axe._tim_phan_tu(-1, "\0", "AXButton")                 # nạp AXUIElementPerformAction
    return axe._nap()["AXUIElementPerformAction"](el, "AXPress") == 0


def _dat(el, v):
    import ax_evoto as axe
    import objc
    from Foundation import NSBundle
    ax = axe._nap()
    if "AXUIElementSetAttributeValue" not in ax:
        g = {}
        objc.loadBundleFunctions(NSBundle.bundleWithPath_("/System/Library/Frameworks/ApplicationServices.framework"), g,
                                 [("AXUIElementSetAttributeValue", b"i@@@")])
        ax.update(g)
    return ax["AXUIElementSetAttributeValue"](el, "AXValue", v) == 0


def _so(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _dau_muc(nut):
    return sorted([x for x in nut if x["role"] == "AXStaticText" and x["size"][1] == 44 and x["chu"]], key=lambda x: x["pos"][1])


def mo_muc(pid, ngu=time.sleep):
    """Xổ các mục bóp hình (mũi tên đầu mục). Trả về số mục đang xổ."""
    n = 0
    for muc in MUC_BOP:
        for _ in range(2):
            nut = _el(pid)
            d = [x for x in _dau_muc(nut) if x["chu"] == muc]
            if not d:
                break
            y = d[0]["pos"][1] + 22
            o = [x for x in nut if x["role"] == "AXCheckBox" and max(x["size"]) <= 14 and abs(x["pos"][1] + x["size"][1] / 2 - y) <= 6
                 and x["pos"][0] < d[0]["pos"][0]]
            if o and str(o[0]["gt"]) in ("1", "1.0", "True"):
                n += 1
                break
            if not o or not _bam(o[0]["el"]):
                break
            ngu(0.35)
    return n


def doc(pid, nut=None):
    """[(khoá, giá trị, phần tử)] mọi thanh trượt trong MUC_BOP của nhóm người đang chọn, theo thứ tự trên xuống."""
    nut = nut or _el(pid)
    dm = _dau_muc(nut)
    nhan = [x for x in nut if x["role"] == "AXStaticText" and x["chu"] and x["size"][1] <= 24]
    ra, dem = [], {}
    for s in sorted((x for x in nut if x["role"] == "AXSlider"), key=lambda x: (x["pos"][1], x["pos"][0])):
        tren = [d for d in dm if d["pos"][1] <= s["pos"][1]]
        if not tren or tren[-1]["chu"] not in MUC_BOP:
            continue
        nn = [t for t in nhan if abs(t["pos"][0] - s["pos"][0]) < 6 and 0 < s["pos"][1] - t["pos"][1] <= 26]
        k = tren[-1]["chu"] + "/" + (max(nn, key=lambda t: t["pos"][1])["chu"] if nn else "?")
        dem[k] = dem.get(k, 0) + 1
        v = _so(s["gt"])
        if v is not None:
            ra.append((f"{k}#{dem[k]}", v, s["el"]))
    return ra


def _nhom(nut):
    return {x["chu"]: x for x in nut if x["role"] == "AXRadioButton" and x["chu"] in NHOM + ("Đơn", "Tất cả")}


def _chon(pid, ten, ngu):
    for _ in range(2):
        r = _nhom(_el(pid))
        bat = [t for t, x in r.items() if str(x["gt"]) in ("1", "1.0", "True")]
        if bat == [ten]:
            return True
        if ten not in r or not _bam(r[ten]["el"]):
            return False
        ngu(0.4)
    return False


def chup_so(pid, ngu=time.sleep):
    """Đọc số của mọi nhóm người -> {"nhom": nhóm đang chọn, "so": {nhóm: {khoá: giá trị}}}. Không đổi thông số nào."""
    r = _nhom(_el(pid))
    bat = [t for t, x in r.items() if str(x["gt"]) in ("1", "1.0", "True")]
    if len(bat) != 1 or bat[0] not in NHOM:
        raise KhongDat("Evoto không ở đúng một kiểu nhân vật (Nữ / Nam / Trẻ con…)")
    if mo_muc(pid, ngu) < 1:
        raise KhongDat("không xổ được mục bóp hình")
    ra = {"nhom": bat[0], "so": {}}
    try:
        for t in NHOM:
            if t not in r:
                continue
            if not _chon(pid, t, ngu):
                raise KhongDat(f"không chuyển được sang nhóm {t}")
            ra["so"][t] = {k: v for k, v, _ in doc(pid)}
    finally:
        _chon(pid, bat[0], ngu)
    if not any(ra["so"].values()):
        raise KhongDat("không đọc được thanh bóp hình nào")
    return ra


def khac_0(so):
    return {t: {k: v for k, v in d.items() if v} for t, d in so["so"].items() if any(d.values())}


def _ghi_nhat_ky(tep, ten, so):
    tam = tep + ".tam"
    with open(tam, "w", encoding="utf-8") as fh:
        json.dump({"ten": ten, "so": so, "luc": time.strftime("%Y-%m-%d %H:%M:%S")}, fh, ensure_ascii=False)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tam, tep)


def _dat_nhom(pid, t, dich, ngu):
    """Đặt các thanh của nhóm t về dich {khoá: số}; đọc lại. Trả về {khoá: (muốn, đang là)} còn lệch."""
    if not _chon(pid, t, ngu):
        return {"_nhom": (t, None)}
    lech = dich
    for _ in range(3):
        co = {k: (v, e) for k, v, e in doc(pid)}
        for k, v in dich.items():
            if k in co and co[k][0] != v:
                _dat(co[k][1], v)
                ngu(0.03)
        ngu(0.25)
        co = {k: v for k, v, _ in doc(pid)}
        lech = {k: (v, co.get(k)) for k, v in dich.items() if co.get(k) != v}
        if not lech:
            break
    return lech


def ve_khong(pid, ten, so, tep, ngu=time.sleep):
    """Ghi sổ rồi đưa mọi thanh khác 0 về 0. Hụt -> trả lại ngay và KhongDat."""
    _ghi_nhat_ky(tep, ten, so)
    lech = None
    for t, d in khac_0(so).items():
        lech = _dat_nhom(pid, t, {k: 0.0 for k in d}, ngu)
        if lech:
            break
    if lech:
        tra_lai(pid, so, tep, ngu)
        raise KhongDat(f"Evoto không nhận về 0: {list(lech)[:3]}")
    _chon(pid, so["nhom"], ngu)


def tra_lai(pid, so, tep, ngu=time.sleep):
    """Trả đúng số cũ (mọi nhóm, cả thanh 0 bị kéo theo cặp Trái / Phải) + đối chiếu. Không khớp -> KhongTra, GIỮ sổ."""
    loi = {}
    for t, d in so["so"].items():
        x = _dat_nhom(pid, t, d, ngu)
        if x:
            loi[t] = x
    _chon(pid, so["nhom"], ngu)
    if loi:
        raise KhongTra("; ".join(f"{t}: " + ", ".join(f"{k} phải {a} đang {b}" for k, (a, b) in list(x.items())[:4]) for t, x in loi.items()))
    try:
        os.remove(tep)
    except OSError:
        pass
