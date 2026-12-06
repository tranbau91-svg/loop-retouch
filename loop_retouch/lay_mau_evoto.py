#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lay_mau_evoto.py – LẤY MẪU TỪ EVOTO: Loop Retouch tự lướt ảnh trong Evoto, chụp cửa sổ Evoto, học màu của từng tấm
và ÁP NGAY vào đúng ảnh RAW tương ứng trong dự án đang mở (không tạo cài sẵn).

Giả định: dự án trong Loop Retouch và danh sách ảnh trong Evoto CÙNG THỨ TỰ, CÙNG TÊN FILE. Người dùng mở cùng một
ảnh ở hai phần mềm rồi bấm Bắt đầu. Mỗi bước:
  1. (từ ảnh thứ 2) gửi phím → vào Evoto (CGEventPostToPid – Evoto không cần nằm trên cùng);
  2. chờ 3–5 s cho Evoto dựng xong bản xem trước, rồi chờ thêm tới khi cửa sổ đứng yên;
  3. chụp riêng cửa sổ Evoto (screencapture -l, ảnh màu Display P3 -> đổi về sRGB);
  4. xác minh khung khớp ảnh RAW cùng vị trí (SIFT + RANSAC); lệch thì dò ±3 ảnh lân cận;
  5. học màu cặp (RAW, khung Evoto) vào CAI SAN/_hoc_anh/ (thư mục ẩn, không phải cài sẵn) và ghi vào phiên chỉnh
     của ảnh đó -> người dùng chỉnh tiếp như thường.
Học (bước 4–5) chạy ở luồng riêng nên việc lướt Evoto không phải đợi.

Cần quyền macOS cho Loop Retouch: Ghi màn hình (chụp cửa sổ Evoto) và Trợ năng (gửi phím vào Evoto).
"""
import mac_bo_nho as mbn
import ctypes
import json
import os
import queue
import subprocess
import tempfile
import threading
import time
from collections import OrderedDict

import cv2
import numpy as np

import video_mau as vm

EVOTO = "com.cclian.Evoto"
THU_MUC_HOC = "_hoc_anh"            # trong CAI SAN – bắt đầu bằng '_' nên không bị liệt kê thành cài sẵn
PHIM_PHAI = 124
TOI_DOT = 30                                            # số phím tối đa bấm dồn một đợt khi lái Evoto tới ảnh xa
TT = {"dang_chay": False, "dung": False, "buoc": "", "tong": 0, "da_chup": 0, "da_ap": 0, "ds": [], "loi": "",
      "lech": 0, "phien": 0}
_KHOA = threading.Lock()


# ---------------------------------------------------------------- macOS: cửa sổ, quyền, phím, chụp
@mbn.co_ho
def tim_evoto():
    """(pid, window_id) của cửa sổ chính Evoto, hoặc (None, None)."""
    try:
        import AppKit
        import Quartz
    except ImportError:
        return None, None
    app = [a for a in AppKit.NSWorkspace.sharedWorkspace().runningApplications() if a.bundleIdentifier() == EVOTO]
    if not app:
        return None, None
    pid = app[0].processIdentifier()
    ws = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionAll, Quartz.kCGNullWindowID) or []
    ws = [w for w in ws if w.get("kCGWindowOwnerPID") == pid and w.get("kCGWindowLayer") == 0]
    if not ws:
        return pid, None
    w = max(ws, key=lambda w: (w.get("kCGWindowName") == "Evoto",
                               w["kCGWindowBounds"]["Width"] * w["kCGWindowBounds"]["Height"]))
    return pid, int(w["kCGWindowNumber"])


def co_quyen_tro_nang():
    try:
        ax = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        ax.AXIsProcessTrusted.restype = ctypes.c_bool
        return bool(ax.AXIsProcessTrusted())
    except OSError:
        return False


def co_quyen_ghi_man_hinh():
    try:
        import Quartz
        return bool(Quartz.CGPreflightScreenCaptureAccess())
    except (ImportError, AttributeError):
        return None


def mo_cai_dat_quyen(loai):
    """Mở đúng mục trong Cài đặt hệ thống để người dùng bật quyền cho Loop Retouch."""
    if loai == "ghi_man_hinh":
        try:
            import Quartz
            Quartz.CGRequestScreenCaptureAccess()
        except (ImportError, AttributeError):
            pass
    muc = {"tro_nang": "Privacy_Accessibility", "ghi_man_hinh": "Privacy_ScreenCapture"}[loai]
    subprocess.run(["open", f"x-apple.systempreferences:com.apple.preference.security?{muc}"], check=False)


DUOI_ANH = (".RW2", ".ARW", ".CR2", ".CR3", ".NEF", ".DNG", ".RAF", ".ORF", ".JPG", ".JPEG", ".TIF", ".TIFF", ".PNG", ".HEIC")


@mbn.co_ho
def ten_evoto(pid):
    """Tên file ảnh Evoto đang hiện (dòng '734 ảnh / … P1410123.RW2' ở thanh dưới), đọc qua Trợ năng. None nếu không đọc được."""
    try:
        import ax_evoto as axe
        for x in axe.cay(pid, 12):
            if x.get("role") in ("AXMenuItem", "AXMenu", "AXMenuBarItem", "AXMenuBar"):
                continue                                  # menu "mở gần đây" cũng có tên file (.jpg) – không phải ảnh đang xem
            t = (x.get("value") or x.get("title") or "").strip()
            if t.upper().endswith(DUOI_ANH) and "/" not in t and x.get("role") == "AXStaticText":
                return t
    except Exception:                                      # noqa: BLE001
        pass
    return None


# [EVO-11] Evoto bị cửa sổ khác che: nuốt phím gửi riêng và ngừng dựng da (04/12 08:56: kẹt ở ảnh 4/625) – người dùng bấm
# qua lại giữa các bảng thì Evoto chạy lại. Loop làm y vậy bằng Trợ năng (AXPress): không chuột, không đổi thông số.
BAM_O = [False]             # phím từng hụt mà bấm ô ảnh được -> từ đó bấm ô ảnh
_BANG = ("Chỉnh sửa chân dung", "Chỉnh màu AI", "Điều chỉnh màu", "Điều chỉnh phông nền", "Cắt & Xoay", "Làm đẹp trang phục")


def _di_o(pid, lech):
    """Bấm thẳng ô ảnh cách ô đang chọn 'lech' ô. Trả về số ảnh đã bấm đi (0 = không được)."""
    try:
        import ax_evoto as axe
        p2, wid = tim_evoto()
        if p2 != pid or not wid:
            return 0
        a, rong, o = chup(wid), rong_cua_so(wid), o_dai_anh(pid, wid)
        if a is None or not rong or not o:
            return 0
        s = a.shape[1] / rong
        k, _ = trang_thai_dai(a, _o_px(o, s), s)
        return 0 if k is None else axe.bam_o_dai(pid, k, lech)
    except Exception:                                      # noqa: BLE001
        return 0


def lay_day(pid):
    """Đánh thức Evoto: mở bảng khác rồi về bảng đang mở. Chỉ đổi bảng HIỆN, không đổi thông số ảnh."""
    try:
        import ax_evoto as axe
        b = axe.bang_dang_mo(pid, _BANG)
        if b is None:
            return False
        khac = "Chỉnh màu AI" if b != "Chỉnh màu AI" else "Chỉnh sửa chân dung"
        if not axe.chon_bang(pid, khac):
            return False
        time.sleep(0.5)
        return bool(axe.chon_bang(pid, b))
    except Exception:                                      # noqa: BLE001
        return False


def _cpu_evoto():
    """Tổng giây CPU Evoto + các tiến trình con đã dùng (None nếu không đo được)."""
    try:
        o = subprocess.run(["ps", "-Axo", "time=,comm="], capture_output=True, text=True, timeout=5).stdout
        tong = 0.0
        for d in o.splitlines():
            if "/Evoto" in d:
                x = 0.0
                for q in d.split()[0].replace("-", ":").split(":"):
                    x = x * 60 + float(q)
                tong += x
        return tong
    except Exception:                                      # noqa: BLE001
        return None


def sang_anh_ke(pid, ten_cu, thu=3, cho=4.0, ma=PHIM_PHAI):
    """Bấm → (hoặc phím ma) tới khi tên ảnh Evoto đổi (phím có thể bị lỡ khi Evoto đang bận). Trả về tên mới, hoặc None nếu không đổi.
    Không đọc được tên (thiếu quyền) -> bấm 1 lần, trả về '' (để so ảnh như cũ)."""
    if ten_cu is None:
        bam_phim(pid, ma)
        return ""
    for lan in range(thu):
        o = 0
        if BAM_O[0] or lan >= 1:                           # [EVO-11]
            if lan == 2:
                lay_day(pid)
            o = _di_o(pid, 1 if ma == PHIM_PHAI else -1)
        if not o:
            bam_phim(pid, ma)
        t_het = time.time() + (cho if lan or thu == 1 else min(cho, 2.5))
        while time.time() < t_het:
            time.sleep(0.25)
            t = ten_evoto(pid)
            if t and t != ten_cu:
                if o:
                    BAM_O[0] = True
                return t
    return None


@mbn.co_ho
def bam_phim(pid, ma=PHIM_PHAI):
    import Quartz
    for xuong in (True, False):
        Quartz.CGEventPostToPid(pid, Quartz.CGEventCreateKeyboardEvent(None, ma, xuong))
        time.sleep(0.04)


def chup(wid):
    """Chụp riêng cửa sổ (kể cả khi bị cửa sổ khác che). Trả về BGR (màu Display P3 của màn hình) hoặc None."""
    fd, f = tempfile.mkstemp(suffix=".png", prefix="evoto_")
    os.close(fd)
    try:
        subprocess.run(["/usr/sbin/screencapture", "-x", "-o", f"-l{wid}", f], check=True, timeout=20,
                       capture_output=True)
        return cv2.imread(f)
    except (subprocess.SubprocessError, OSError):
        return None
    finally:
        try:
            os.remove(f)
        except OSError:
            pass


def _nho(bgr):
    return cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (480, round(480 * bgr.shape[0] / bgr.shape[1])),
                      interpolation=cv2.INTER_AREA).astype(np.float32)


def _khac(a, b):
    return float(np.abs(_nho(a) - _nho(b)).mean()) if a is not None and b is not None and a.shape == b.shape else 999.0


@mbn.co_ho
def rong_cua_so(wid):
    """Bề rộng cửa sổ tính bằng điểm (để đổi toạ độ giao diện Evoto sang điểm ảnh chụp, màn Retina = 2×)."""
    try:
        import Quartz
        for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionAll, Quartz.kCGNullWindowID) or []:
            if w.get("kCGWindowNumber") == wid:
                return float(w["kCGWindowBounds"]["Width"])
    except ImportError:
        pass
    return None


@mbn.co_ho
def dai_trang_thai(pid, wid):
    """(y0, y1) theo điểm, toạ độ trong cửa sổ, của DÒNG TRẠNG THÁI Evoto ('ⓘ 2048 Xem trước…' / '◌ Đang xử lý…'):
    luôn nằm ~62–74 điểm trên thanh công cụ dải ảnh (nút 'Vừa khung'). None nếu không đọc được (thiếu Trợ năng)."""
    try:
        import Quartz
        import ax_evoto as axe
        b = [w for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionAll, Quartz.kCGNullWindowID) or []
             if w.get("kCGWindowNumber") == wid][0]["kCGWindowBounds"]
        for x in axe.cay(pid, 14):
            if (x.get("title") or "") in ("Vừa khung", "1:1", "Fit") and x.get("pos"):
                hang = x["pos"][1] - b["Y"]
                return hang - 84, hang - 52
    except Exception:                                      # noqa: BLE001
        pass
    return None


def dang_xu_ly(anh, rong_diem=None, dai=None):
    """Evoto đang hiện vòng xoay vàng "Đang xử lý…" ở góc dưới trái khung xem (chỗ biểu tượng ⓘ khi rảnh)?
    Chỉ xét dải hẹp sát mép trái (x 2–21 điểm) ở nửa dưới cửa sổ – tránh số "2048" màu vàng ngay bên phải."""
    if anh is None:
        return False
    H, W = anh.shape[:2]
    s = W / rong_diem if rong_diem else 2.0
    if dai:                                            # đúng dòng trạng thái – không chạm dải ảnh nhỏ bên dưới
        v = anh[max(0, int(dai[0] * s)):max(0, int(dai[1] * s)), int(2 * s):int(21 * s)]
    else:
        v = anh[int(H * 0.45):H - int(40 * s), int(2 * s):int(21 * s)]
    if v.size == 0:
        return False
    hsv = cv2.cvtColor(v, cv2.COLOR_BGR2HSV)
    vang = ((hsv[..., 0] >= 15) & (hsv[..., 0] <= 35) & (hsv[..., 1] > 110) & (hsv[..., 2] > 140)).astype(np.uint8)
    # chỉ nhận HÌNH VÒNG TRÒN nhỏ: viền vàng của ô ảnh đang chọn ở dải ảnh (ảnh đầu tiên nằm sát mép trái) là đường
    # thẳng dài -> loại (trước đây làm ảnh 1 luôn bị coi là "đang xử lý")
    n, _, st, _ = cv2.connectedComponentsWithStats(vang, 8)
    for x, y, w, h, dt in st[1:]:
        if max(w, h) <= 20 * s and max(w, h) >= 4 * s and dt > 4 * s * s:          # cung / vòng nhỏ (đang quay)
            return True
    return False


def cho_dung_yen(wid, cho, dung, toi_da=10.0, xu_ly_toi_da=600.0, bao=None, pid=None):
    """Chờ 'cho' giây; trong lúc Evoto còn vòng xoay "Đang xử lý…" thì chờ tiếp (tối đa 90 s); sau đó chụp mỗi
    0,75 s tới khi 3 lần chụp liền nhau gần như y hệt (~1,5 s không đổi). Trả về (ảnh, còn_xử_lý)."""
    t_het = time.time() + cho
    while time.time() < t_het:
        if dung():
            return None, False
        time.sleep(0.1)
    rong = rong_cua_so(wid)
    dai = dai_trang_thai(pid, wid) if pid else None
    truoc, yen = chup(wid), 0
    t_on, t_xl = time.time() + toi_da, time.time() + xu_ly_toi_da
    while not dung():
        if dang_xu_ly(truoc, rong, dai):
            if bao:
                bao()
            if time.time() > t_xl:
                return truoc, True
            yen, t_on = 0, time.time() + toi_da
        elif time.time() > t_on:
            return truoc, False
        time.sleep(0.75)
        nay = chup(wid)
        yen = yen + 1 if (_khac(truoc, nay) < 0.6 and not dang_xu_ly(nay, rong, dai)) else 0
        truoc = nay
        if yen >= 2:
            return nay, False
    return None, False


def xem_truoc_xong(anh, rong_diem=None, dai=None):
    """Dòng trạng thái Evoto đang là "ⓘ 2048 Xem trước px" (dựng xong bản xem trước): biểu tượng ⓘ TRẮNG ở x 2–21 điểm
    (không có vòng xoay vàng) và chữ số "2048" VÀNG ngay sau (x 22–52 điểm). Khi đang xử lý: vòng vàng + "Đang xử lý…"."""
    if anh is None or not dai:
        return False
    W = anh.shape[1]
    s = W / rong_diem if rong_diem else 2.0
    v = anh[max(0, int(dai[0] * s)):max(0, int(dai[1] * s))]
    if v.size == 0:
        return False
    hsv = cv2.cvtColor(v, cv2.COLOR_BGR2HSV)
    vang = (hsv[..., 0] >= 15) & (hsv[..., 0] <= 35) & (hsv[..., 1] > 110) & (hsv[..., 2] > 140)
    trang = (hsv[..., 1] < 40) & (hsv[..., 2] > 200)
    k = (s / 2) ** 2
    a0, a1, b1 = int(2 * s), int(21 * s), int(52 * s)
    return (trang[:, a0:a1].sum() >= 40 * k and vang[:, a0:a1].sum() < 10 * k
            and vang[:, a1:b1].sum() >= 80 * k)


def cho_san_sang(pid, wid, dung, toi_da=20.0, cuoi=None, bao=None, xem_the=True):
    """Chờ Evoto dựng xong ảnh vừa chuyển: chụp ngay khi dòng trạng thái là "ⓘ 2048 Xem trước px", không có vòng xoay
    "Đang xử lý…", thẻ phong cách AI không còn vòng 🔄 (nếu thấy thẻ; xem_the=False: không xét thẻ) và 2 lần chụp liền
    nhau không đổi.
    Trả về (ảnh, lý do): lý do "ok" | "dang_xu_ly" (quá toi_da giây vẫn đang xử lý) | "chua_ap" (thẻ còn vòng 🔄) |
    "khong_doi" (khung vẫn y hệt ảnh trước) | "dung"."""
    rong = rong_cua_so(wid)
    dai = dai_trang_thai(pid, wid)
    t0 = time.time()
    t_het = t0 + toi_da
    ly_do, truoc = "dang_xu_ly", None
    time.sleep(0.4)                                  # để Evoto kịp bỏ trạng thái của ảnh trước
    while not dung():
        a = chup(wid)
        if a is None:
            time.sleep(0.3)
            continue
        if not dai:                                  # thiếu Trợ năng: không đọc được vị trí dòng trạng thái -> chờ cũ
            return cho_dung_yen(wid, 4.0, dung, pid=pid)[0], "ok"
        xl = dang_xu_ly(a, rong, dai)
        xong = (not xl) and xem_truoc_xong(a, rong, dai)
        if xl and bao:
            bao()
        if xong:
            the = tim_the_chon(a) if xem_the else None
            if the is not None and co_vong_lam_moi(a, the):
                ly_do = "chua_ap"
            elif cuoi is not None and _khac(cuoi, a) < 0.6 and time.time() - t0 < 3.0:
                ly_do = "khong_doi"                  # có thể còn đang hiện ảnh trước – chờ thêm chút
            elif truoc is not None and _khac(truoc, a) < 0.6:
                return a, "ok"
            else:
                ly_do = "ok"
        else:
            ly_do = "dang_xu_ly"
        truoc = a if xong else None
        if time.time() > t_het:
            return a, (ly_do if ly_do != "ok" else "dang_xu_ly")
        time.sleep(0.3)
    return None, "dung"


# ---------------------------------------------------------------- CÁCH MỚI: theo dải ảnh Evoto (học song song với Evoto)
# Bạn tự áp / đồng bộ phong cách cho cả lượt trong Evoto; Evoto xử lý nền và dải ảnh (timeline) cho biết ảnh nào xong:
# ô SÁNG = đã áp xong chỉnh sửa, ô TỐI + VÒNG ở giữa (vòng xám mảnh, lúc đang làm có cung trắng quay) = Evoto chưa làm
# xong. Loop không bấm vòng 🔄 ở thẻ phong
# cách nữa: chụp ngay ảnh nào ô đã sáng VÀ dòng trạng thái là "ⓘ 2048 Xem trước px" (2048 vàng), ảnh chưa xong thì
# chờ / quay lại sau -> chụp & học song song khi Evoto còn đang áp cho các ảnh sau.
CHO_KET = 180.0            # giây: ô đang chọn vẫn tối mà cả dải ảnh đứng yên chừng này -> coi như Evoto không làm tiếp
CHO_KET_TOI_DA = 1200.0    # giây: chờ một ảnh tối đa (kể cả khi dải ảnh còn đổi)
_GOC_VONG = np.linspace(0, 2 * np.pi, 96, endpoint=False)


@mbn.co_ho
def o_dai_anh(pid, wid):
    """Các ô ảnh HIỆN TRỌN trên dải ảnh Evoto, trái -> phải: [(x, y, w, h)] tính bằng điểm, toạ độ trong cửa sổ. Đọc
    qua Trợ năng: dải ảnh là AXList rộng ở nửa dưới cửa sổ, mỗi ô là một phần tử con ~120×116 điểm (đo 03/12/2026).
    [] nếu không đọc được (thiếu Trợ năng, dải ảnh đang ẩn…)."""
    try:
        import Quartz
        import ax_evoto as axe
        b = [w for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionAll, Quartz.kCGNullWindowID) or []
             if w.get("kCGWindowNumber") == wid][0]["kCGWindowBounds"]
        nut = axe.cay(pid, 10)
        for k, x in enumerate(nut):
            if x.get("role") != "AXList" or not x.get("pos") or not x.get("size"):
                continue
            (lx, ly), (lw, lh) = x["pos"], x["size"]
            if lw < 400 or not 60 <= lh <= 400 or ly - b["Y"] < b["Height"] * 0.5:
                continue
            o = []
            for c in nut[k + 1:]:
                if c["sau"] <= x["sau"]:
                    break
                if c["sau"] != x["sau"] + 1 or not c.get("pos") or not c.get("size"):
                    continue
                (cx, cy), (cw, ch) = c["pos"], c["size"]
                if 40 <= cw <= 400 and 40 <= ch <= 400 and cx >= lx - 2 and cx + cw <= lx + lw + 2:
                    o.append((cx - b["X"], cy - b["Y"], cw, ch))
            if len(o) >= 2:
                return sorted(o)
    except Exception:                                      # noqa: BLE001
        pass
    return []


def _o_px(o, s):
    return [(int(round(x * s)), int(round(y * s)), int(round(w * s)), int(round(h * s))) for x, y, w, h in o]


def o_dang_chon(anh, o_px, s):
    """Vị trí (trong o_px) của ô đang chọn = ô có viền VÀNG (~2 điểm) ở mép trên và mép dưới. None nếu không thấy."""
    hsv = cv2.cvtColor(anh, cv2.COLOR_BGR2HSV)
    vang = (hsv[..., 0] >= 15) & (hsv[..., 0] <= 35) & (hsv[..., 1] > 110) & (hsv[..., 2] > 140)
    d = max(2, int(round(2 * s)))
    tot = None
    for k, (x, y, w, h) in enumerate(o_px):
        a, b = x + w // 5, x + 4 * w // 5
        tren = vang[max(0, y - 1):y + d + 1, a:b].mean(axis=1).max(initial=0)
        duoi = vang[max(0, y + h - d - 1):y + h + 1, a:b].mean(axis=1).max(initial=0)
        if min(tren, duoi) > 0.6 and (tot is None or min(tren, duoi) > tot[1]):
            tot = (k, min(tren, duoi))
    return None if tot is None else tot[0]


def _diem_vong_xoay(g, cx, cy, s):
    """Vòng chờ của Evoto quanh (cx, cy): vòng xám mảnh (dày ~1,5 điểm) bán kính ~6 điểm, VIỀN TỐI hai bên; lúc đang
    làm có thêm cung trắng quay trên vòng. Đo 03/12 (12 ô chờ thật, màn Retina): tâm lệch tâm ô ≤ 1 điểm ảnh, bán kính
    12 điểm ảnh, vòng sáng hơn viền tối hai bên 21–49 mức. Dò tâm ±2 điểm, bán kính 5–7,5 điểm. Trả về (tỉ lệ góc mà vòng
    sáng hơn cả viền trong lẫn viền ngoài, tỉ lệ góc có cung trắng)."""
    b = max(1, int(round(s / 2)))
    d = np.arange(-int(2 * s), int(2 * s) + 1, b)
    DX, DY = np.meshgrid(d, d)
    tx = (cx + DX).ravel()[:, None, None]
    ty = (cy + DY).ravel()[:, None, None]
    R = np.arange(5.0, 7.51, 0.25) * s
    cos, sin = np.cos(_GOC_VONG)[None, None, :], np.sin(_GOC_VONG)[None, None, :]
    H, W = g.shape

    def lay(rr):
        xi = np.clip(np.rint(tx + rr[None, :, None] * cos).astype(np.int32), 0, W - 1)
        yi = np.clip(np.rint(ty + rr[None, :, None] * sin).astype(np.int32), 0, H - 1)
        return g[yi, xi]
    vong = np.maximum(np.maximum(lay(R - 0.5 * s), lay(R)), lay(R + 0.5 * s))
    vien = np.maximum(np.minimum(lay(R - 1.5 * s), lay(R - 1.25 * s)), np.minimum(lay(R + 1.25 * s), lay(R + 1.5 * s)))
    sang = (vong >= vien + 10).mean(axis=2)
    cung = ((vong >= 200) & (vong >= vien + 40)).mean(axis=2)
    k = int(np.argmax(sang + 0.01 * cung))
    return float(sang.flat[k]), float(cung.flat[k])


def do_o(g, o, s):
    """Đo một ô dải ảnh (g: ảnh xám float32, o: ô theo điểm ảnh chụp) -> (điểm vòng, điểm cung, độ sáng p98 vùng ảnh nhỏ).
    Ô chờ bị phủ tối (còn ~45 %) nên p98 thấp (12 ô chờ thật 89–113; ảnh nhỏ sáng: 99 % trên 157)."""
    x, y, w, h = o
    sang, cung = _diem_vong_xoay(g, x + w / 2, y + h * 0.49, s)
    v = g[int(y + 22 * s):int(y + h - 8 * s), int(x + 6 * s):int(x + w - 6 * s)]
    nen = g[int(y + h - 6 * s):int(y + h - 3 * s), int(x + 10 * s):int(x + w - 10 * s)]
    if v.size == 0 or nen.size == 0:
        return sang, cung, -1.0
    v = v[np.abs(v - float(np.median(nen))) > 6]                 # bỏ nền ô (ảnh nhỏ không phủ kín ô)
    return sang, cung, (float(np.percentile(v, 98)) if v.size > 100 else -1.0)


def o_dang_cho(g, o, s):
    """Ô dải ảnh đang TỐI + VÒNG (Evoto chưa áp xong ảnh đó)? Vừa bị phủ tối (p98 < 165) vừa có vòng (điểm ≥ 0,7);
    vòng thật rõ (≥ 0,92) thì nhận cả khi không thấy phủ tối. Thử 03/12: 12/12 ô chờ thật (vòng 0,81–1,00, p98
    89–113) + ô chờ trong ảnh bạn gửi (1,00 / 97) + 500 ô chờ mô phỏng: không sót; 500 ảnh nhỏ thật + 12 ô sáng thật:
    không nhầm (vòng cao nhất 0,75; ảnh tối p98 < 165 có vòng ≤ 0,57)."""
    sang, _, p98 = do_o(g, o, s)
    return (sang >= 0.7 and 0 <= p98 < 165) or sang >= 0.92


def trang_thai_dai(anh, o_px, s):
    """(vị trí ô đang chọn | None, [True = ô đang chờ, … cho mọi ô đang hiện])."""
    k = o_dang_chon(anh, o_px, s)
    g = cv2.cvtColor(anh, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return k, [o_dang_cho(g, o, s) for o in o_px]


def cho_san_sang_dai(pid, wid, dung, toi_da=20.0, cuoi=None, bao=None, nhay=True, cho_ket=CHO_KET):
    """CÁCH MỚI – chờ theo dải ảnh Evoto rồi mới xét dòng trạng thái:
      - ô đang chọn còn TỐI + VÒNG XOAY (Evoto chưa áp xong ảnh này):
          * nhay=True và trên dải ảnh có ô PHÍA SAU đã sáng (Evoto làm không theo thứ tự) -> 'cho_evoto' (để quay lại);
          * không thì chờ ngay tại ảnh này tới khi ô sáng lên (Evoto làm lần lượt – Loop theo sát sau Evoto). Cả dải
            ảnh đứng yên quá cho_ket giây, hoặc chờ quá CHO_KET_TOI_DA -> 'ket';
      - ô SÁNG -> như cách cũ: dòng trạng thái "ⓘ 2048 Xem trước px" (2048 vàng), không vòng "Đang xử lý…", 2 lần chụp
        liền nhau không đổi và ô vẫn sáng ở cả hai -> 'ok'; quá toi_da giây kể từ lúc ô sáng -> 'dang_xu_ly'.
    Không xét thẻ phong cách AI (cách này không bấm 🔄). Không đọc được dải ảnh -> theo cách cũ (chỉ 2048).
    Trả về (ảnh, lý do) như cho_san_sang, thêm 'cho_evoto' | 'ket'."""
    rong = rong_cua_so(wid)
    dai = dai_trang_thai(pid, wid)
    o = o_dai_anh(pid, wid)
    if not dai or not o or not rong:
        return cho_san_sang(pid, wid, dung, toi_da, cuoi, bao, xem_the=False)
    t0 = time.time()
    t_ket, t_cuoi = t0 + cho_ket, t0 + CHO_KET_TOI_DA
    t_het, truoc, ly_do, dau_cu, mat = None, None, "dang_xu_ly", None, 0
    time.sleep(0.4)                                  # để Evoto kịp bỏ trạng thái của ảnh trước
    while not dung():
        a = chup(wid)
        if a is None:
            time.sleep(0.3)
            continue
        s = a.shape[1] / rong
        o_px = _o_px(o, s)
        k, cho = trang_thai_dai(a, o_px, s)
        if k is None:                                # dải ảnh vừa cuộn / ô chọn lấp ló -> đọc lại vị trí các ô
            mat += 1
            if mat >= 4:
                return cho_san_sang(pid, wid, dung, toi_da, cuoi, bao, xem_the=False)
            time.sleep(0.4)
            o = o_dai_anh(pid, wid) or o
            continue
        mat = 0
        if cho[k]:                                   # Evoto chưa áp xong ảnh này
            truoc, t_het, ly_do = None, None, "dang_xu_ly"
            if bao:
                bao("cho")
            if nhay and any(not c for c in cho[k + 1:]):
                return a, "cho_evoto"
            dau = tuple(cho)
            if dau != dau_cu:                        # dải ảnh còn đổi = Evoto vẫn đang làm
                dau_cu, t_ket = dau, time.time() + cho_ket
            elif time.time() > t_ket:
                return a, "ket"
            if time.time() > t_cuoi:
                return a, "ket"
            time.sleep(1.0)
            continue
        if t_het is None:
            t_het = time.time() + toi_da
        xl = dang_xu_ly(a, rong, dai)
        xong = (not xl) and xem_truoc_xong(a, rong, dai)
        if xl and bao:
            bao("xu_ly")
        if xong:
            if cuoi is not None and _khac(cuoi, a) < 0.6 and time.time() - t0 < 3.0:
                ly_do = "khong_doi"                  # có thể còn đang hiện ảnh trước – chờ thêm chút
            elif truoc is not None and _khac(truoc, a) < 0.6:
                return a, "ok"
            else:
                ly_do = "ok"
        else:
            ly_do = "dang_xu_ly"
        truoc = a if xong else None
        if time.time() > t_het:
            return a, (ly_do if ly_do != "ok" else "dang_xu_ly")
        time.sleep(0.3)
    return None, "dung"


def toi_ten(pid, dich, vi_tri, dung=lambda: False, lech=None):
    """Lái Evoto tới ảnh tên 'dich' bằng ← / → (vi_tri: tên -> vị trí trong dự án, cùng thứ tự với Evoto).
    Xa thì bấm DỒN cả đợt (tối đa TOI_DOT phím, hụt ~20 % để khỏi vượt quá rồi phải quay lại), chờ tên ảnh đứng yên,
    đo lại khoảng cách rồi bấm đợt tiếp; gần (≤ 3 ảnh) thì bấm từng phím. Phím Evoto bỏ lỡ khi bận tự được bù ở đợt sau.
    Đi nhiều hơn số phím đã bấm / ngược chiều = Evoto xếp ảnh KHÁC thứ tự dự án -> gọi lech() rồi thôi (False), không lái
    qua lại mãi (lỗi 03/12: kẹt giữa ảnh 1 và 2 khi Evoto xếp theo giờ chụp, dự án xếp theo tên)."""
    jd = vi_tri(dich)
    if jd is None:
        return False
    t = ten_evoto(pid)
    hong = 0
    for _ in range(300):
        if dung():
            return False
        if t == dich:
            return True
        j = vi_tri(t) if t else None
        if j is None:
            return False
        con = jd - j
        ma = PHIM_PHAI if con > 0 else 123
        n = abs(con)
        k = n if n <= 3 else min(TOI_DOT, max(3, int(n * 0.8)))
        if hong:
            k = 1                                       # đợt trước không nhúc nhích: bấm từng phím cho chắc
        o = 0
        if BAM_O[0] or hong:                               # [EVO-11]
            if hong == 2:
                lay_day(pid)
            o = _di_o(pid, con)
        if o:
            k = abs(o)
        else:
            for _ in range(k):
                bam_phim(pid, ma)
                time.sleep(0.03)
        # chờ tên ảnh đổi rồi ĐỨNG YÊN (2 lần đọc liền nhau như nhau) – Evoto còn đang xử lý dồn phím thì tên còn chạy
        moi, t_het = None, time.time() + 6
        while time.time() < t_het and not dung():
            time.sleep(0.25)
            x = ten_evoto(pid)
            if x and x != t:
                if x == moi:
                    break
                moi = x
        if moi is None:
            hong += 1
            if hong >= 3:
                return False
            continue
        hong = 0
        if o:
            BAM_O[0] = True
        jm = vi_tri(moi)
        di = None if jm is None else (jm - j if con > 0 else j - jm)
        if moi != dich and (di is None or di < 0 or di > k):
            if lech:
                lech()
            return False
        t = moi
    return False


def gio_chup(f):
    """(giờ chụp, phần lẻ giây) trong EXIF; ('', '') nếu không đọc được."""
    try:
        import CoreFoundation
        import Quartz
        u = CoreFoundation.CFURLCreateWithFileSystemPath(None, f, 0, False)
        ng = Quartz.CGImageSourceCreateWithURL(u, None)
        e = (Quartz.CGImageSourceCopyPropertiesAtIndex(ng, 0, None) or {}).get("{Exif}") or {}
        return str(e.get("DateTimeOriginal") or ""), str(e.get("SubsecTimeOriginal") or "")
    except Exception:                                      # noqa: BLE001
        return "", ""


@mbn.co_ho
def thu_tu_gio(ds, dung=lambda: False):
    """{tên file: vị trí theo giờ chụp} (thứ tự mặc định của Evoto); {} nếu thiếu giờ của ảnh nào đó / đã bấm Dừng."""
    g = {}
    for f in ds:
        if dung():
            return {}
        k = gio_chup(f)
        if not k[0]:
            return {}
        g[os.path.basename(f)] = k
    return {t: i for i, t in enumerate(sorted(g, key=lambda t: (g[t], t)))}


class _DuongDi:
    """Chọn & lái Evoto tới ảnh CẦN LÀM kế tiếp. Bình thường theo thứ tự dự án; phát hiện Evoto xếp khác (vd. nhiều máy
    ảnh, Evoto xếp theo giờ chụp) thì đi lần lượt từng ảnh theo thứ tự của Evoto, gặp ảnh nào cần thì làm ảnh đó; tới cuối
    thì quay ngược lại tìm nốt các ảnh còn sót."""

    def __init__(self, pid, vt, dung, ds_tep=None):
        self.pid, self.vt, self.dung, self.ds_tep = pid, vt, dung, ds_tep
        self.khac, self.ma = False, PHIM_PHAI
        self.gio = None            # [EVO-06] thứ tự theo giờ chụp: None = chưa tính, {} = không dùng được -> dò từng ảnh

    def _gio_lech(self):
        self.gio = {}

    def _theo_gio(self, con):
        """[EVO-06] Evoto xếp theo GIỜ CHỤP (nhiều máy ảnh): lái thẳng tới ảnh cần làm theo thứ tự giờ. None = không được
        (Evoto xếp kiểu khác) -> dò từng ảnh như trước (477 ảnh ~4–8 phút: lỗi 03/12 tưởng là treo)."""
        if self.gio is None:
            _ghi(buoc="Evoto xếp khác thứ tự Loop – đang đọc giờ chụp để đi thẳng tới ảnh còn thiếu…")
            try:
                self.gio = thu_tu_gio(self.ds_tep() if self.ds_tep else [], self.dung)
            except Exception:                              # noqa: BLE001
                self.gio = {}
        co = [t for t in con if t in self.gio]
        if not co:
            return None
        hien = ten_evoto(self.pid)
        if hien not in self.gio:
            return None
        j = self.gio[hien]
        # ảnh kế tiếp về phía sau; hết thì ảnh sớm nhất còn lại
        dich = min(co, key=lambda t: (self.gio[t] < j, self.gio[t]))
        _ghi(buoc=f"đang tới {dich} (cách {abs(self.gio[dich] - j)} ảnh trong Evoto)…")
        if _toi(self.pid, dich, self.gio.get, self.dung, self._gio_lech):
            return dich, True
        if self.dung():
            return None, False
        self.gio = {}                                      # không tới được bằng giờ -> thôi, dò từng ảnh
        return None

    def _lech(self):
        self.khac = True

    def ke_tiep(self, con):
        """-> (tên, True) đã tới ảnh đó | (tên, False) không tới được ảnh đó | (None, False) đã tìm cả dải Evoto không thấy
        ảnh nào trong 'con' (hoặc đã bấm Dừng)."""
        if not self.khac:
            if _toi(self.pid, con[0], self.vt, self.dung, self._lech):
                return con[0], True
            if self.dung():
                return None, False
            self.khac = True                               # lái theo thứ tự dự án không tới -> dò theo dải ảnh Evoto
            _ghi(ghi_chu="Evoto xếp ảnh khác thứ tự Loop – Loop đi theo thứ tự của Evoto, ghép ảnh theo tên file")
        kq = self._theo_gio(con)
        if kq is not None:
            return kq
        can, lan, dem = set(con), 0, 0
        t = None
        for _ in range(10):
            t = ten_evoto(self.pid)
            if t or self.dung():
                break
            time.sleep(0.4)
        if t in can:
            return t, True
        thay, nhuc_nhich = {t}, False
        while t and not self.dung():
            dem += 1
            if dem > 3:
                _ghi(buoc=f"đang dò ảnh còn thiếu trong dải ảnh Evoto: đã xem {dem} ảnh (đang ở {t})…")
            moi = sang_anh_ke(self.pid, t, ma=self.ma)
            nhuc_nhich = nhuc_nhich or bool(moi)
            if moi in can:
                return moi, True
            if not moi or moi in thay:                     # hết dải (hoặc Evoto quay vòng) -> đổi chiều
                lan += 1
                if lan >= 2:
                    break
                self.ma = 123 if self.ma == PHIM_PHAI else PHIM_PHAI
                t = moi or t
                thay = {t}
                continue
            thay.add(moi)
            t = moi
        if not nhuc_nhich and not self.dung():             # không đọc được tên / Evoto treo: chỉ tính lỗi một ảnh
            return con[0], False
        return None, False


def cat_vung_xem(khung, wid, pid):
    """Tô đen phần khung chụp nằm DƯỚI vùng xem ảnh (thanh lọc + dải ảnh của Evoto). Ảnh dọc ngay sau khi chuyển ảnh
    có lúc vẫn hiện theo mức zoom của ảnh ngang trước đó nên tràn xuống dưới các thanh này – dải ảnh nhỏ đổi theo ảnh
    đang chọn nên không bị coi là 'giao diện tĩnh' và lọt vào khung học (làm bản đồ màu học vệt tối)."""
    if khung is None:
        return khung
    dai = dai_trang_thai(pid, wid)                    # dòng trạng thái nằm ở đáy vùng xem
    rong = rong_cua_so(wid)
    if not dai or not rong:
        return khung
    s = khung.shape[1] / rong
    y = int((dai[1] + 4) * s)
    if 0 < y < khung.shape[0]:
        khung = khung.copy()
        khung[y:] = 0
    return khung


# ---------------------------------------------------------------- trạng thái
def _ghi(**kw):
    with _KHOA:
        TT.update(kw)


def _dong(i, **kw):
    with _KHOA:
        for d in TT["ds"]:
            if d["i"] == i:
                d.update(kw)
                break
        else:
            d = dict(i=i, **kw)
            TT["ds"].append(d)
        tt, ten = d.get("trang_thai"), d.get("ten")
    if tt in _KQ_CUOI and ten and ten != "?":
        td_ghi("hoc", ten, {"kq": tt, "ghi": d.get("ghi") or "", "de": d.get("de_sau")})


def TT_dong(i):
    with _KHOA:
        return dict(next((d for d in TT["ds"] if d["i"] == i), {}))


def trang_thai():
    with _KHOA:
        return json.loads(json.dumps(TT))


def dung():
    _ghi(dung=True, buoc="Đang dừng…")


# ---------------------------------------------------------------- học & áp một ảnh
def _anh_nho_b64(bgr, h=90):
    import base64
    a = cv2.resize(bgr, (max(1, int(bgr.shape[1] * h / bgr.shape[0])), h), interpolation=cv2.INTER_AREA)
    return "data:image/jpeg;base64," + base64.b64encode(cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, 75])[1]).decode()


_GOC = OrderedDict()                 # ảnh RAW đã giải mã (thu nhỏ 2600) – giữ ~10 ảnh quanh vị trí đang lấy mẫu
DO = 3                               # dò ±3 ảnh quanh vị trí dự kiến


def _doc_goc(f, doc_anh):
    if f not in _GOC:
        _GOC[f] = vm_thu_nho(doc_anh(f), 2600)
        while len(_GOC) > 8:
            _GOC.popitem(last=False)
    _GOC.move_to_end(f)
    return _GOC[f]


def vm_thu_nho(img, canh):
    s = canh / max(img.shape[:2])
    return cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img


_KHO_DIEM = OrderedDict()            # điểm đặc trưng RAW (~0,8 MB/ảnh): ảnh lân cận khỏi giải mã RAW lại mỗi lần


def _ghep(i, khung, nen, mt, ten=None):
    """So khung với ảnh RAW ở vị trí i và ±3 ảnh lân cận CÙNG LÚC, chọn ảnh khớp nhất (ảnh chụp liên tiếp gần giống
    thì phân xử bằng độ khớp viền). Trả về (vị trí, kết quả ghép, ảnh RAW) hoặc (None, lý do, None)."""
    vt = [j for j in range(i - DO, i + DO + 1) if mt["tep_i"](j)]
    if not vt:
        return None, "hết ảnh trong dự án", None
    ds = [mt["tep_i"](j) for j in vt]
    cm = vm.ChiMuc(ds, lambda f: _doc_goc(f, mt["doc_anh"]), ghi=lambda *a: None,
                   kho=_KHO_DIEM)
    r = cm.ghep(khung, nen, uu_tien=mt["tep_i"](i) if ten else None)
    if "loi" in r:
        return None, r["loi"], None
    if r["so_khop"] < vm.KHOP_TOI_THIEU:
        return None, f"ít điểm khớp ({r['so_khop']})", None
    return vt[ds.index(r["goc"])], r, _doc_goc(r["goc"], mt["doc_anh"])


_BO_QUA_SO = {"bao_cao_mau", "nguon_hoc", "evoto_thong_so", "cd_tep"}   # cd_tep: chân dung học từ Evoto, không phải chỉnh tay
TEP_BAN_DO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evoto_ban_do.json")


def doc_thong_so_evoto(pid):
    """Thông số Evoto đang dùng cho ảnh đang hiện (bảng Chỉnh sửa chân dung, các mục đang mở). {} nếu không đọc được."""
    try:
        import ax_evoto as axe
        if axe.kiem_tra(pid) != 0:
            return {}
        return axe.doc_chan_dung(axe.cay(pid))
    except Exception:                                      # noqa: BLE001
        return {}


def doi_thong_so(ev, gioi_han, ban_do=None):
    """Thông số Evoto -> {khoá Loop: giá trị} theo evoto_ban_do.json. Chỉ trả khoá có dữ liệu Evoto tương ứng."""
    if not ev:
        return {}
    if ban_do is None:
        with open(TEP_BAN_DO, encoding="utf-8") as fh:
            ban_do = json.load(fh)
    tong = float(ev.get("_tong") or 100) / 100

    def lay(hau_to):
        for k, v in ev.items():
            if not k.startswith("_") and v is not None and (k == hau_to or k.endswith("/" + hau_to)):
                return float(v)
        return None
    ra = {}
    for q in ban_do.get("quy_tac", []):
        vs = []
        for h in q["evoto"]:                                  # "khoá" hoặc ["khoá", hệ số riêng] (vd -1: ngược chiều)
            k_, hs = (h[0], float(h[1])) if isinstance(h, list) else (h, 1.0)
            v_ = lay(k_)
            if v_ is not None:
                vs.append(v_ * hs)
        if not vs:
            continue
        gop = q.get("gop", "max")
        v = max(vs, key=abs) if gop == "max" else (sum(vs) if gop == "tong" else sum(vs) / len(vs))
        if q.get("nhan_me"):
            me = lay(q["nhan_me"])
            if me is not None:
                v *= me / 100
        v = v * float(q.get("he_so", 1)) * tong + float(q.get("cong", 0))
        lo, hi = gioi_han(q["loop"])
        ra[q["loop"]] = round(float(min(hi, max(lo, v))), 1)
    return ra


def _ghi_json(duong, d):
    """Ghi JSON an toàn (ghi tạm, đổi tên): tắt ngang không để lại file cụt."""
    tam = duong + ".tam"
    with open(tam, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=2)
    os.replace(tam, duong)


def _co_chinh(ph, mt):
    """Phiên có chỉnh sửa THẬT không. Mở ảnh rồi lưu lại toàn thông số mặc định (P1399587) KHÔNG phải chỉnh sửa."""
    if not (ph or {}).get("ts"):
        return False
    try:
        return bool(mt["da_chinh"](ph)) if mt.get("da_chinh") else True
    except Exception:                                      # noqa: BLE001
        return True


def la_mau_evoto(ts):
    return str((ts or {}).get("lut") or "").startswith(THU_MUC_HOC + "/ev_")


def da_chinh_tay(ts, thu, mt):
    """Phiên chỉnh có màu Evoto: người dùng đã đổi thông số nào so với lúc áp chưa?"""
    try:
        with open(os.path.join(thu, ts["lut"][:-5] + ".json"), encoding="utf-8") as fh:
            goc = mt["ts_tu"](json.load(fh))
    except (OSError, ValueError, KeyError):
        return True
    # chỉ so khoá có ở cả hai: phần mềm thêm thông số mới (mặc định) thì phiên cũ không có khoá đó – không phải chỉnh tay
    return any(json.dumps(ts[k], sort_keys=True) != json.dumps(goc[k], sort_keys=True)
               for k in set(ts) & set(goc) if k not in _BO_QUA_SO)


# [EVO-20] Học lại / mượn màu / bỏ màu chỉ thay phần MÀU; chỉnh tay khác (cắt, xoay, da, mặt, dáng, bảng Chân dung,
# Da mới, mặt nạ, nét xoá, nhóm) được giữ. Trước đây phiên bị ghi lại = mặc định + màu học -> mất hết chỉnh tay.
_META_HOC = {"nguon_hoc", "kiem", "bao_cao_mau", "evoto_thong_so", "chm", "hoc_da"}
_KHONG_LA_MAU_HOC = ("ev_", "dm_", "cd_")          # bảng Chân dung, Da mới, chân dung học: không phải màu
_GIU_NGOAI_MAU = {"da_moi", "gfp_bat", "gfp_toi_da", "giu_khoi_mat", "ls_phong_cach", "ls_muc"}
_THIEU = object()


def la_khoa_mau_hoc(k):
    """Khoá do lần học màu quyết định: màu & sáng tối, bảng màu, số đo học, đích màu da học, ghi chú học."""
    if k == "lut" or k in _META_HOC or k.startswith(("hoc_", "da_hoc", "da_keo", "da_cong")):
        return True
    import loi_chinh_anh as ca
    if ca._K_KHONG_PHAI_MAU is None:
        ca._mau_trung_tinh(dict(ca.MAC_DINH))
    return (k in ca.MAC_DINH and k not in ca._K_KHONG_PHAI_MAU and not k.startswith(_KHONG_LA_MAU_HOC)
            and k not in _GIU_NGOAI_MAU)


def _goc_so(ts, thu, mt):
    """Mốc so chỉnh tay: thông số lúc áp màu Evoto (tệp học) nếu có, không thì mặc định."""
    if la_mau_evoto(ts):
        try:
            with open(os.path.join(thu, ts["lut"][:-5] + ".json"), encoding="utf-8") as fh:
                return mt["ts_tu"](json.load(fh))
        except (OSError, ValueError, KeyError):
            pass
    return mt["ts_tu"]({})


def _khac(v, goc, k):
    g = goc.get(k, _THIEU)
    if g is _THIEU:                                    # khoá không có trong mốc (mặt nạ, nét xoá…): có nội dung = chỉnh tay
        return v not in (None, "", [], {}, 0)
    return json.dumps(v, sort_keys=True) != json.dumps(g, sort_keys=True)


def chinh_tay_ngoai_mau(ts, thu, mt):
    """Các chỉnh tay KHÔNG phải màu của phiên (so mốc). Gọi TRƯỚC khi tệp học cũ bị thay (cùng tên)."""
    if not ts:
        return {}
    goc = _goc_so(ts, thu, mt)
    return {k: v for k, v in ts.items() if k not in _BO_QUA_SO and not la_khoa_mau_hoc(k) and _khac(v, goc, k)}


def co_chinh_mau_tay(ts, thu, mt):
    """Phiên có chỉnh MÀU tay không (cài sẵn có bảng màu cũng tính) – chỉ những ảnh này mới cần 'Ghi đè'."""
    if not ts:
        return False
    goc = _goc_so(ts, thu, mt)
    return any(la_khoa_mau_hoc(k) and k not in _BO_QUA_SO and k in goc and _khac(v, goc, k) for k, v in ts.items())


def gop_mau_moi(ts_moi, giu):
    """Thông số màu mới + chỉnh tay ngoài màu được giữ."""
    return dict(ts_moi, **(giu or {}))


def xoa_mau(ds_tep, mt):
    """Bỏ màu Evoto đã áp: phiên chỉnh của các ảnh có màu Evoto trở về ảnh gốc; dữ liệu học chuyển vào
    CAI SAN/_da_xoa/<thời điểm> Mau Evoto/ (khôi phục tay được). Ảnh có chỉnh sửa khác không bị đụng."""
    thu = mt["thu_muc_cs"]()
    rac = os.path.join(thu, "_da_xoa", time.strftime("%Y%m%d-%H%M%S") + " Mau Evoto")
    xong = []
    for f in ds_tep:
        ts = (mt["doc_phien"](f) or {}).get("ts")
        if not la_mau_evoto(ts):
            continue
        giu = chinh_tay_ngoai_mau(ts, thu, mt)             # [EVO-20] bỏ màu nhưng giữ cắt, da, mặt nạ…
        mt["luu_phien"](f, gop_mau_moi(mt["ts_tu"]({}), giu) if giu else {}, None)
        goc = os.path.join(thu, ts["lut"][:-5])
        for g in [goc + x for x in (".cube", ".json", ".vung.npy", ".ban_do.npy", ".ban_do.khung", ".chan_dung.npz")] + \
                 [os.path.join(thu, "_mau_goc", os.path.basename(goc) + ".json")]:     # (khung .evoto.jpg giữ để học lại)
            if os.path.exists(g):
                os.makedirs(rac, exist_ok=True)
                os.replace(g, os.path.join(rac, os.path.basename(os.path.dirname(g)) + "__" + os.path.basename(g)))
        xong.append(f)
    return xong


HAU_TO_MUON = "_muon"                 # ev_<khoá>_muon.* = màu MƯỢN từ ảnh kế bên (không qua Evoto) – dải ảnh đánh dấu ⇄


def la_mau_muon(ts):
    return la_mau_evoto(ts) and str(ts.get("lut") or "").endswith(HAU_TO_MUON + ".cube")


def _nguon_evoto_that(ts, thu):
    """Phiên chỉnh có màu học THẬT từ Evoto (không phải màu mượn) -> dữ liệu học (dict), ngược lại None."""
    if not la_mau_evoto(ts) or la_mau_muon(ts):
        return None
    d = doc_json_an_toan(os.path.join(thu, ts["lut"][:-5] + ".json"))
    return d if d and (d.get("nguon_hoc") or {}).get("loai") == "evoto" else None


def _dau_van_anh(b):
    """Ảnh nhỏ (bytes JPEG) -> Lab 48×48 số thực để so độ giống giữa 2 ảnh (cùng cảnh, cùng ánh sáng)."""
    if not b:
        return None
    a = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR)
    if a is None:
        return None
    return cv2.cvtColor(cv2.resize(a, (48, 48), interpolation=cv2.INTER_AREA).astype(np.float32) / 255,
                        cv2.COLOR_BGR2LAB), a.shape[1] > a.shape[0]


MUON_TOI_THIEU = 15                   # % giống: dưới mức này màu mượn chắc chắn sai cảnh -> thà để trống còn hơn áp sai
MUON_XA = 60                          # ±6 ảnh không có ảnh đủ giống thì tìm rộng ra tới ±60 (máy khác chụp xen kẽ)


def muon_mau(ds_i, tep, mt, ban_kinh=6, tep_td=None, ung_vien=None, them_diem=None, dv=None):
    """Ảnh lỗi / chưa học được: MƯỢN màu đã học từ Evoto của ảnh KẾ BÊN giống nhất (±ban_kinh ảnh, không có ảnh đủ giống
    thì tới ±MUON_XA; cùng hướng ngang/dọc, ảnh nhỏ gần giống nhất), áp ngay trong Loop – không cần Evoto. Chép nguyên bảng màu, không dùng bản đồ vùng (bản đồ
    gắn với bố cục ảnh nguồn). Ảnh có chỉnh sửa khác / đã có màu Evoto thật thì bỏ qua.
    [EVO-19] ung_vien = {j: dữ liệu học} ảnh nguồn cho sẵn (cả dự án, khỏi dò ±k); them_diem(i, j) = điểm phạt thêm
    (môi trường khác: flash, ISO, máy); dv = bộ nhớ ảnh nhỏ dùng chung giữa các lần gọi.
    Trả về [{i, ten, tu, giong} | {i, ten, loi}]."""
    thu = mt["thu_muc_cs"]()
    os.makedirs(os.path.join(thu, THU_MUC_HOC), exist_ok=True)
    dv = {} if dv is None else dv

    def dau(i):
        if i not in dv:
            try:
                dv[i] = _dau_van_anh(mt["anh_nho"](tep[i]))
            except Exception:                              # noqa: BLE001
                dv[i] = None
        return dv[i]

    kq, td_moi = [], {}
    giu_tay = {}                                           # [EVO-20] tính trước khi tệp mượn cũ (cùng tên) bị thay
    for i in ds_i:
        ten = os.path.basename(tep[i])
        ts = (mt["doc_phien"](tep[i]) or {}).get("ts")
        giu_tay[i] = chinh_tay_ngoai_mau(ts, thu, mt)
        if ts and not la_mau_evoto(ts) and _co_chinh({"ts": ts}, mt) and co_chinh_mau_tay(ts, thu, mt):   # [EVO-20]
            kq.append({"i": i, "ten": ten, "loi": "ảnh đã có chỉnh màu khác – giữ nguyên"})
            continue
        if _nguon_evoto_that(ts, thu):
            kq.append({"i": i, "ten": ten, "loi": "ảnh đã có màu học từ Evoto – giữ nguyên"})
            td_moi[ten] = {"kq": "da_ap", "ghi": "đã có màu học từ Evoto (lần chạy trước)", "de": None}
            continue
        a = dau(i)
        tot = None
        for j, d in (ung_vien or {}).items():               # [EVO-19] nguồn cho sẵn: so hết, không bỏ ảnh khác hướng
            if j == i:
                continue
            b = dau(j)
            lech = float(np.abs(a[0] - b[0]).mean()) if a is not None and b is not None else 50.0
            diem = lech + (5.0 if a is not None and b is not None and a[1] != b[1] else 0.0) + 0.01 * abs(i - j) \
                + (them_diem(i, j) if them_diem else 0.0)
            if tot is None or diem < tot[0]:
                tot = (diem, j, d, lech)
        for k in (range(0) if ung_vien is not None else range(1, MUON_XA + 1)):
            if k > ban_kinh and tot is not None and tot[3] <= 15:      # đã có ảnh gần giống ≥ 40 %: khỏi tìm xa
                break
            for j in (i - k, i + k):
                if not 0 <= j < len(tep):
                    continue
                d = _nguon_evoto_that((mt["doc_phien"](tep[j]) or {}).get("ts"), thu)
                if d is None or (d.get("nguon_hoc") or {}).get("can_xem"):
                    continue
                b = dau(j)
                if a is not None and b is not None:
                    if a[1] != b[1]:
                        continue                           # khác hướng ngang / dọc: thường khác cảnh
                    lech = float(np.abs(a[0] - b[0]).mean())
                else:
                    lech = 50.0
                diem = lech + 0.4 * k                      # cùng độ giống thì ưu tiên ảnh gần hơn
                if tot is None or diem < tot[0]:
                    tot = (diem, j, d, lech)
        if tot is None:
            kq.append({"i": i, "ten": ten, "loi": "không có ảnh nào đã học màu từ Evoto" if ung_vien is not None
                       else f"không có ảnh kế bên (±{MUON_XA}) đã học màu từ Evoto"})
            continue
        _, j, d, lech = tot
        if max(0, round(100 - lech * 4)) < MUON_TOI_THIEU:
            kq.append({"i": i, "ten": ten, "loi": "không có ảnh nào đủ giống để mượn màu – để trống, nên chỉnh tay"})
            continue
        d = dict(d)
        ten_moi = f"{THU_MUC_HOC}/ev_{mt['khoa_anh'](tep[i])}{HAU_TO_MUON}"
        try:
            with open(os.path.join(thu, d["lut"]), "rb") as fh:          # d["lut"] = "_hoc_anh/ev_<khoá>.cube"
                cube = fh.read()
        except OSError:
            kq.append({"i": i, "ten": ten, "loi": "không đọc được bảng màu của ảnh kế bên"})
            continue
        with open(os.path.join(thu, ten_moi + ".cube.tam"), "wb") as fh:
            fh.write(cube)
        os.replace(os.path.join(thu, ten_moi + ".cube.tam"), os.path.join(thu, ten_moi + ".cube"))
        d["lut"] = ten_moi + ".cube"
        # chép NGUYÊN bảng màu ảnh kế bên, chỉ bỏ bản đồ vùng (gắn với bố cục ảnh nguồn). Đo 8 cặp ảnh kế bên đều có
        # khung Evoto (02/12): chép nguyên ΔE 2.29 < thêm thích ứng 2.59 < chuẩn hoá 3 bước 3.19 < tự cân sáng 3.30
        d.update(hoc_can_sang=0, hoc_thich_ung=0, hoc_chuan_hoa=0, hoc_ban_do=0)
        giong = max(0, round(100 - lech * 4))
        d["nguon_hoc"] = {"loai": "muon", "anh": ten, "tu": os.path.basename(tep[j]), "giong": giong,
                          "luc": time.strftime("%Y-%m-%d %H:%M:%S")}
        d.pop("bao_cao_mau", None)
        _ghi_json(os.path.join(thu, ten_moi + ".json"), d)
        mt["luu_phien"](tep[i], gop_mau_moi(mt["ts_tu"](d), giu_tay.get(i)), None)     # [EVO-20]
        kq.append({"i": i, "ten": ten, "tu": os.path.basename(tep[j]), "giong": giong})
        td_moi[ten] = {"kq": "muon", "ghi": f"mượn màu từ {os.path.basename(tep[j])} (giống {giong}%)", "de": None}
    if tep_td and td_moi:                                  # ghi vào tiến độ: không còn tính là ảnh lỗi
        d = doc_json_an_toan(tep_td)
        if d is not None:
            d.setdefault("hoc", {}).update(td_moi)
            tam = tep_td + ".tam"
            with open(tam, "w", encoding="utf-8") as fh:
                json.dump(d, fh, ensure_ascii=False)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tam, tep_td)
            if TD.get("ma") == d.get("ma"):
                with _TD_KHOA:
                    TD.setdefault("hoc", {}).update(td_moi)
    return kq


def _bo_vien_den(vung):
    """Cắt các hàng / cột ĐEN TUYỀN ở mép khung (phần dưới vùng xem bị tô đen khi chụp ảnh dọc). Để sót, bảng màu học
    "màu nào cũng thành đen" ở đó và bản đồ vùng kéo tối mép ảnh (thử P1410208: lệch sau học 1,55 -> 3,13)."""
    den = vung.max(axis=2) <= 2
    hang = den.mean(axis=1) > 0.98
    cot = den.mean(axis=0) > 0.98
    y0, y1, x0, x1 = 0, len(hang), 0, len(cot)
    while y0 < y1 and hang[y0]:
        y0 += 1
    while y1 > y0 and hang[y1 - 1]:
        y1 -= 1
    while x0 < x1 and cot[x0]:
        x0 += 1
    while x1 > x0 and cot[x1 - 1]:
        x1 -= 1
    if (y1 - y0) < 0.3 * len(hang) or (x1 - x0) < 0.3 * len(cot):
        return vung
    return vung[y0:y1, x0:x1] if (y0, y1, x0, x1) != (0, len(hang), 0, len(cot)) else vung


def _cat_giao_dien(vung, toi_da=0.08):
    """Cắt nền tối / thanh công cụ Evoto dính ở mép khung (phép chiếu thô lấy khung rộng hơn ảnh vài %): ở mỗi mép, tìm
    hàng / cột NỀN (phẳng, gần đen) trong toi_da ngoài cùng rồi bỏ từ đó ra. Để sót thì học màu lẫn chữ giao diện."""
    g = vung.max(axis=2)
    H, W = g.shape
    # nền giao diện phẳng tuyệt đối theo hàng (ảnh thật dù tối vẫn có hạt): mức xám ≤ 30, 98 % điểm cùng mức
    la = lambda d: d[int(.02 * len(d)):int(.98 * len(d))].max() <= 30 and np.percentile(d, 97) - np.percentile(d, 3) <= 3
    y0, y1, x0, x1 = 0, H, 0, W
    for k in range(int(H * toi_da)):
        if la(g[k]): y0 = k + 1                            # noqa: E701
        if la(g[H - 1 - k]): y1 = H - 1 - k                # noqa: E701
    for k in range(int(W * toi_da)):
        if la(g[y0:y1, k]): x0 = k + 1                     # noqa: E701
        if la(g[y0:y1, W - 1 - k]): x1 = W - 1 - k         # noqa: E701
    if (y0, y1, x0, x1) == (0, H, 0, W):
        return vung
    return vung[y0 + (3 if y0 else 0):y1 - (3 if y1 < H else 0), x0 + (3 if x0 else 0):x1 - (3 if x1 < W else 0)]


def bo_chan_dung(f, mt):
    """Bỏ dữ liệu chân dung học của ảnh f (khoá 'cd_tep' trong phiên + tệp .npz); khung Evoto đã chụp giữ lại."""
    ph = mt["doc_phien"](f) or {}
    ts = dict(ph.get("ts") or {})
    if ts.pop("cd_tep", None):
        mt["luu_phien"](f, ts, ph.get("cs"))
    try:
        os.remove(os.path.join(mt["thu_muc_cs"](), f"{THU_MUC_HOC}/ev_{mt['khoa_anh'](f)}.chan_dung.npz"))
    except OSError:
        pass


BOP_TOI_DA = 45.0           # px: 1136 ảnh đã học trung vị 1,2, p99 29 (chỉnh toàn thân kéo mạnh là thật); trên 45 là dò sai


def hoc_chan_dung_va_ap(f, vung, goc, mt, vung_da=None):
    """Chế độ CHÂN DUNG: khung Evoto (đã bật Chỉnh sửa chân dung) so với Loop dựng cùng ảnh (màu đã học, chưa chân
    dung) -> trường bóp hình + bản đồ sáng tối chân dung (chan_dung_hoc) -> CAI SAN/_hoc_anh/ev_<khoá>.chan_dung.npz;
    ghi 'cd_tep' vào phiên chỉnh của ảnh (các chỉnh sửa khác giữ nguyên)."""
    import chan_dung_hoc as cdh
    ph = mt["doc_phien"](f) or {}
    ts = dict(ph.get("ts") or {})
    ts_dau = json.dumps(ts, sort_keys=True, default=str)
    thu = mt["thu_muc_cs"]()
    os.makedirs(os.path.join(thu, THU_MUC_HOC), exist_ok=True)
    vung = _bo_vien_den(vung)
    s = max(vung.shape[:2]) / max(goc.shape[:2])
    nho = cv2.resize(goc, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else goc
    goc_ten = f"{THU_MUC_HOC}/ev_{mt['khoa_anh'](f)}.chan_dung"
    try:                                                  # giữ khung Evoto (chân dung bật) -> học lại không cần Evoto
        cv2.imwrite(os.path.join(thu, goc_ten + ".evoto.jpg"), vung, [cv2.IMWRITE_JPEG_QUALITY, 93])
    except Exception:                                     # noqa: BLE001
        pass
    L, nguoi = mt["dung_cd"](nho, ts)
    du = cdh.hoc(L, vung, nguoi, **({} if vung_da is None else {"B_da": vung_da}))
    ten = goc_ten + ".npz"
    if du is None or du.get("loi"):                       # không học được -> bỏ dữ liệu cũ (có thể đã học sai) của ảnh
        bo_chan_dung(f, mt)
        return {"bo_qua": "ảnh không có người – không có gì để học chân dung"} if du is None else {"loi": du["loi"]}
    if (du.get("bc") or {}).get("dich_p95_px", 0) > BOP_TOI_DA:   # [EVO-12] dò hình sai: không áp bóp hình bậy, giữ dữ liệu cũ
        return {"loi": f"bóp hình bất thường ({du['bc']['dich_p95_px']} px) – không áp, nên học lại"}
    cdh.luu(os.path.join(thu, ten), du)
    ph = mt["doc_phien"](f) or {}                          # bạn vừa chỉnh tay trong lúc đang học (vài giây): giữ chỉnh tay,
    ts_moi = dict(ph.get("ts") or {})                      # chỉ thêm chân dung
    if json.dumps(ts_moi, sort_keys=True, default=str) != ts_dau and ts_moi.get("lut") == ts.get("lut"):
        ts = ts_moi
    ts["cd_tep"] = ten
    mt["luu_phien"](f, ts, ph.get("cs"))
    return du["bc"]


# ---------------------------------------------------------------- ĐIỀU KIỆN: kiểm tra trước khi chạy & chặn ảnh học sai
DE_TOI_DA = 5.5             # lệch màu sau học lớn hơn mức này = học sai (ảnh căn đúng: 1–3,3; ảnh loang lổ 03/12: 6–14)
KHOP_HINH_TOI_THIEU = 0.2   # tỉ lệ điểm ảnh khớp hình RAW ↔ khung Evoto thấp hơn = không căn được


class HocSai(ValueError):
    """Kết quả học không đạt – KHÔNG áp vào ảnh."""


DE_BO_HAN = 12.0            # lệch hơn mức này: chắc chắn học sai, khỏi thử tiếp
KQ_TV_TOI_DA, KQ_O8_TOI_DA, KQ_P95_TOI_DA = 3.5, 0.05, 9.0   # ảnh Loop dựng xong ↔ Evoto: lệch trung vị / tỉ lệ ô ảnh lệch > 8 (bình thường 1 / 0)
KQ_TV_XEM, KQ_O8_XEM, KQ_P95_XEM = 2.0, 0.01, 6.0         # vượt mức này: áp nhưng đánh dấu nên xem lại


def _kiem_mau(bc):
    """Cổng 1 – bảng màu: chỉ loại hẳn khi sai rõ. Ảnh KHÓ THẬT (thiếu sáng nặng, đèn LED cháy màu – P1087020 lệch 5,53 mà
    ảnh vẫn đúng) để cổng 2 (_kiem_ket_qua) quyết định bằng ảnh dựng xong."""
    if not (bc.get("de_sau") is not None and bc["de_sau"] <= DE_BO_HAN):
        raise HocSai(f"màu học không khớp Evoto (lệch {bc.get('de_sau')}) – không áp")


def so_ket_qua(L, vung):
    """So ảnh Loop dựng (L) với khung Evoto (vung) theo từng ô (24×16): {tv, p95, o8, te_nhat} hoặc None (không căn được)."""
    import chan_dung_hoc as cdh
    s = 1200 / max(L.shape[:2])
    if s < 1:
        L = cv2.resize(L, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    M, n, ti, _ = cdh.can_dac_trung(L, vung)
    if M is None:
        return None
    H, W = L.shape[:2]
    M = np.float64(M)
    if M.shape[0] == 2:
        M = np.vstack([M, [0, 0, 1]])
    co = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
    B = cv2.warpPerspective(vung, M, (W, H), flags=co)
    ok = cv2.erode(cv2.warpPerspective(np.full(vung.shape[:2], 255, np.uint8), M, (W, H), flags=cv2.INTER_NEAREST |
                                       cv2.WARP_INVERSE_MAP), np.ones((15, 15), np.uint8)) > 0
    lab = lambda x: cv2.cvtColor(cv2.GaussianBlur(x, (0, 0), 2).astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    e = np.linalg.norm(cv2.GaussianBlur(lab(L) - lab(B), (0, 0), 4), axis=2)
    ok[int(.955 * H):] = False                             # chữ logo / dòng trạng thái của Evoto ở đáy
    if ok.mean() < 0.3:
        return None
    h, w = max(1, H // 16), max(1, W // 24)
    o = [float(np.median(e[y:y + h, x:x + w])) for y in range(0, H - h + 1, h) for x in range(0, W - w + 1, w)
         if ok[y:y + h, x:x + w].mean() > .9]
    if len(o) < 40:
        return None
    return {"tv": round(float(np.median(e[ok])), 2), "p95": round(float(np.percentile(e[ok], 95)), 2),
            "o8": round(sum(v > 8 for v in o) / len(o), 3), "te_nhat": round(max(o), 1)}


def _kiem_ket_qua(goc, vung, ts, bc, mt):
    """Cổng 2 – dựng ảnh thật bằng màu vừa học rồi so với Evoto. Đạt -> bc['kiem'] (kèm 'xem' nếu nên xem lại); không -> HocSai."""
    s = 1400 / max(goc.shape[:2])
    nho = cv2.resize(goc, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else goc
    kq = so_ket_qua(mt["dung_cd"](nho, ts)[0], vung)
    if kq is None:                                         # không đo được: chỉ tin khi bảng màu khớp tốt
        if bc["de_sau"] > DE_TOI_DA:
            raise HocSai(f"màu học không khớp Evoto (lệch {bc['de_sau']}) – không áp")
        bc["kiem"] = {"khong_do": True}
        return
    bc["kiem"] = kq
    if kq["tv"] > KQ_TV_TOI_DA or kq["o8"] > KQ_O8_TOI_DA or kq["p95"] > KQ_P95_TOI_DA:
        raise HocSai(f"ảnh dựng xong lệch Evoto (trung vị {kq['tv']}, {kq['o8']:.0%} vùng lệch màu, p95 {kq['p95']}) – không áp")
    kq["xem"] = bool(kq["tv"] > KQ_TV_XEM or kq["o8"] > KQ_O8_XEM or kq["p95"] > KQ_P95_XEM)


def nhom_anh(f):
    """Nhóm máy / ống kính của ảnh (thân máy + độ méo ống kính) – mỗi nhóm phải học thử đạt rồi mới chạy loạt."""
    try:
        import loi_chinh_anh as ca
        with open(f, "rb") as fh:
            d = fh.read(262144)
        may = ""
        if d[:4] == b"IIU\x00":
            import struct
            off = struct.unpack_from("<I", d, 4)[0]
            for i in range(struct.unpack_from("<H", d, off)[0]):
                the, _, n, v = struct.unpack_from("<HHII", d, off + 2 + 12 * i)
                if the == 0x0110:
                    may = d[v:v + n].split(b"\0")[0].decode("latin1").strip()
        m = ca.do_meo_rw2(d)
        if m >= 0.015 and not ca.phai_nan(d):
            may += " (Evoto không nắn)"
        return f"{os.path.splitext(f)[1].upper()} {may} · méo {'nhẹ' if m < 0.015 else 'vừa' if m < 0.06 else 'mạnh'}"
    except OSError:
        return "?"


def kiem_tra_truoc(pid, ds, mt):
    """Điều kiện cần trước khi chạy loạt -> danh sách lỗi (rỗng = đạt)."""
    loi = []
    vt = mt.get("vi_tri_ten") or (lambda x: None)
    tep = [mt["tep_i"](k) for k in (vt(x) for x in ds) if k is not None]
    thieu = [x for x in tep if not x or not os.path.isfile(x)]
    if thieu or len(tep) < len(ds):
        loi.append(f"{len(thieu) + len(ds) - len(tep)} ảnh RAW không đọc được (ổ đĩa chưa cắm / đã đổi chỗ?)")
    trung = len(ds) - len(set(ds))
    if trung:
        loi.append(f"{trung} ảnh trùng tên file trong dự án – không ghép theo tên được")
    ten = ten_evoto(pid)
    if not ten:
        loi.append("Không đọc được tên ảnh ở Evoto – mở Evoto ở thẻ Tinh chỉnh, chọn một ảnh")
    elif vt(ten) is None:
        loi.append(f"Evoto đang mở ảnh {ten} không có trong dự án Loop – mở đúng bộ ảnh ở hai bên")
    try:
        import re
        import ax_evoto as axe
        nut = axe.cay(pid, 12)
        for x in nut:
            mo_ta, gt = (x.get("desc") or ""), str(x.get("value") or "")
            if mo_ta == "Chế độ xem trước và sau" and gt == "1":
                loi.append("Evoto đang bật xem Trước / Sau – tắt đi (chọn chế độ Xem Phóng To)")
            if mo_ta == "Chế độ Xem Phóng To" and gt == "0":
                loi.append("Evoto chưa ở chế độ Xem Phóng To (một ảnh)")
            m = re.match(r"^(\d+) ảnh /", gt)
            if m and int(m.group(1)) < len(ds):
                loi.append(f"Evoto chỉ hiện {m.group(1)} ảnh, cần học {len(ds)} – bỏ bộ lọc / thêm đủ ảnh trong Evoto")
    except Exception:                                      # noqa: BLE001
        pass
    if not any("RAW" in x for x in loi):
        nhom = {}
        for x in tep:
            nhom.setdefault(nhom_anh(x), x)
        for n, x in nhom.items():
            try:
                im = mt["doc_anh"](x)
                if im is None or max(im.shape[:2]) < 1500:
                    raise ValueError("ảnh quá nhỏ")
                import loi_chinh_anh as ca
                if os.path.basename(x) in ca.RAW_DU_PHONG:
                    raise ValueError("macOS không đọc được RAW này, chỉ có ảnh JPEG nhúng")
            except Exception as e:                         # noqa: BLE001
                loi.append(f"Không giải mã được {os.path.basename(x)} ({n}): {e}")
    try:
        import shutil
        for p in (mt["thu_muc_cs"](), os.path.dirname(mt["tep_tien_do"]())):
            gb = shutil.disk_usage(p).free / 1e9
            can_gb = 2 + 0.011 * len(ds)                   # ~9 MB dữ liệu học + ~2 MB khung chờ mỗi ảnh
            if gb < can_gb:
                loi.append(f"Ổ chứa {p} chỉ còn {gb:.1f} GB (lượt {len(ds)} ảnh cần ≥ {can_gb:.1f} GB)")
    except OSError as e:
        loi.append(f"Không ghi được dữ liệu học: {e}")
    return loi


def hoc_va_ap(f, vung, goc, mt, ghi_de, ev=None, them=None):
    """Học màu (goc RAW, vung Evoto) -> CAI SAN/_hoc_anh/ev_<khoá ảnh>.*; ghi phiên chỉnh của ảnh f. Trả về báo cáo.
    them: thông số đặt kèm vào phiên (vd. bật Da mới) – lưu cùng màu học nên không bị coi là chỉnh tay."""
    ph = mt["doc_phien"](f) or {}
    thu = mt["thu_muc_cs"]()
    if _co_chinh(ph, mt) and not ghi_de and co_chinh_mau_tay(ph["ts"], thu, mt):   # [EVO-20] chỉ chỉnh MÀU tay mới chặn
        if la_mau_evoto(ph["ts"]):
            return {"bo_qua": "đã có màu Evoto và bạn đã chỉnh màu thêm – giữ nguyên (tích “Ghi đè” để học lại)"}
        return {"bo_qua": "ảnh đã có chỉnh màu khác (tích “Ghi đè” để thay)"}
    giu = chinh_tay_ngoai_mau((ph or {}).get("ts"), thu, mt)   # [EVO-20] cắt, da, mặt nạ, nét xoá… giữ lại khi học lại
    os.makedirs(os.path.join(thu, THU_MUC_HOC), exist_ok=True)
    ten_that = f"{THU_MUC_HOC}/ev_{mt['khoa_anh'](f)}"
    ten = ten_that + "_tam"                               # học vào bộ TẠM; đạt mới thay bộ thật -> học lại hỏng không phá
    try:                                                  # màu tốt đang có, tắt ngang không để lại file cụt
        return _hoc_va_ap_tam(f, vung, goc, mt, ev, them, thu, ten, ten_that, ph, giu)
    finally:
        for x in _DUOI_HOC:
            _xoa_khung(os.path.join(thu, ten + x))
        _xoa_khung(os.path.join(thu, "_mau_goc", os.path.basename(ten) + ".json"))


_DUOI_HOC = (".cube", ".vung.npy", ".ban_do.npy", ".ban_do.khung", ".evoto.jpg", ".json")   # .json sau cùng


def _hoc_va_ap_tam(f, vung, goc, mt, ev, them, thu, ten, ten_that, ph, giu=None):
    import loi_chinh_anh as ca
    if os.path.basename(f) in ca.RAW_DU_PHONG:
        raise HocSai("macOS không giải mã được RAW (chỉ có ảnh JPEG nhúng) – không học để khỏi sai màu")
    vung = _bo_vien_den(vung)
    bc = mt["hoc"](goc, vung, ten, thu)
    _kiem_mau(bc)                                         # học sai -> dừng ở đây, không ghi vào phiên chỉnh
    duong_cube = os.path.join(thu, ten + ".cube")
    lut, so_o = ca.sua_dao_sang(ca.doc_cube(duong_cube))
    if so_o:                                              # ô tối ra sáng ngược (hạt xám trong vùng đen)
        ca.ghi_cube(duong_cube, lut, "Hoc tu Evoto " + ten_that)
        bc["sua_dao_sang"] = so_o
    try:                                                  # bỏ chữ logo "Evoto" / dòng trạng thái khỏi khung trước các
        # bước học sau (bản đồ vùng) và khi lưu khung
        loai = ca.LOAI_CUOI
        if loai is not None:
            bc["loai_logo"] = round(float(loai.mean()) * 100, 1)
        vung = ca.xoa_diem_la(vung)
    except Exception:                                     # noqa: BLE001
        pass
    duong = os.path.join(thu, ten + ".json")
    with open(duong, encoding="utf-8") as fh:
        d = json.load(fh)
    d.update(hoc_d1=0, hoc_d2=0, hoc_d3=0, hoc_d4=0)              # nguồn là ảnh chụp màn hình: chỉ học màu & tông
    # học & áp trên CÙNG MỘT ẢNH -> dùng thẳng bảng màu đã khớp. "Áp màu 3 bước" / cân sáng / kéo da về đích là để mang
    # màu sang ẢNH KHÁC; áp lên chính ảnh vừa học thì kéo lệch (đo 256 ảnh S52 1: ΔE 3.8 -> 1.6, thêm bản đồ màu 1.4)
    d.update(hoc_chuan_hoa=0, hoc_thich_ung=0, hoc_can_sang=0)
    d["nguon_hoc"] = {"loai": "evoto", "anh": os.path.basename(f), "luc": time.strftime("%Y-%m-%d %H:%M:%S")}
    if them:
        d.update(them)
    if ev:                                                # da, dáng mặt, mắt, răng, tóc, dáng người: CHÉP THẲNG số Evoto
        import chan_dung_evoto as cde                     # vào bảng Chân dung (cùng tên, cùng thang) – Loop tự đổi khi dựng
        doi = cde.tu_evoto(ev)
        d.update(doi)
        d["evoto_thong_so"] = {k: v for k, v in ev.items() if v is not None}
        bc["thong_so_evoto"] = sum(1 for k, v in doi.items() if k.startswith("ev_") and k not in ("ev_bat", "ev_tong") and v)
    d["ev_bat"] = 1 if ev else 0
    try:                                                  # khung Evoto: để khớp lại da sau này không cần chụp lại
        cv2.imwrite(os.path.join(thu, ten + ".evoto.jpg"), vung, [cv2.IMWRITE_JPEG_QUALITY, 92])
    except Exception:                                     # noqa: BLE001
        pass
    if mt.get("khop_da"):                                 # DA THEO ẢNH EVOTO: dò thanh da của Loop cho giống ảnh Evoto
        try:
            p_da, bc_da = mt["khop_da"](goc, vung, mt["ts_tu"](d))
            d.update(p_da)
            d["hoc_da"] = {k: (float(v) if hasattr(v, "__float__") else v) for k, v in bc_da.items()}
            bc["hoc_da"] = d["hoc_da"]
        except Exception as e:                            # noqa: BLE001
            bc["hoc_da"] = {"loi": str(e)[:200]}
    if mt.get("ban_do"):                                  # sáng tối & vùng chuyển theo ảnh Evoto (sau màu + da)
        try:
            bd, bc_bd = mt["ban_do"](goc, vung, mt["ts_tu"](d))
            if bd is not None:
                np.save(os.path.join(thu, ten + ".ban_do.npy"), bd)
                try:                                      # khung của ảnh gốc lúc học (để đổi khi đổi chế độ RAW)
                    import loi_chinh_anh as _ca
                    kh = os.path.join(thu, ten + ".ban_do.khung")
                    if _ca.RAW_MAC and not _ca.RAW_SUA_ONG_KINH:
                        with open(kh, "w") as fh:
                            fh.write("khong_sua")
                    elif os.path.exists(kh):
                        os.remove(kh)
                except Exception:                         # noqa: BLE001
                    pass
                d["hoc_ban_do"] = 100
            bc["ban_do"] = bc_bd
        except Exception as e:                            # noqa: BLE001
            bc["ban_do"] = {"loi": str(e)[:200]}
    if mt.get("che_do") == "tron_bo" and mt.get("dung_cd"):
        _kiem_ket_qua(goc, vung, mt["ts_tu"](d), bc, mt)
    elif bc["de_sau"] > DE_TOI_DA:
        raise HocSai(f"màu học không khớp Evoto (lệch {bc['de_sau']} > {DE_TOI_DA}) – không áp")
    if bc.get("kiem"):
        d["kiem"] = bc["kiem"]
        if bc["kiem"].get("xem"):
            d["nguon_hoc"]["can_xem"] = True
    nay = mt["doc_phien"](f) or {}                        # bạn vừa chỉnh tay ảnh này trong lúc đang học -> giữ chỉnh tay
    if nay.get("ts") != ph.get("ts") and _co_chinh(nay, mt) and (
            not la_mau_evoto(nay["ts"]) or da_chinh_tay(nay["ts"], thu, mt)):
        return {"bo_qua": "bạn vừa chỉnh tay ảnh này trong lúc học – giữ nguyên"}
    d["lut"] = ten_that + ".cube"
    _ghi_json(duong, d)
    mau_goc = lambda t: os.path.join(thu, "_mau_goc", os.path.basename(t) + ".json")
    if os.path.exists(mau_goc(ten)):
        os.replace(mau_goc(ten), mau_goc(ten_that))
    for x in _DUOI_HOC:
        a, b = os.path.join(thu, ten + x), os.path.join(thu, ten_that + x)
        if os.path.exists(a):
            os.replace(a, b)
        elif x in (".ban_do.npy", ".ban_do.khung"):       # lần học này không có -> bỏ bản của lần trước
            _xoa_khung(b)
    mt["luu_phien"](f, gop_mau_moi(mt["ts_tu"](d), giu), None)     # [EVO-20]
    return bc


def hoc_tron_bo(f, vung, goc, mt, vung_mau=None, vung_da=None):
    import contextlib
    with mt.get("nho_mat", contextlib.nullcontext)():      # [EVO-05] phân tích mặt của tấm này một lần cho mọi khâu
        return _hoc_tron_bo(f, vung, goc, mt, vung_mau, vung_da)


def _hoc_tron_bo(f, vung, goc, mt, vung_mau=None, vung_da=None):
    """HỌC TỪ EVOTO – MỘT LẦN BẤM. Mỗi ảnh MỘT khung Evoto để nguyên như khi xuất (màu + chân dung bật), Loop làm:
      1. dò bóp hình (Loop dựng chưa màu ↔ khung) rồi GỠ khỏi khung -> cặp điểm ảnh đúng chỗ để học màu;
      2. học màu trên khung đã gỡ (hoc_va_ap) + bật Da mới (vân da, độ nét học từ ảnh Evoto xuất);
      3. học chân dung trên khung nguyên, Loop dựng với màu vừa học (hoc_chan_dung_va_ap): bóp hình + sáng tối.
    Không phải tắt / bật gì trong Evoto. Đo 03/12 (7 ảnh, so ảnh Evoto xuất): ngang cách cũ hai lượt (màu từ khung
    tắt chân dung) – da 0,90 / 0,90 ΔE, nền 1,07 / 0,98. Ảnh bạn đã chỉnh tay / có chỉnh sửa khác: giữ nguyên cả ảnh."""
    import chan_dung_hoc as cdh
    ph = mt["doc_phien"](f) or {}
    ts0 = ph.get("ts")
    if ts0 and _co_chinh(ph, mt) and co_chinh_mau_tay(ts0, mt["thu_muc_cs"](), mt):   # [EVO-20] chỉ chỉnh MÀU tay mới chặn
        if not la_mau_evoto(ts0):
            return {"bo_qua": "ảnh đã có chỉnh màu khác – giữ nguyên"}
        return {"bo_qua": "ảnh đã học từ Evoto và bạn đã chỉnh màu thêm – giữ nguyên"}
    vung_cd = None
    if vung_mau is not None:                               # [EVO-12] màu học từ khung màu, chân dung từ khung đã có da
        vung_cd, vung = vung, vung_mau
    vung = vung0 = _cat_giao_dien(_bo_vien_den(vung))
    s = max(vung.shape[:2]) / max(goc.shape[:2])
    nho = cv2.resize(goc, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else goc
    vo, bc_ok = cdh.can_ong_kinh(nho, vung)                # Evoto nắn ống kính khác Loop -> đưa về khung Loop trước
    if vo is not None:
        vung = vo
    khop = max(bc_ok.get("khop_phang", 1.0), bc_ok.get("khop_nan", 0.0))
    if khop < KHOP_HINH_TOI_THIEU:
        raise HocSai(f"không căn được khung Evoto với RAW (khớp {khop:.0%} điểm) – không áp")
    L0, ng0 = mt["dung_cd"](nho, {})
    vu, bc_go = cdh.go_bop(L0, vung, ng0)
    bc = hoc_va_ap(f, vung if vu is None else vu, goc, mt, True, None, them={"da_moi": 100})
    bc["go_bop"] = bc_go if vu is not None else {"bo_qua": bc_go}
    bc["ong_kinh"] = bc_ok
    if bc.get("bo_qua"):
        return bc
    if vung_cd is not None:
        vung = vung0 = _cat_giao_dien(_bo_vien_den(vung_cd))
        s = max(vung.shape[:2]) / max(goc.shape[:2])
        nho = cv2.resize(goc, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else goc
        vo2, _ = cdh.can_ong_kinh(nho, vung)
        vung = vung if vo2 is None else vo2
    try:                                                  # màu đã đạt & đã áp: chân dung hỏng không làm mất cả ảnh
        if vung_da is not None:                            # [EVO-16]
            vung_da = _cat_giao_dien(_bo_vien_den(vung_da))
            vd, _ = cdh.can_ong_kinh(nho, vung_da)
            vung_da = vung_da if vd is None else vd
        bc["chan_dung"] = hoc_chan_dung_va_ap(f, vung, goc, mt, vung_da)
    except Exception as e:                                # noqa: BLE001
        import traceback
        traceback.print_exc()
        bc["chan_dung"] = {"loi": str(e)[:150] or type(e).__name__}
    try:                                                  # giữ khung Evoto CHƯA nắn (hoc_lai_tu_khung học lại từ đây)
        cv2.imwrite(os.path.join(mt["thu_muc_cs"](), f"{THU_MUC_HOC}/ev_{mt['khoa_anh'](f)}.chan_dung.evoto.jpg"), vung0,
                    [cv2.IMWRITE_JPEG_QUALITY, 95])
    except Exception:                                     # noqa: BLE001
        pass
    return bc


def hoc_lai_chan_dung(f, vung, goc, mt):
    """[EVO-09] Ảnh đã học cả bộ nhưng lúc chụp Evoto chưa áp da: học lại bóp hình + sáng tối từ khung mới, GIỮ bảng màu.
    None nếu ảnh không còn màu Evoto (gọi học cả bộ)."""
    import contextlib
    import chan_dung_hoc as cdh
    ts = (mt["doc_phien"](f) or {}).get("ts")
    if not la_mau_evoto(ts) or not os.path.isfile(os.path.join(mt["thu_muc_cs"](), str(ts["lut"]))):
        return None
    if da_chinh_tay(ts, mt["thu_muc_cs"](), mt):
        return {"bo_qua": "ảnh đã học từ Evoto và bạn đã chỉnh thêm – giữ nguyên"}
    with mt.get("nho_mat", contextlib.nullcontext)():
        vung = _cat_giao_dien(_bo_vien_den(vung))
        s = max(vung.shape[:2]) / max(goc.shape[:2])
        nho = cv2.resize(goc, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else goc
        vo, ok = cdh.can_ong_kinh(nho, vung)
        if max(ok.get("khop_phang", 1.0), ok.get("khop_nan", 0.0)) < KHOP_HINH_TOI_THIEU:
            return {"chan_dung": {"loi": "không căn được khung Evoto với RAW"}}
        return {"chan_dung": hoc_chan_dung_va_ap(f, vung if vo is None else vo, goc, mt)}


def _ghi_tron_bo(bc):
    """Một dòng tóm tắt kết quả Học từ Evoto của một ảnh (danh sách đang chạy)."""
    cd = bc.get("chan_dung") or {}
    if cd.get("bo_qua"):
        t = "không có người – chỉ học màu"
    elif cd.get("loi"):
        t = "màu đã áp; chân dung chưa học: " + str(cd["loi"])
    else:
        p, L = cd.get("dich_p95_px"), cd.get("tong_L_tv")
        t = f"bóp hình p95 {p} px" + (f" · sáng tối da {L:+}" if isinstance(L, (int, float)) else "")
    if (bc.get("kiem") or {}).get("xem"):
        t = "⚠ màu khó (thiếu sáng / đèn màu) – nên xem lại · " + t
    return t


# ---------------------------------------------------------------- vòng chạy
# ---------------------------------------------------------------- tiến độ (chạy tiếp sau khi gián đoạn)
# Mỗi ảnh xong là ghi ngay ra <thư mục dự án>/evoto_tien_do.json (ghi file tạm rồi đổi tên – mất điện giữa chừng không
# hỏng file). Máy hết pin / tắt ngang / Loop Retouch bị thoát: file còn trang_thai "dang_chay" -> lần mở sau báo
# "gián đoạn" kèm báo cáo, bấm Chạy tiếp là làm nốt các ảnh chưa xong (ảnh đã xong không làm lại).
_KQ_CUOI = ("da_ap", "bo_qua", "loi", "cho_lai")
TD = {}                     # tiến độ đang chạy (rỗng khi không chạy)
_TD_KHOA = threading.Lock()
_TD_TEP = [None]


def _td_luu():
    f = _TD_TEP[0]
    if not f or not TD:
        return
    with _TD_KHOA:
        TD["cap_nhat"] = time.strftime("%Y-%m-%d %H:%M:%S")
        du_lieu = json.dumps(TD, ensure_ascii=False)
    tam = f + ".tam"
    try:
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(tam, "w", encoding="utf-8") as fh:
            fh.write(du_lieu)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tam, f)
    except OSError:
        pass


def td_ghi(giai_doan, ten, kq):
    if not TD:
        return
    with _TD_KHOA:
        TD.setdefault(giai_doan, {})[ten] = kq
    _td_luu()


def td_dat(**kw):
    if not TD:
        return
    with _TD_KHOA:
        TD.update(kw)
    _td_luu()


def doc_tien_do(tep):
    """Tiến độ đã lưu của dự án + báo cáo tóm tắt. gian_doan = lần chạy trước không kết thúc bình thường."""
    try:
        with open(tep, encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return None
    dang = (TT["dang_chay"] and TD.get("ma") == d.get("ma"))
    ds = d.get("ds") or []
    lm, hoc = d.get("lam_moi") or {}, d.get("hoc") or {}
    dem = lambda kq: sum(1 for t in ds if (hoc.get(t) or {}).get("kq") == kq)
    bc = {"tong": len(ds), "lam_moi_bat": bool(d.get("lam_moi_bat")),
          "da_lam_moi": sum(1 for t in ds if t in lm), "da_ap": dem("da_ap"), "bo_qua": dem("bo_qua"),
          "loi": dem("loi"), "cho_lai": dem("cho_lai"), "muon": dem("muon"),
          "chua_kiem_da": len(_chua_kiem_da(d)),
          "con_lai_hoc": sum(1 for t in ds if _chua_xong(hoc.get(t))),
          "con_lai_lam_moi": sum(1 for t in ds if t not in lm) if d.get("lam_moi_bat") else 0,
          "ds_loi": [{"ten": t, "ghi": (hoc.get(t) or {}).get("ghi", "")} for t in ds
                     if (hoc.get(t) or {}).get("kq") in ("loi", "cho_lai")][:200]}
    return {"ok": True, "dang_chay": dang, "trang_thai": d.get("trang_thai"), "ly_do": d.get("ly_do", ""),
            "gian_doan": d.get("trang_thai") == "dang_chay" and not dang,
            "bat_dau": d.get("bat_dau"), "cap_nhat": d.get("cap_nhat"), "giai_doan": d.get("giai_doan"),
            "che_do": (d.get("tham_so") or {}).get("che_do") or "mau", "ghi_chu": d.get("ghi_chu", ""),
            "cach": (d.get("tham_so") or {}).get("cach") or "cu",
            "dau": ds[0] if ds else "", "cuoi": ds[-1] if ds else "", "bao_cao": bc}


def doc_json_an_toan(tep):
    try:
        with open(tep, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def xoa_tien_do(tep):
    try:
        os.remove(tep)
    except OSError:
        pass


def _pin():
    """(phần trăm, đang dùng pin?) hoặc (None, False) nếu máy không có pin / không đọc được."""
    try:
        o = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=5).stdout
        import re
        m = re.search(r"(\d+)%", o)
        if not m:
            return None, False
        return int(m.group(1)), "Battery Power" in o
    except Exception:                                      # noqa: BLE001
        return None, False


def _giu_may_thuc():
    """Không cho máy / màn hình ngủ khi đang chạy (màn hình tắt thì chụp cửa sổ & bấm chuột hỏng). Tự hết khi
    Loop Retouch thoát."""
    try:
        return subprocess.Popen(["caffeinate", "-d", "-i", "-m", "-s", "-w", str(os.getpid())])
    except OSError:
        return None


class _DungAnToan(Exception):
    pass


def _kiem_an_toan(dem_treo=0):
    pt, dung_pin = _pin()
    if dung_pin and pt is not None and pt <= 10:
        raise _DungAnToan(f"Pin còn {pt}% và chưa cắm sạc – đã tạm dừng & lưu tiến độ. Cắm sạc rồi bấm Chạy tiếp.")


# [EVO-08] Evoto ì tạm thời (nặng máy, đang dựng, mất mạng một lúc): chờ rồi tự chạy tiếp, KHÔNG dừng cả lượt. Lỗi 03/12 22:33:
# 5 ảnh liền bấm phím không nhúc nhích -> lượt học 464 ảnh dừng ở ảnh 72 tới sáng.
CHO_HOI_TOI_DA = 3600.0
LOI_LAI = "Không lái được Evoto tới ảnh này"


def _lai_lai_duoc(v):
    """Ảnh lỗi chỉ vì lúc đó Evoto ì (bản cũ ghi là lỗi luôn): chạy tiếp thì thử lại."""
    return (v or {}).get("kq") == "loi" and str(v.get("ghi") or "").startswith(LOI_LAI)


def _chua_kiem_da(td):
    """[EVO-09] Ảnh đã học mà khung chụp chưa được kiểm "Evoto áp xong lớp chân dung" (ảnh không có người thì thôi)."""
    da, hoc = td.get("da") or {}, td.get("hoc") or {}
    if (td.get("tham_so") or {}).get("che_do") != "tron_bo":
        return []
    return [t for t in td.get("ds") or [] if t not in da and (hoc.get(t) or {}).get("kq") == "da_ap"]


CHO_DA_CACH = 0.3
THIEU_DA = "⚠ Evoto chưa áp xong da"
CHO_DA_VONG = (12.0, 25.0, 40.0, 60.0)   # [EVO-10] chờ da mỗi lần ghé: lượt đầu chờ ngắn rồi đi tiếp, càng về sau càng kiên nhẫn


class _UuTienDa:
    """[EVO-10] Ảnh nào Evoto đã ghi xong da thì làm trước. Dò cửa sổ 60 ảnh kế mỗi 5 s, cả danh sách mỗi 60 s."""

    def __init__(self, tep_cua):
        self.tep_cua, self.xong, self.t1, self.t2 = tep_cua, set(), -1e9, -1e9

    def loc(self, ds):
        import evoto_lop
        g = time.time()
        if g - self.t2 > 60:
            xet, self.t1, self.t2 = ds, g, g
        elif g - self.t1 > 5:
            xet, self.t1 = ds[:60], g
        else:
            xet = ()
        for x in xet:
            if x not in self.xong:
                r = evoto_lop.trang(x, self.tep_cua(x))
                if r and r["xong"]:
                    self.xong.add(x)
        return [x for x in ds if x in self.xong]


def _danh_thuc(pid, wid, ten, vt, dung):
    """[EVO-10] Giục Evoto dựng lại ảnh đứng yên: sang ảnh bên rồi quay về, "Vừa khung". Không đổi thông số nào."""
    ke = sang_anh_ke(pid, ten) or sang_anh_ke(pid, ten, ma=123)
    if ke and not dung():
        sang_anh_ke(pid, ke, ma=123)
        if ten_evoto(pid) != ten:
            _toi(pid, ten, vt, dung)
    try:
        import ax_evoto as axe
        axe.bam_nut(pid, "Vừa khung")
    except Exception:                                      # noqa: BLE001
        pass
    return ten_evoto(pid) == ten


def cho_lop_da(ten, tep, dung, toi_da, bao=None, pid=None):
    """[EVO-09] Chờ Evoto ghi xong lớp chân dung của ảnh -> ("ok", giờ ghi xong) | ("chua_da", 0) | ("khong_doc", 0) | ("dung", 0)."""
    import evoto_lop
    t0 = time.time()
    t_het, hut = t0 + toi_da, 0
    if pid and TD.get("tham_so", {}).get("cach") in ("e_r", "ba_lan"):
        pid = None                                         # [EVO-14] E → R: bảng Chân dung phải đứng yên để Evoto dựng da, không đổi bảng giục
    giuc, t_cpu, cpu = (0 if pid else 9), t0, _cpu_evoto()                 # [EVO-11]
    while not dung():
        x = evoto_lop.trang(ten, tep)
        if x is None:
            hut += 1
            if hut >= 5:                                   # sổ bận thoáng qua thì thử lại; vẫn không đọc được -> báo
                return "khong_doc", 0.0
        elif x["xong"]:
            return "ok", x["luc"]
        if time.time() > t_het:
            return ("khong_doc" if x is None else "chua_da"), 0.0
        if bao:
            bao()
        g = time.time()
        if giuc < 3 and g - t_cpu >= 1.5 + 2.0 * giuc:     # Evoto đứng yên (không dựng gì) -> đổi bảng qua lại giục; đang dựng thì để yên
            c = _cpu_evoto()
            if cpu is None or c is None or (c - cpu) / (g - t_cpu) < 0.6:
                giuc += 1
                if pid:
                    lay_day(pid)
            t_cpu, cpu = time.time(), _cpu_evoto()
        time.sleep(CHO_DA_CACH)
    return "dung", 0.0


def _khung_du_da(tep_khung, ten, tep):
    """[EVO-09] Khung đã lưu có được chụp SAU khi Evoto áp xong lớp chân dung không."""
    import evoto_lop
    x = evoto_lop.trang(ten, tep)
    try:
        return bool(x and x["xong"] and os.path.getmtime(tep_khung) >= x["luc"] + (1.0 if x["can"] else 0.0))
    except OSError:
        return False


def _chua_xong(v):
    return (v or {}).get("kq") in (None, "cho_lai") or _lai_lai_duoc(v)


def _nguoi_dung_nghi():
    """Số giây người dùng không đụng chuột / phím (0 nếu không biết)."""
    try:
        import Quartz
        return float(Quartz.CGEventSourceSecondsSinceLastEventType(Quartz.kCGEventSourceStateHIDSystemState,
                                                                   Quartz.kCGAnyInputEventType))
    except Exception:                                      # noqa: BLE001
        return 0.0


def _evoto_tinh(pid):
    """Evoto còn nhận phím? Bấm → (không đổi thì ←) xem tên ảnh có đổi không."""
    t = ten_evoto(pid)
    if not t:
        return False
    return any(sang_anh_ke(pid, t, thu=1, cho=6.0, ma=m) for m in (PHIM_PHAI, 123))


def _ngu(giay, dung):
    het = time.time() + giay
    while time.time() < het and not dung():
        time.sleep(min(0.5, max(0.0, het - time.time())))


def _cho_hoi(pid, dung, nhan, tu_luc, lai=True):
    """Chờ Evoto tỉnh lại. True = đi tiếp được; False = người dùng bấm Dừng; quá CHO_HOI_TOI_DA kể từ tu_luc -> _DungAnToan."""
    _ghi(nghen=True)                                       # hàng chờ xuất ngừng nhận ảnh mới để nhường máy cho Evoto
    try:
        k = 0
        while not dung():
            _kiem_an_toan(0)
            if tim_evoto()[0] != pid:
                raise _DungAnToan("Evoto đã thoát – đã tạm dừng & lưu tiến độ. Mở lại Evoto rồi bấm Chạy tiếp.")
            if time.time() - tu_luc > CHO_HOI_TOI_DA:
                raise _DungAnToan(f"Evoto không phản hồi suốt {CHO_HOI_TOI_DA / 60:g} phút (mất mạng / Evoto treo / đang hiện "
                                  "hộp thoại?) – đã tạm dừng & lưu tiến độ. Kiểm tra Evoto rồi bấm Chạy tiếp.")
            _ghi(buoc=f"{nhan}: Evoto chưa phản hồi – tự chờ rồi chạy tiếp ({(time.time() - tu_luc) / 60:.0f} phút)…")
            if lai and k < 3 and lay_day(pid) and _evoto_tinh(pid):   # [EVO-11] giục trước, khỏi đứng chờ
                return True
            if lai and k == 0 and _nguoi_dung_nghi() > 3:  # bị che nên ngủ: nhấc Evoto lên một nhịp
                dua_evoto_len(pid)
                time.sleep(1.0)
                if _evoto_tinh(pid):
                    return True
            _ngu(min(60.0, 10.0 * (k + 1)), dung)
            if dung():
                return False
            if k == 2 and _nguoi_dung_nghi() > 60:         # không ai dùng máy: đưa Evoto lên trước cho macOS khỏi bóp nó
                dua_evoto_len(pid)
                time.sleep(1.0)
            if not lai or _evoto_tinh(pid):
                return True
            k += 1
        return False
    finally:
        _ghi(nghen=False)


GHI_CHU_ER = ("Cách E → R: mỗi ảnh Loop mở Chỉnh màu AI, chờ thẻ phong cách xong + 2048 vàng rồi chụp MÀU; sau đó mở Chân dung, "
              "nhấn giữ con mắt để Evoto xử lý da, chờ xong rồi chụp DA. Loop dùng chuột, Evoto phải ở trước – đừng dùng chuột")


# ---------------------------------------------------------------- [EVO-12] CÁCH E → R (người dùng chỉ 04/12)
GIU_MAT = 0.9               # giây nhấn giữ con mắt
MUC_MAT = ("Sửa dạng khuôn mặt", "Chỉnh sửa toàn thân")


def _mo_bang(pid, ten, phim=None):
    """[EVO-14] Mở bảng Evoto bằng CHUỘT THẬT vào biểu tượng cột phải, chờ tới khi bảng THẬT hiện (tên bảng ở đầu cột + thanh / con mắt).
    Giá trị ô Trợ năng không dùng được: 04/12 ô Chân dung báo 1 mà màn hình chỉ có Chỉnh màu AI -> Loop bỏ qua R, Evoto không dựng da.
    Phím E / R và AXPress không chắc làm Evoto dựng da (người dùng chỉ). phim: giữ cho chỗ gọi cũ, không gửi nữa."""
    import Quartz
    import ax_evoto as axe
    for lan in range(3):
        if axe.bang_hien(pid, ten):                        # đang hiện thì không bấm: bấm lại là đóng bảng
            return True
        d = axe.tam_o_bang(pid, ten)
        if d is None or not evoto_o_truoc(pid):
            time.sleep(0.5)
            continue
        _chuot(Quartz.kCGEventMouseMoved, *d)
        time.sleep(0.12)
        if not evoto_o_truoc(pid):
            continue
        _chuot(Quartz.kCGEventLeftMouseDown, *d)
        try:
            time.sleep(0.08)
        finally:
            _chuot(Quartz.kCGEventLeftMouseUp, *d)
        t_het = time.time() + 4.0
        while time.time() < t_het:
            time.sleep(0.2)
            if axe.bang_hien(pid, ten):
                return True
    return False


def _cho_o_truoc(pid, dung):
    """Evoto phải ở trước thì mới bấm chuột: đưa lên một lần; bạn chuyển sang ứng dụng khác thì tạm chờ, không bấm nhầm."""
    if not evoto_o_truoc(pid):
        dua_evoto_len(pid)
        time.sleep(0.8)
    while not evoto_o_truoc(pid):
        if dung():
            return False
        _ghi(buoc="Tạm chờ – đưa cửa sổ Evoto lên trước để chạy tiếp (cách E → R cần chuột)")
        time.sleep(1.0)
    return not dung()


def _chup_mau_er(pid, wid, dung, toi_da, cuoi, bao=None):
    """E: thẻ phong cách (có 🔄 thì bấm) -> chờ xong + 2048 vàng -> khung MÀU. (khung, lý do) như cho_san_sang."""
    if not _cho_o_truoc(pid, dung):
        return None, "dung"
    if not _mo_bang(pid, "Chỉnh màu AI", 14):
        return chup(wid), "khong_mo_bang"
    time.sleep(0.3)
    kq = _lam_moi_mot(pid, wid, dung)
    if kq is None:
        return None, "dung"
    if kq == "khong_thay_the":
        return chup(wid), "khong_the"
    if kq.startswith("đã bấm"):
        time.sleep(1.5)                                    # để Evoto kịp chuyển sang "Đang xử lý" (2048 cũ còn hiện một nhịp)
    return cho_san_sang(pid, wid, dung, toi_da, cuoi, bao, xem_the=True)


def _giu_mat(pid, dung):
    """R: mở Chân dung, nhấn giữ con mắt từng mục rồi thả -> Evoto dựng lại da. Luôn thả chuột. Trả về số mục đã giữ (None = dừng)."""
    import Quartz
    import ax_evoto as axe
    if not _cho_o_truoc(pid, dung):
        return None
    if not _mo_bang(pid, "Chỉnh sửa chân dung", 15):
        return -1                                          # [EVO-14] bảng không hiện = Evoto chưa dựng da: không được coi là xong
    n = 0
    for muc in MUC_MAT:
        if not _cho_o_truoc(pid, dung):
            return None
        d = axe.mat_cua_muc(pid, muc)
        if d is None:
            continue
        _chuot(Quartz.kCGEventMouseMoved, *d)
        time.sleep(0.1)
        if not evoto_o_truoc(pid):
            continue
        _chuot(Quartz.kCGEventLeftMouseDown, *d)
        try:
            time.sleep(GIU_MAT)
        finally:
            _chuot(Quartz.kCGEventLeftMouseUp, *d)
        time.sleep(0.25)
        n += 1
    return n


def do_lech_khung(a, b, canh=1200):
    """[EVO-12] Hai khung chụp liền nhau của MỘT ảnh lệch nhau bao nhiêu -> (lệch góc khung lớn nhất, điểm ảnh ở cạnh 'canh', tỉ lệ điểm
    khớp). Chỉ đo phần cả khung (dịch / phóng / xoay); bóp mặt, da chỉ là vùng nhỏ nên không tính. None = không đo được (ảnh trơn)."""
    s = min(1.0, canh / max(a.shape[:2]))
    g = [cv2.cvtColor(cv2.resize(x, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for x in (a, b)]
    if a.shape != b.shape:
        return 999.0, 0.0
    orb = cv2.ORB_create(3000)
    (k1, d1), (k2, d2) = orb.detectAndCompute(g[0], None), orb.detectAndCompute(g[1], None)
    if d1 is None or d2 is None:
        return None
    m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(d1, d2)
    if len(m) < 80:
        return None
    p, q = np.float32([k1[x.queryIdx].pt for x in m]), np.float32([k2[x.trainIdx].pt for x in m])
    A, ok = cv2.estimateAffinePartial2D(p, q, ransacReprojThreshold=1.5)
    if A is None:
        return None
    h, w = g[0].shape
    c = np.float32([[0, 0], [w, 0], [0, h], [w, h]])
    return float(np.linalg.norm(c @ A[:, :2].T + A[:, 2] - c, axis=1).max()), float(ok.mean())


LECH_KHUNG_TOI_DA = 1.5


def _khung_doi_cot(a, b, canh=1200):
    """[EVO-14] Hai khung chỉ khác vì cột bảng E rộng hơn R: ảnh thu / dời đều (không xoay, khác cỡ 0,7–1,4 lần, đủ điểm khớp). Mỗi khung
    được căn riêng với RAW lúc học nên không cần trùng điểm ảnh; ảnh khác / phóng 1:1 thì False."""
    if a.shape != b.shape:
        return False
    s = min(1.0, canh / max(a.shape[:2]))
    g = [cv2.cvtColor(cv2.resize(x, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for x in (a, b)]
    tinh = cv2.absdiff(g[0], g[1]) <= 3                    # giao diện đứng yên không được tính là khớp
    che = cv2.dilate((cv2.boxFilter(tinh.astype(np.float32), -1, (25, 25)) > 0.9).astype(np.uint8) * 255, np.ones((25, 25), np.uint8))
    orb = cv2.ORB_create(6000)
    (k1, d1), (k2, d2) = orb.detectAndCompute(g[0], 255 - che), orb.detectAndCompute(g[1], 255 - che)
    if d1 is None or d2 is None:
        return False
    m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(d1, d2)
    if len(m) < 80:
        return False
    A, ok = cv2.estimateAffinePartial2D(np.float32([k1[x.queryIdx].pt for x in m]), np.float32([k2[x.trainIdx].pt for x in m]),
                                        ransacReprojThreshold=3.0, maxIters=10000)
    if A is None:
        return False
    ti = float(np.hypot(A[0, 0], A[1, 0]))
    q = np.float32([k1[x.queryIdx].pt for x in m])[ok.ravel() > 0]
    if len(q) < 60 or np.ptp(q[:, 0]) < canh * 0.2 or np.ptp(q[:, 1]) < canh * 0.12:   # chỉ khớp một góc (chữ giao diện)
        return False
    return 0.7 <= ti <= 1.4 and (abs(ti - 1) > 0.01 or np.abs(A[:, 2]).max() > 8) and abs(np.degrees(np.arctan2(A[1, 0], A[0, 0]))) < 0.5 and int(ok.sum()) >= 60


def _tep_da(tep_khung):
    return tep_khung[:-4] + ".da.jpg"


def _tep_bop():
    return (_TD_TEP[0] or os.path.join(tempfile.gettempdir(), "evoto")) + ".thong_so_evoto.json"


CHO_DA_3 = 90.0             # giây chờ tối đa Evoto dựng da MỘT lần chụp (dấu hiện là chụp liền); quá thì để cuối lượt, không đứng mãi


def _mo_bang_mau(pid):
    """Hình 1: bấm Điều chỉnh màu TRƯỚC, rồi Chỉnh màu AI – cả hai bảng cùng hiện."""
    return _mo_bang(pid, "Điều chỉnh màu") and _mo_bang(pid, "Chỉnh màu AI")


def _cho_da_3(pid, wid, ten, tep, dung, toi_da, cuoi, ma_cu, nhan):
    """Chờ ô dải ảnh sáng + 2048 vàng + sổ Evoto ghi xong da (nếu đọc được) rồi chụp ngay. ma_cu: mã lần chỉnh trước khi đổi thanh."""
    import evoto_lop
    t_het, t_doi = time.time() + CHO_DA_3, time.time() + 5.0
    while not dung():
        _ghi(buoc=nhan)
        x = evoto_lop.trang(ten, tep)
        if ma_cu and x and x.get("ma") == ma_cu and time.time() < t_doi:   # Evoto chưa kịp ghi lần chỉnh mới: dấu đang thấy là của lần trước
            time.sleep(0.3)
            continue
        kq, luc = cho_lop_da(ten, tep, dung, max(1.0, t_het - time.time()))
        if kq == "dung":
            return None, "dung"
        if kq == "chua_da":
            return None, "chua_da"
        if kq == "khong_doc":                              # không có sổ: dựa vào dấu trên màn hình, thêm vài giây cho chắc
            time.sleep(6.0)
        else:
            time.sleep(max(0.0, min(1.0, luc + 1.0 - time.time())))
        a, ly = cho_san_sang_dai(pid, wid, dung, toi_da, cuoi, nhay=False, cho_ket=60.0)
        if ly != "ok" or kq == "khong_doc":
            return a, ly
        y = evoto_lop.trang(ten, tep)
        if y and y["xong"] and y["luc"] == luc:
            return a, "ok"
        if time.time() > t_het:
            return None, "chua_da"
    return None, "dung"


def _chup_ba_lan(pid, wid, ten, tep, dung, toi_da, cuoi, nhan):
    """[EVO-16] Quy trình người dùng: (1) MÀU – hai bảng màu mở; (2) DA – bảng Chân dung, thanh bóp hình tạm về 0; (3) BÓP – trả thanh cũ.
    Mỗi lần: ô sáng + 2048 vàng hiện là chụp, chưa hiện thì chờ. -> (khung 3, lý do, khung màu, khung da | None, ghi chú)."""
    import evoto_bop as eb
    import evoto_lop
    if not _cho_o_truoc(pid, dung):
        return None, "dung", None, None, ""
    if not _mo_bang_mau(pid):
        return None, "khong_mo_bang", None, None, ""
    _ghi(buoc=f"{nhan}: 1/3 màu {ten}…")
    mau, ly = cho_san_sang_dai(pid, wid, dung, toi_da, cuoi, nhay=False, cho_ket=60.0)
    if mau is None or ly != "ok":
        return mau, ly if mau is not None else "dung", None, None, ""
    if not _cho_o_truoc(pid, dung):
        return None, "dung", None, None, ""
    if not _mo_bang(pid, "Chỉnh sửa chân dung"):
        return None, "khong_mo_bang", None, None, ""
    da, ghi, so, doi = None, "", None, False
    try:
        try:
            so = eb.chup_so(pid)
            doi = bool(eb.khac_0(so))
        except eb.KhongDat as e:
            ghi = f"không tách được lớp bóp hình ({e})"
        if doi and not dung():
            ma = (evoto_lop.trang(ten, tep) or {}).get("ma")
            try:
                eb.ve_khong(pid, ten, so, _tep_bop())
                da, ly = _cho_da_3(pid, wid, ten, tep, dung, toi_da, None, ma, f"{nhan}: 2/3 da (thanh bóp hình về 0) {ten}…")
            except eb.KhongDat as e:
                ghi, doi = f"không tách được lớp bóp hình ({e})", False
    except eb.KhongTra as e:                               # ve_khong tự trả lại mà không khớp
        raise _DungAnToan(f"⚠ {ten}: chưa trả đúng thông số Evoto – {e}. Số cũ lưu ở {_tep_bop()}")
    finally:
        if os.path.isfile(_tep_bop()) and so is not None and doi:
            ma = (evoto_lop.trang(ten, tep) or {}).get("ma")
            if ten_evoto(pid) != ten:
                raise _DungAnToan(f"⚠ Evoto đã chuyển khỏi {ten} khi thanh bóp hình còn ở 0 – mở lại {ten} rồi bấm Chạy tiếp, Loop sẽ trả lại")
            try:
                eb.tra_lai(pid, so, _tep_bop())
            except eb.KhongTra as e:
                raise _DungAnToan(f"⚠ {ten}: chưa trả đúng thông số Evoto – {e}. Số cũ lưu ở {_tep_bop()}")
    if dung():
        return None, "dung", None, None, ""
    if doi and (da is None or ly != "ok"):
        return da, ly, None, None, ghi
    khung, ly = _cho_da_3(pid, wid, ten, tep, dung, toi_da, None, ma if doi else None, f"{nhan}: 3/3 bóp dáng {ten}…")
    if khung is None and ly == "ok":
        ly = "chua_da"
    return khung, ly, mau, da, ghi


def _tra_lai_lan_truoc(pid, vt, dung):
    """Lượt trước sập khi thanh bóp hình đang ở 0: về đúng ảnh, trả lại rồi mới làm tiếp."""
    import evoto_bop as eb
    x = doc_json_an_toan(_tep_bop())
    if not x:
        return
    _ghi(buoc=f"Trả lại thông số Evoto của {x['ten']} (lượt trước dừng giữa chừng)…")
    if not _toi(pid, x["ten"], vt, dung) or not _cho_o_truoc(pid, dung) or not _mo_bang(pid, "Chỉnh sửa chân dung"):
        raise _DungAnToan(f"⚠ Chưa về được {x['ten']} để trả thông số bóp hình – mở ảnh đó trong Evoto rồi bấm Chạy tiếp")
    try:
        eb.mo_muc(pid)
        eb.tra_lai(pid, x["so"], _tep_bop())
    except eb.KhongTra as e:
        raise _DungAnToan(f"⚠ {x['ten']}: chưa trả đúng thông số Evoto – {e}")


def _tep_mau(tep_khung):
    return tep_khung[:-4] + ".mau.jpg"


GHI_CHU_DAI = ("Cách theo dải ảnh Evoto: Loop không bấm làm mới phong cách – chụp ảnh nào Evoto đã áp xong (ô sáng trên "
               "dải ảnh + 2048 vàng); ảnh còn tối / vòng xoay thì chờ hoặc quay lại sau (học song song với Evoto)")


def bat_dau(so_anh, cho, i0, mt, ghi_de=False, lam_moi=False, tiep_tuc=False, lam_lai_loi=False, cach=None, hoc_lai_cd=False,
            cho_da=None, ds_i=None):
    """mt: các hàm của Loop Retouch – tep_i, doc_anh, doc_phien, luu_phien, khoa_anh, hoc, ts_tu, thu_muc_cs,
    vi_tri_ten, tep_tien_do. lam_moi=True: TRỌN GÓI = (1) bấm làm mới phong cách AI cả lượt rồi (2) học màu.
    tiep_tuc=True: đọc tiến độ đã lưu và làm nốt các ảnh chưa xong (bỏ qua so_anh, i0).
    cach: cách biết Evoto đã xong một ảnh – "cu" (mặc định): Học từ Evoto bấm làm mới 🔄 phong cách AI từng ảnh trước,
    rồi chụp khi dòng trạng thái là 2048 vàng; "dai_anh": theo dải ảnh Evoto, không bấm làm mới, chụp ảnh nào đã áp xong
    (ô sáng + 2048 vàng) trong lúc Evoto còn áp các ảnh sau (cho_san_sang_dai). None khi chạy tiếp = giữ cách cũ của lượt."""
    with _KHOA:
        if TT["dang_chay"] or LM["dang_chay"]:
            return {"ok": False, "loi": "Đang chạy việc khác với Evoto"}
    pid, wid = tim_evoto()
    if not wid:
        return {"ok": False, "loi": "Không thấy cửa sổ Evoto – hãy mở Evoto ở chế độ Tinh chỉnh"}
    if not co_quyen_tro_nang():
        return {"ok": False, "loi": "Loop Retouch chưa có quyền Trợ năng (để bấm phím trong Evoto)", "quyen": "tro_nang"}
    thu = chup(wid)
    if thu is None or float(thu.std()) < 1.0:
        return {"ok": False, "loi": "Không chụp được cửa sổ Evoto – cần quyền Ghi màn hình", "quyen": "ghi_man_hinh"}
    tep_td = mt["tep_tien_do"]()
    if tiep_tuc:
        try:
            with open(tep_td, encoding="utf-8") as fh:
                td = json.load(fh)
        except (OSError, ValueError):
            return {"ok": False, "loi": "Không có tiến độ đã lưu để chạy tiếp"}
        td.update(trang_thai="dang_chay", ly_do="", so_lan_chay=int(td.get("so_lan_chay", 1)) + 1,
                  lam_lai_loi=bool(lam_lai_loi))
        if cach in ("cu", "dai_anh", "e_r", "ba_lan"):            # bạn đổi cách ngay lúc chạy tiếp
            td.setdefault("tham_so", {})["cach"] = cach
        if hoc_lai_cd:                           # [EVO-09] học lại CHÂN DUNG (giữ màu) các ảnh học khi chưa kiểm lớp da
            ds_cd = _chua_kiem_da(td)
            if not ds_cd:
                return {"ok": False, "loi": "Không còn ảnh nào cần học lại chân dung"}
            td["chi_cd"] = sorted(set(td.get("chi_cd") or []) | set(ds_cd))
            for x in ds_cd:
                td["hoc"][x] = {"kq": "cho_lai", "ghi": "chờ học lại chân dung (giữ màu)"}
    else:
        if mt["tep_i"](i0) is None:
            return {"ok": False, "loi": "Mở trong Loop Retouch đúng ảnh đang hiện trong Evoto rồi bấm Bắt đầu"}
        ds = [os.path.basename(mt["tep_i"](k)) for k in (list(ds_i)[:int(so_anh)] if ds_i else range(i0, i0 + int(so_anh))) if mt["tep_i"](k)]
        td = {"ma": f"{time.time():.0f}", "trang_thai": "dang_chay", "bat_dau": time.strftime("%Y-%m-%d %H:%M:%S"),
              "ds": ds, "lam_moi_bat": bool(lam_moi), "giai_doan": "lam_moi" if lam_moi else "hoc",
              "tham_so": {"cho": float(min(120.0, max(5.0, cho))), "ghi_de": bool(ghi_de),
                          "hoc_da": bool(mt.get("khop_da")), "thong_so": bool(mt.get("thong_so")),
                          "che_do": mt.get("che_do") or "mau", "cach": cach if cach in ("dai_anh", "e_r", "ba_lan") else "cu"},
              "lam_moi": {}, "hoc": {}, "so_lan_chay": 1}
    if cho_da is not None:
        td.setdefault("tham_so", {})["cho_da"] = bool(cho_da)
    tron = mt.get("che_do") == "tron_bo"
    if (td.get("tham_so") or {}).get("cach") == "dai_anh":   # CÁCH MỚI: không bấm làm mới phong cách
        if not o_dai_anh(pid, wid):
            return {"ok": False, "loi": "Không đọc được dải ảnh Evoto (hàng ảnh nhỏ ở đáy cửa sổ) – mở Evoto ở thẻ Tinh "
                                        "chỉnh, để dải ảnh hiện rồi bấm lại (hoặc chọn cách cũ)"}
        td["lam_moi_bat"] = False
        td["giai_doan"] = "hoc"
        td["ghi_chu"] = GHI_CHU_DAI
    elif (td.get("tham_so") or {}).get("cach") == "ba_lan":   # [EVO-16]
        if not o_dai_anh(pid, wid):
            return {"ok": False, "loi": "Không đọc được dải ảnh Evoto – mở Evoto ở thẻ Tinh chỉnh, để dải ảnh hiện rồi bấm lại"}
        td["lam_moi_bat"] = False
        td["giai_doan"] = "hoc"
        td["ghi_chu"] = ("Cách 3 lần chụp: màu → da (thanh bóp hình tạm về 0) → trả thanh cũ, chụp bóp dáng. Loop dùng chuột, Evoto phải ở "
                         "trước – đừng dùng chuột, bàn phím")
    elif (td.get("tham_so") or {}).get("cach") == "e_r":   # [EVO-12]
        if not _thay_the_phong_cach(pid, wid, thu):
            return {"ok": False, "loi": "Không thấy thẻ phong cách AI đang chọn (vd. Trung Tính, tên chữ vàng) – trong Evoto mở "
                                        "Chỉnh màu AI (phím E) → Phong cách AI, chọn thẻ và để thẻ hiện rồi bấm lại"}
        td["lam_moi_bat"] = False
        td["giai_doan"] = "hoc"
        td["ghi_chu"] = GHI_CHU_ER
    elif tron and not tiep_tuc:                  # Học từ Evoto: có thẻ Phong cách AI -> làm mới trước khi chụp (khung
        td["lam_moi_bat"] = co_the = _thay_the_phong_cach(pid, wid, thu)   # chưa áp phong cách lệch màu ảnh xuất)
        td["giai_doan"] = "lam_moi" if co_the else "hoc"
        td["ghi_chu"] = "" if co_the else "Không thấy thẻ Phong cách AI đang chọn trong Evoto – bỏ qua bước làm mới phong cách"
    elif td.get("lam_moi_bat") and len(td.get("lam_moi") or {}) < len(td["ds"]) and \
            not (_thay_the_phong_cach(pid, wid, thu) if tron else tim_the_chon(thu) is not None):
        return {"ok": False, "loi": "Không thấy thẻ phong cách AI đang chọn (tên chữ vàng) – mở Chỉnh màu AI → Phong cách "
                                    "AI trong Evoto, chọn phong cách và để thẻ hiện trên màn hình"}
    hoc_ = td.get("hoc") or {}
    can = [x for x in td["ds"] if (hoc_.get(x) or {}).get("kq") in (None, "cho_lai", "loi")] if tiep_tuc else td["ds"]
    loi = kiem_tra_truoc(pid, can, mt) if can else []
    if loi:
        return {"ok": False, "loi": "Chưa đủ điều kiện để chạy: " + " · ".join(loi)}
    with _TD_KHOA:
        TD.clear()
        TD.update(td)
    _TD_TEP[0] = tep_td
    _td_luu()
    with _KHOA:
        TT.update(dang_chay=True, dung=False, buoc="Bắt đầu", tong=len(td["ds"]), da_chup=0, da_ap=0, ds=[], loi="",
                  lech=0, phien=TT["phien"] + 1, muon=0, ghi_chu=td.get("ghi_chu", ""))
    mt = dict(mt, i0=0, che_do=(td.get("tham_so") or {}).get("che_do") or "mau")
    threading.Thread(target=_chay, args=(pid, wid, mt), daemon=True, name="lay_mau_evoto").start()
    return {"ok": True, "tong": len(td["ds"]), "che_do": mt["che_do"]}


def _thay_the_phong_cach(pid, wid, anh):
    """Evoto có dùng Phong cách AI không (thẻ đang chọn – tên chữ vàng)? Chưa thấy thì mở bảng "Chỉnh màu AI" (chỉ đổi
    bảng đang hiện, không đổi thông số ảnh) rồi tìm lại."""
    if anh is not None and tim_the_chon(anh) is not None:
        return True
    try:
        import ax_evoto as axe
        if not axe.chon_bang(pid, "Chỉnh màu AI"):
            return False
    except Exception:                                      # noqa: BLE001
        return False
    for _ in range(8):
        time.sleep(0.4)
        if tim_the_chon(chup(wid)) is not None:
            return True
    return False


def _toi(pid, ten, vt, dung, lech=None):
    """Đưa Evoto tới ảnh 'ten': ảnh kế tiếp thì bấm → một lần, xa hơn thì lái theo tên."""
    hien = ten_evoto(pid)
    if hien == ten:
        return True
    if hien and vt(hien) is not None and vt(ten) == vt(hien) + 1:
        moi = sang_anh_ke(pid, hien)
        if moi == ten:
            return True
        if moi and lech:                                   # bấm → mà ra ảnh khác: Evoto xếp khác thứ tự dự án
            lech()
            return False
    return toi_ten(pid, ten, vt, dung, lech)


def _chay(pid, wid, mt):
    dung_ = lambda: TT["dung"]
    vt = mt.get("vi_tri_ten") or (lambda t: None)
    may = _giu_may_thuc()
    ly_do_dung = ""
    duong = _DuongDi(pid, vt, dung_, mt.get("ds_tep"))
    tron = mt.get("che_do") == "tron_bo"
    # chụp nhanh hơn học: giữ tối đa 4 khung chờ (~20 MB/khung). Học từ Evoto: khung lưu đĩa -> hàng chờ không giới hạn,
    # chụp hết lượt không phải chờ học (Evoto rảnh sau ~2 s/ảnh, học chạy nền tiếp)
    hang = queue.Queue(maxsize=0 if tron else 4)
    if tron:
        mt["chup_xong"] = threading.Event()
    tho = None
    try:
        ds = list(TD["ds"])
        cho = float(TD["tham_so"]["cho"])
        ba = TD["tham_so"].get("cach") == "ba_lan"                  # [EVO-16]
        er = ba or TD["tham_so"].get("cach") == "e_r"               # [EVO-12]
        theo_dai = TD["tham_so"].get("cach") == "dai_anh"          # cách mới: theo dải ảnh Evoto (xem cho_san_sang_dai)
        # ======== giai đoạn 1: làm mới phong cách AI (cần chuột thật -> Evoto phải ở trước)
        if TD.get("lam_moi_bat"):
            con = [t for t in ds if t not in TD.get("lam_moi", {})]
            if con:
                td_dat(giai_doan="lam_moi")
                dua_evoto_len(pid)
                time.sleep(0.8)
                cho_lam, k = list(con), -1
                while cho_lam:
                    k += 1
                    if dung_():
                        break
                    _kiem_an_toan(0)
                    while not evoto_o_truoc(pid) and not dung_():
                        _ghi(buoc="Làm mới phong cách AI: tạm dừng – đưa cửa sổ Evoto lên trước để chạy tiếp")
                        time.sleep(1.0)
                    _ghi(buoc=f"Giai đoạn 1/2 – làm mới phong cách AI {len(ds) - len(con) + k + 1}/{len(ds)}…")
                    ten, duoc = duong.ke_tiep(cho_lam)
                    if dung_():
                        break
                    if ten is None:
                        for x in cho_lam:
                            td_ghi("lam_moi", x, "loi: không thấy ảnh này trong dải ảnh Evoto")
                        break
                    cho_lam.remove(ten)
                    _ghi(buoc=f"Giai đoạn 1/2 – làm mới phong cách AI {len(ds) - len(con) + k + 1}/{len(ds)}: {ten}")
                    if not duoc:
                        td_ghi("lam_moi", ten, "loi: không lái được Evoto tới ảnh này")
                        continue
                    kq = _lam_moi_mot(pid, wid, dung_)
                    if kq is None:
                        break
                    if kq == "khong_thay_the":
                        raise _DungAnToan("Không thấy thẻ phong cách AI đang chọn trong Evoto – đã tạm dừng & lưu "
                                          "tiến độ. Mở lại Chỉnh màu AI → Phong cách AI rồi bấm Chạy tiếp.")
                    td_ghi("lam_moi", ten, kq)
            if dung_():
                raise _DungAnToan("")
        # ======== giai đoạn 2: học màu (chạy nền – phím gửi thẳng vào Evoto, chụp riêng cửa sổ)
        td_dat(giai_doan="hoc")
        tho = threading.Thread(target=_tho_hoc, args=(hang, mt, bool(TD["tham_so"]["ghi_de"])), daemon=True,
                               name="hoc_evoto")
        tho.start()
        LY_DO = {"dang_xu_ly": f"Evoto còn “Đang xử lý…” sau {cho:g} s", "chua_ap": "thẻ phong cách AI còn vòng 🔄 (chưa áp)",
                 "khong_doi": "Evoto chưa đổi ảnh",
                 "cho_evoto": "Evoto chưa áp xong ảnh này (ô tối + vòng xoay trên dải ảnh) – chụp các ảnh đã xong trước",
                 "ket": f"Evoto chưa áp xong ảnh này (dải ảnh đứng yên {CHO_KET / 60:g} phút)"}
        LY_DO["khong_mo_bang"] = "không mở được bảng của Evoto"
        LY_DO["lech_khung"] = "khung màu và khung da lệch nhau (Evoto bị phóng / kéo ảnh giữa chừng)"
        LY_DO["khong_the"] = "không thấy thẻ phong cách AI đang chọn"
        LY_DO["chua_da"] = "Evoto chưa áp xong lớp chân dung / da"
        kiem_da = mt.get("che_do") in ("chan_dung", "tron_bo") and (er or TD["tham_so"].get("cho_da", True))   # [EVO-09] [EVO-14] E → R luôn chờ da
        dem_ket = dem_da = 0
        bo_sot, uu = [], _UuTienDa(lambda t: mt["tep_i"](vi_tri(t)))   # [EVO-10]
        nhom_dat, nhom_hong = set(), {}
        vi_tri = lambda ten: vt(ten) if vt(ten) is not None else 0
        hoc = TD.get("hoc", {})
        lam = (None, "cho_lai", "loi") if TD.get("lam_lai_loi") else (None, "cho_lai")
        con = [t for t in ds if (hoc.get(t) or {}).get("kq") in lam or _lai_lai_duoc(hoc.get(t))]
        if os.path.isfile(_tep_bop()):                     # [EVO-16]
            _tra_lai_lan_truoc(pid, vt, dung_)
        if tron:                                           # khung đã chụp ở lần trước (thoát khi đang học) -> học từ đĩa
            co_san = [t for t in con if os.path.isfile(_tep_khung(mt, t)) and (not er or os.path.isfile(_tep_mau(_tep_khung(mt, t))))]
            if kiem_da:                                    # [EVO-09] khung chụp lúc da chưa áp xong -> chụp lại (ghi đè khung cũ)
                tep_cua = lambda t: mt["tep_i"](vi_tri(t))
                co_san = [t for t in co_san if t in (TD.get("da") or {}) or _khung_du_da(_tep_khung(mt, t), t, tep_cua(t))]
                for t in co_san:
                    td_ghi("da", t, 1)
            for t in co_san:
                hang.put(("khung", vi_tri(t), _tep_khung(mt, t), None, {}, t))
            con = [t for t in con if t not in co_san]
        truoc, cuoi, dem_treo, lam_lai = None, None, 0, []
        tu_luc, hut, soat = 0.0, {}, False                 # [EVO-08] lúc Evoto bắt đầu ì; số lần hụt từng ảnh; đã dò lại cả dải
        for vong, (ds_vong, toi_da) in enumerate(((con, cho),) + ((None, cho * 3),) * (len(CHO_DA_VONG) - 1 if kiem_da else 1)):
            if vong >= 1:
                ds_vong, lam_lai, dem_da = list(lam_lai), [], 0
                if truoc is not None:                      # đẩy khung còn chờ trước khi lái Evoto đi xa
                    hang.put(("khung", truoc[0], truoc[1], None, truoc[2], truoc[3]))
                    truoc = None
            cho_lam, k = list(ds_vong), -1
            while cho_lam:
                k += 1
                if dung_():
                    break
                _kiem_an_toan()
                if dem_treo >= 5:                          # [EVO-08] 5 ảnh liền chưa dựng xong: nghỉ rồi làm tiếp
                    if not _cho_hoi(pid, dung_, "Học từ Evoto", tu_luc, lai=False):
                        break
                    dem_treo = 4
                viec = "chụp" if tron else ("học chân dung" if mt.get("che_do") == "chan_dung" else "học màu")
                nhan = (f"Giai đoạn 2/2 – " if TD.get("lam_moi_bat") else "") + \
                    (f"{viec} {k + 1}/{len(ds_vong)}" if vong == 0 else f"quay lại ảnh chưa xong {k + 1}/{len(ds_vong)}")
                _ghi(buoc=f"{nhan}…")
                co = uu.loc(cho_lam) if kiem_da and not er else []    # [EVO-10] có ảnh xong da -> làm trước, không đứng chờ
                ten, duoc = duong.ke_tiep(co or cho_lam)
                if ten is None and co and not dung_():
                    ten, duoc = duong.ke_tiep(cho_lam)
                if dung_():
                    break
                if ten is None and not soat:               # [EVO-08] Evoto ì giữa lúc dò cũng ra "không thấy": dò lại một lần
                    soat = True
                    if not _cho_hoi(pid, dung_, nhan, time.time()):
                        break
                    duong = _DuongDi(pid, vt, dung_, mt.get("ds_tep"))
                    continue
                if ten is None:
                    for x in cho_lam:
                        _dong(vi_tri(x), n=vi_tri(x) + 1, ten=x, trang_thai="loi",
                              ghi="Không thấy ảnh này trong dải ảnh Evoto (Evoto đang lọc ảnh / khác dự án?)")
                    break
                _ghi(buoc=f"{nhan}: {ten}")
                if not duoc:                               # [EVO-08] chờ Evoto tỉnh rồi thử lại; hụt 2 lần thì để cuối lượt
                    hut[ten] = hut.get(ten, 0) + 1
                    tu_luc = tu_luc or time.time()
                    if hut[ten] % 2 == 0:
                        cho_lam.remove(ten)
                        if vong == 0:
                            lam_lai.append(ten)
                        _dong(vi_tri(ten), n=vi_tri(ten) + 1, ten=ten, trang_thai="cho_lai" if vong == 0 else "loi",
                              ghi=LOI_LAI + " – sẽ quay lại sau" if vong == 0 else "Thử nhiều lần vẫn không tới được ảnh này trong Evoto")
                    if not _cho_hoi(pid, dung_, nhan, tu_luc):
                        break
                    duong = _DuongDi(pid, vt, dung_, mt.get("ds_tep"))   # quên kết luận sai lúc Evoto ì (khác thứ tự…)
                    continue
                cho_lam.remove(ten)
                soat = False
                if not dem_treo:
                    tu_luc = 0.0
                if mt.get("che_do") in ("chan_dung", "tron_bo"):   # ảnh dọc ngay sau khi chuyển có lúc giữ mức phóng của ảnh
                    try:                                   # ngang -> tràn khung; bấm "Vừa khung" cho trọn ảnh
                        import ax_evoto as _axe
                        _axe.bam_nut(pid, "Vừa khung")
                    except Exception:                      # noqa: BLE001
                        pass
                t_chup, cuoi_ = time.time(), cuoi
                giuc = thieu_da = False
                khung_mau = khung_da = None
                ghi_ba = ""
                if ba:                                     # [EVO-16]
                    khung, ly_do, khung_mau, khung_da, ghi_ba = _chup_ba_lan(pid, wid, ten, mt["tep_i"](vi_tri(ten)), dung_, toi_da, cuoi, nhan)
                    if ly_do == "ok" and ten_evoto(pid) != ten:
                        ly_do = "khong_doi"
                    if ghi_ba:
                        _ghi(ghi_chu=f"⚠ {ten}: {ghi_ba} – học bằng 2 khung")
                elif er:                                     # [EVO-12] E: lấy màu trước; R: giữ con mắt cho Evoto xử lý da
                    _ghi(buoc=f"{nhan}: E – chờ phong cách xong, lấy màu {ten}…")
                    khung, ly_do = _chup_mau_er(pid, wid, dung_, toi_da, cuoi)
                    if khung is None:
                        break
                    if ly_do == "ok":
                        khung_mau = khung
                        _ghi(buoc=f"{nhan}: R – giữ con mắt, chờ Evoto xử lý da {ten}…")
                        n_mat = _giu_mat(pid, dung_)
                        if n_mat is None:
                            break
                        if n_mat < 0:
                            ly_do = "khong_mo_bang"
                        if ten_evoto(pid) != ten:
                            ly_do = "khong_doi"
                    cuoi_ = None
                for lan in range(0 if ba else 6 if not er or ly_do == "ok" else 0):
                    if theo_dai:                               # lượt đầu: ảnh chưa xong mà ảnh sau đã xong -> làm ảnh sau trước
                        khung, ly_do = cho_san_sang_dai(
                            pid, wid, dung_, toi_da, cuoi_, nhay=(vong == 0), cho_ket=20.0 if kiem_da and (dem_ket >= 1 or vong == 0) else CHO_KET,
                            bao=lambda loai="xu_ly": _ghi(buoc=f"{nhan}: " + (
                                f"Evoto chưa áp xong {ten} (ô tối + vòng xoay) – chờ Evoto, ảnh đã chụp vẫn học song song…"
                                if loai == "cho" else f"Evoto đang xử lý {ten} – chờ tối đa {toi_da:g} s…")))
                    else:
                        khung, ly_do = cho_san_sang(pid, wid, dung_, toi_da, cuoi_, xem_the=not er,
                                                    bao=lambda: _ghi(buoc=f"{nhan}: Evoto đang xử lý {ten} – chờ tối đa {toi_da:g} s…"))
                    if khung is None or ly_do != "ok" or not kiem_da:
                        break
                    kq_da, luc_da = cho_lop_da(                # [EVO-09] dải ảnh + 2048 chỉ nói màu đã xong, da tới sau vài giây
                        ten, mt["tep_i"](vi_tri(ten)), dung_, 5.0 if dem_da >= 20 else CHO_DA_VONG[vong],
                        bao=lambda: _ghi(buoc=f"{nhan}: chờ Evoto áp xong chân dung / da {ten}…"), pid=pid)
                    if kq_da == "khong_doc":                   # [EVO-10] không có sổ để kiểm: chờ thêm rồi chụp lại, báo, đi tiếp
                        if thieu_da:
                            break
                        thieu_da = True
                        _ghi(ghi_chu="⚠ Không đọc được sổ Evoto của một số ảnh: Loop chờ thêm 8 s rồi chụp, ghi vào danh sách xem lại")
                        for _ in range(27):
                            if dung_():
                                break
                            time.sleep(0.3)
                        cuoi_ = None
                        continue
                    if kq_da == "chua_da" and vong >= 2 and dem_da < 20 and not giuc:   # đứng yên lâu -> giục Evoto rồi chờ lần nữa
                        giuc = True
                        _ghi(buoc=f"{nhan}: giục Evoto dựng lại {ten}…")
                        if _danh_thuc(pid, wid, ten, vt, dung_):
                            t_chup, cuoi_ = time.time(), None
                            continue
                    if kq_da != "ok":
                        ly_do = kq_da
                        if kq_da == "chua_da" and vong == len(CHO_DA_VONG) - 1:
                            ly_do, thieu_da = "ok", True       # hết cách: vẫn học màu, ghi vào danh sách cần học lại chân dung
                        break
                    if luc_da + 1.0 <= t_chup:                 # da xong trước khi bắt đầu chụp khung này -> khung dùng được
                        break
                    ly_do = "chua_da"                          # vừa xong: cho Evoto vẽ lên màn hình rồi chụp lại
                    time.sleep(max(0.0, min(3.0, luc_da + 1.2 - time.time())))
                    t_chup, cuoi_ = time.time(), None
                if (khung is None and not (ba and ly_do != "ok")) or ly_do == "dung":   # [EVO-16] 3 lần: chưa xong da -> để quay lại, không ngắt lượt
                    break
                # [EVO-15] không so hai khung E / R với nhau: cột E rộng hơn R và Evoto bóp dáng (DSC06354: 18,79 px) nên ảnh đúng cũng "lệch" –
                # 04/12 10:13 loại nhầm 3/5. Mỗi khung đã được căn riêng với RAW và có cổng khớp hình / lệch màu lúc học.
                if khung_mau is not None and ly_do == "ok":    # bảng Chân dung phải còn hiện lúc chụp
                    import ax_evoto as _axe2
                    if not _axe2.bang_hien(pid, "Chỉnh sửa chân dung"):
                        ly_do = "khong_mo_bang"
                if ten_evoto(pid) != ten and kiem_da:          # giục xong không về đúng ảnh -> không dùng khung này
                    ly_do = "khong_doi"
                khung = cat_vung_xem(khung, wid, pid)
                if ly_do != "ok":
                    if ly_do == "dang_xu_ly":
                        dem_treo += 1
                        tu_luc = tu_luc or time.time()
                    dem_ket += 1 if ly_do == "ket" else 0
                    if dem_ket >= 3 and not kiem_da:
                        raise _DungAnToan("Evoto không áp xong thêm ảnh nào (3 ảnh liền, mỗi ảnh chờ tới khi dải ảnh đứng "
                                          f"yên {CHO_KET / 60:g} phút) – đã tạm dừng & lưu tiến độ. Kiểm tra Evoto (còn "
                                          "đang áp phong cách? mất mạng?) rồi bấm Chạy tiếp.")
                    dem_da = dem_da + 1 if ly_do == "chua_da" else dem_da
                    if dem_da == 5:                        # [EVO-10] báo nhưng KHÔNG dừng
                        _ghi(ghi_chu="⚠ 5 ảnh liền Evoto chưa áp xong da – Loop vẫn chạy: làm ảnh đã xong trước, ảnh chậm quay lại sau")
                    if vong == 0 or (ly_do in ("chua_da", "khong_doi", "ket", "lech_khung", "khong_mo_bang") and kiem_da and vong < len(CHO_DA_VONG) - 1):
                        lam_lai.append(ten)
                        _dong(vi_tri(ten), n=vi_tri(ten) + 1, ten=ten, trang_thai="cho_lai",
                              ghi=LY_DO.get(ly_do, ly_do) + " – sẽ quay lại sau")
                    else:
                        _dong(vi_tri(ten), n=vi_tri(ten) + 1, ten=ten, trang_thai="loi",
                              ghi=LY_DO.get(ly_do, ly_do).replace(f"{cho:g} s", f"{toi_da:g} s") + " – đã bỏ qua")
                    continue
                dem_treo = dem_ket = 0
                if thieu_da:                               # [EVO-10]
                    bo_sot.append(ten)
                    if ten in (TD.get("chi_cd") or ()):    # đã có màu: giữ nguyên kết quả cũ, không học lại từ khung thiếu da
                        _dong(vi_tri(ten), n=vi_tri(ten) + 1, ten=ten, trang_thai="da_ap", ghi=THIEU_DA + " – giữ kết quả cũ")
                        continue
                    td_ghi("thieu_da", ten, 1)
                elif kiem_da:
                    dem_da = 0
                    td_ghi("da", ten, 1)
                    with _TD_KHOA:
                        (TD.get("thieu_da") or {}).pop(ten, None)
                tu_luc = 0.0
                cuoi = khung
                if tron:
                    _xoa_khung(_tep_mau(_tep_khung(mt, ten)))
                    _xoa_khung(_tep_da(_tep_khung(mt, ten)))
                    if khung_da is not None:
                        os.makedirs(_thu_muc_khung(mt), exist_ok=True)
                        cv2.imwrite(_tep_da(_tep_khung(mt, ten)), cat_vung_xem(khung_da, wid, pid), [cv2.IMWRITE_JPEG_QUALITY, 96])
                    if khung_mau is not None:              # ghi khung MÀU trước khung chính: có khung chính là đủ cặp
                        os.makedirs(_thu_muc_khung(mt), exist_ok=True)
                        cv2.imwrite(_tep_mau(_tep_khung(mt, ten)), cat_vung_xem(khung_mau, wid, pid), [cv2.IMWRITE_JPEG_QUALITY, 96])
                ev = doc_thong_so_evoto(pid) if mt.get("thong_so") else {}
                if tron:                                   # không cần 'nền tĩnh' -> lưu đĩa, đưa đi học ngay
                    hang.put(("khung", vi_tri(ten), _luu_khung(mt, ten, khung) or khung, None, ev, ten))
                    _hoc_thu(ten, mt, vt, nhom_dat, nhom_hong, dung_)
                else:
                    if truoc is not None:
                        hang.put(("khung", truoc[0], truoc[1], khung, truoc[2], truoc[3]))   # ảnh trước dùng ảnh này làm 'nền tĩnh'
                    truoc = (vi_tri(ten), khung, ev, ten)
                with _KHOA:
                    TT["da_chup"] += 1
            if dung_():
                break
        if truoc is not None:
            hang.put(("khung", truoc[0], truoc[1], None, truoc[2], truoc[3]))
        if bo_sot:                                         # [EVO-10]
            _ghi(ghi_chu=f"⚠ {len(bo_sot)} ảnh Evoto chưa áp xong da (vẫn có màu): {', '.join(bo_sot[:12])}"
                         f"{'…' if len(bo_sot) > 12 else ''} – khi Evoto xong, bấm Học lại chân dung")
            td_dat(ghi_chu=TT.get("ghi_chu") or "")
    except _DungAnToan as e:
        ly_do_dung = str(e)
        if ly_do_dung:
            _ghi(loi=ly_do_dung)
    except Exception as e:                                   # noqa: BLE001
        ly_do_dung = f"Lỗi khi lướt Evoto: {e}"
        _ghi(loi=ly_do_dung)
    if tho is not None:
        hang.put(None)
        if tron:
            mt["chup_xong"].set()
            _ghi(buoc="Đã chụp xong – Evoto đã rảnh. Đang học nốt các ảnh đã chụp (chạy nền)…")
        else:
            _ghi(buoc="Đang học những ảnh cuối…")
        tho.join()
    if tron and not TT["dung"] and not ly_do_dung:
        try:
            _muon_cuoi(mt)
        except Exception:                                    # noqa: BLE001
            import sys
            import traceback
            traceback.print_exc(file=sys.stderr)
    if may is not None:
        try:
            may.terminate()
        except Exception:                                    # noqa: BLE001
            pass
    hoc = TD.get("hoc", {})
    con = sum(1 for t in TD.get("ds", []) if _chua_xong(hoc.get(t)))
    if ly_do_dung:                                         # [EVO-08] giữ lại lý do: chạy tiếp là ly_do bị xoá
        td_dat(nhat_ky=(TD.get("nhat_ky") or [])[-19:] + [{"luc": time.strftime("%Y-%m-%d %H:%M:%S"), "ly_do": ly_do_dung}])
        import sys
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [hoc Evoto] dung: {ly_do_dung}", file=sys.stderr, flush=True)
    if TT["dung"] and not ly_do_dung:
        td_dat(trang_thai="dung", ly_do="Bạn đã bấm Dừng")
    elif ly_do_dung:
        td_dat(trang_thai="tam_dung", ly_do=ly_do_dung)
    else:
        td_dat(trang_thai="xong" if con == 0 else "tam_dung", ly_do="" if con == 0 else f"Còn {con} ảnh chưa học xong")
    with _KHOA:
        TT.update(dang_chay=False, nghen=False, buoc=("Đã dừng" if TT["dung"] else ("Tạm dừng" if ly_do_dung else "Xong"))
                  + f" · áp {TT['da_ap']} ảnh" + (f" · mượn màu {TT['muon']} ảnh" if TT.get("muon") else ""))


def _hoc_thu(ten, mt, vt, dat, hong, dung):
    """Ảnh đầu của mỗi nhóm máy / ống kính: chờ học xong và ĐẠT mới chụp tiếp. 3 ảnh đầu của nhóm không đạt -> dừng cả
    lượt (không áp sai hàng loạt)."""
    k = vt(ten)
    if k is None:
        return
    nhom = nhom_anh(mt["tep_i"](k))
    if nhom in dat:
        return
    _ghi(buoc=f"Học thử nhóm {nhom}: {ten} – đạt rồi mới chạy loạt…")
    t_het = time.time() + 600
    x = {}
    while not dung() and time.time() < t_het:
        x = TT_dong(k) or {}
        if x.get("trang_thai") in ("da_ap", "loi", "bo_qua"):
            break
        time.sleep(0.5)
    if x.get("trang_thai") == "da_ap":
        dat.add(nhom)
    elif x.get("trang_thai") == "loi":
        hong[nhom] = hong.get(nhom, 0) + 1
        if hong[nhom] >= 3:
            raise _DungAnToan(f"Học thử KHÔNG ĐẠT với nhóm {nhom} ({x.get('ghi')}) – đã dừng, không áp hàng loạt. Kiểm "
                              "tra Evoto có đang cắt / xoay ảnh, đúng bộ ảnh không rồi bấm Chạy tiếp.")


def _con_cho(hang):
    """Số khung còn trong hàng chờ học (không tính dấu kết thúc None)."""
    with hang.mutex:
        return sum(1 for x in hang.queue if x is not None)


def _ly_do_ngan(ghi):
    """Lý do ngắn của ảnh chưa học được (bỏ đuôi '– sẽ quay lại sau', '– đã bỏ qua'…)."""
    return (ghi or "").split(" – ")[0].strip()[:120]


def _muon_cuoi(mt):
    """Học từ Evoto – cuối lượt: ảnh vẫn chưa học được (Evoto không dựng xong, không nhận ra ảnh…) MƯỢN màu ảnh kế bên
    giống nhất (dải ảnh đánh dấu ⇄, đỏ = ít giống – nên xem lại). Không có chân dung (bóp hình gắn với từng ảnh)."""
    hoc = TD.get("hoc", {})
    loi = [t for t in TD.get("ds", []) if (hoc.get(t) or {}).get("kq") in ("loi", "cho_lai")]
    vt = mt.get("vi_tri_ten")
    if not loi or not vt or not mt.get("ds_tep"):
        return
    ds_i = [k for k in (vt(t) for t in loi) if k is not None]
    ly_do = {k: _ly_do_ngan(TT_dong(k).get("ghi")) for k in ds_i}
    _ghi(buoc=f"Mượn màu ảnh kế bên cho {len(ds_i)} ảnh chưa học được…")
    for x in muon_mau(ds_i, mt["ds_tep"](), mt, tep_td=_TD_TEP[0]):
        if "tu" in x:
            _dong(x["i"], trang_thai="muon", ghi=f"⇄ mượn màu từ {x['tu']} (giống {x['giong']}%), chưa có chân dung"
                  + (f" · chưa học được vì: {ly_do[x['i']]}" if ly_do.get(x["i"]) else ""))
            with _KHOA:
                TT["muon"] = TT.get("muon", 0) + 1
        elif x.get("loi"):                                 # không mượn được: ghi lý do cạnh lỗi cũ (vẫn là ảnh lỗi)
            cu = TT_dong(x["i"]).get("ghi") or ""
            if "không mượn được màu" not in cu:
                _dong(x["i"], ghi=(cu + " · " if cu else "") + "không mượn được màu: " + x["loi"])


def _tho_hoc(hang, mt, ghi_de):
    lech, i0 = 0, None
    while True:
        m = hang.get()
        if m is None:
            return
        _, n, khung, ke, ev, ten = m
        tron = mt.get("che_do") == "tron_bo"
        tep_khung = khung if isinstance(khung, str) else None
        if tep_khung and TT["dung"]:                      # đã bấm Dừng: khung giữ trên đĩa, lần Chạy tiếp học nốt
            continue
        if i0 is None:
            i0 = mt["i0"]
        i = i0 + n + lech
        if tep_khung:
            khung = cv2.imread(tep_khung)
            if khung is None:
                _dong(i, n=n + 1, ten=ten or "?", trang_thai="loi", ghi="không đọc được khung đã chụp – làm lại ảnh lỗi")
                _xoa_khung(tep_khung)
                continue
        if ten and mt.get("vi_tri_ten"):                  # Evoto & Loop cùng tên file -> lấy đúng vị trí theo tên
            j = mt["vi_tri_ten"](ten)
            if j is not None:
                lech += j - i
                i = j
        nen = None
        # chế độ chân dung: KHÔNG cắt "giao diện tĩnh" theo khung ảnh kế – hai ảnh liên tiếp cùng góc máy thì mép ảnh
        # cũng "tĩnh" -> bị cắt nhầm một dải (đo 03/12: mất 32 hàng trên) làm lệch khung học bóp hình. Đã bấm "Vừa khung"
        # nên vùng ảnh sạch; chữ logo / dòng trạng thái do chan_dung_hoc tự bỏ.
        if ke is not None and mt.get("che_do") not in ("chan_dung", "tron_bo"):
            nen = cv2.resize(cv2.cvtColor(ke, cv2.COLOR_BGR2GRAY), (640, round(640 * ke.shape[0] / ke.shape[1])),
                             interpolation=cv2.INTER_AREA).astype(np.float32)
        _dong(i, n=n + 1, ten=os.path.basename(mt["tep_i"](i) or "?"), trang_thai="dang_ghep", anh=_anh_nho_b64(khung))
        try:
            j, r, goc = _ghep(i, khung, nen, mt, ten)
            if j is None:
                _dong(i, trang_thai="loi", ghi=f"Không nhận ra ảnh RAW quanh vị trí {i + 1} (±{DO}): {r}")
                continue
            if j != i and tron and ten:                   # Học từ Evoto: ảnh khác tên -> không học (giữ dữ liệu cũ)
                _dong(i, trang_thai="loi", ghi=f"khung Evoto giống {os.path.basename(mt['tep_i'](j))} hơn {ten} (ảnh chụp "
                                                f"liên tiếp / Evoto chưa kịp đổi ảnh) – chưa học, thử lại sau")
                continue
            if j != i and mt.get("che_do") == "chan_dung" and ten:
                bo_chan_dung(mt["tep_i"](i), mt)          # dữ liệu cũ của ảnh có thể đã học sai -> bỏ
                _dong(i, trang_thai="loi", ghi=f"khung Evoto giống {os.path.basename(mt['tep_i'](j))} hơn {ten} (ảnh chụp "
                                                f"liên tiếp / Evoto chưa kịp đổi ảnh) – chưa học, thử lại sau")
                continue
            if j != i:                                    # Evoto lệch so với Loop Retouch -> theo vị trí tìm được
                with _KHOA:
                    TT["ds"] = [x for x in TT["ds"] if x["i"] != i]
                lech += j - i
                i = j
                _ghi(lech=lech)
                _dong(i, n=n + 1, ten=os.path.basename(mt["tep_i"](i)), anh=_anh_nho_b64(khung),
                      ghi=f"Evoto lệch {lech:+d} ảnh so với vị trí dự kiến – đã tự theo")
            if r.get("gan_giong"):
                _dong(i, ghi=((TT_dong(i).get("ghi") or "") + " · có ảnh gần giống: "
                              + ", ".join(os.path.basename(g) for g in r["gan_giong"])).strip(" ·"))
            vung = vm.p3_sang_srgb(r["vung"])
            vung_mau = None
            if tron and tep_khung and os.path.isfile(_tep_mau(tep_khung)):   # [EVO-12] khung màu riêng
                km = cv2.imread(_tep_mau(tep_khung))
                jm, rm, _ = _ghep(i, km, None, mt, ten) if km is not None else (None, {}, None)
                if jm == i:
                    vung_mau = vm.p3_sang_srgb(rm["vung"])
            vung_da = None
            if tron and tep_khung and os.path.isfile(_tep_da(tep_khung)):    # [EVO-16] khung da, chưa bóp hình
                kd = cv2.imread(_tep_da(tep_khung))
                jd, rd, _ = _ghep(i, kd, None, mt, ten) if kd is not None else (None, {}, None)
                if jd == i:
                    vung_da = vm.p3_sang_srgb(rd["vung"])
            _dong(i, trang_thai="dang_hoc", so_khop=r["so_khop"], xoay=r["xoay"])
            if tron:
                if mt.get("chup_xong") is not None and mt["chup_xong"].is_set():
                    _ghi(buoc=f"Đã chụp xong – Evoto đã rảnh. Đang học {ten} (còn {_con_cho(hang)} ảnh chờ, chạy nền)…")
                bc = None
                if ten and ten in (TD.get("chi_cd") or ()):  # [EVO-09] chỉ học lại chân dung; ảnh chưa có màu Evoto -> học cả
                    bc = hoc_lai_chan_dung(mt["tep_i"](i), vung, goc, mt)
                    if bc and bc.get("chan_dung", {}).get("loi"):
                        _dong(i, trang_thai="loi", ghi="giữ màu; chân dung chưa học lại được: " + str(bc["chan_dung"]["loi"]))
                        continue
                if bc is None:
                    bc = hoc_tron_bo(mt["tep_i"](i), vung, goc, mt, vung_mau, vung_da)
                if bc.get("bo_qua"):
                    _dong(i, trang_thai="bo_qua", ghi=bc["bo_qua"])
                    continue
                _dong(i, trang_thai="da_ap", de_truoc=bc.get("de_truoc"), de_sau=bc.get("de_sau"), ghi=(THIEU_DA + " · " if ten in (TD.get("thieu_da") or ()) else "") + _ghi_tron_bo(bc))
                with _KHOA:
                    TT["da_ap"] += 1
                continue
            if mt.get("che_do") == "chan_dung":
                bc = hoc_chan_dung_va_ap(mt["tep_i"](i), vung, goc, mt)
                if bc.get("bo_qua"):
                    _dong(i, trang_thai="bo_qua", ghi=bc["bo_qua"])
                    continue
                if bc.get("loi"):
                    _dong(i, trang_thai="loi", ghi=bc["loi"])
                    continue
                _dong(i, trang_thai="da_ap", ghi=f"bóp hình p95 {bc.get('dich_p95_px')} px (nền {bc.get('dich_nen_p95_px')}"
                                                    f" px) · sáng tối da {bc.get('tong_L_tv'):+} · logo {bc.get('logo_pt')} %")
                with _KHOA:
                    TT["da_ap"] += 1
                continue
            bc = hoc_va_ap(mt["tep_i"](i), vung, goc, mt, ghi_de, ev)
            if bc.get("bo_qua"):
                _dong(i, trang_thai="bo_qua", ghi=bc["bo_qua"])
                continue
            hd = bc.get("hoc_da") or {}
            _dong(i, trang_thai="da_ap", de_truoc=bc.get("de_truoc"), de_sau=bc.get("de_sau"),
                  thong_so=bc.get("thong_so_evoto", 0),
                  da=(f"da {hd['sai_truoc']} → {hd['sai_sau']}" if "sai_sau" in hd else (hd.get("bo_qua") or hd.get("loi") or "")))
            with _KHOA:
                TT["da_ap"] += 1
        except HocSai as e:                                  # không đạt: gỡ màu Evoto cũ của ảnh (nếu có, chưa chỉnh tay)
            try:
                ts_cu = (mt["doc_phien"](mt["tep_i"](i)) or {}).get("ts")
                cu = doc_json_an_toan(os.path.join(mt["thu_muc_cs"](), str((ts_cu or {}).get("lut") or "")[:-5] + ".json")) or {}
                if cu.get("kiem"):                           # lần học trước đã kiểm ảnh dựng đạt -> giữ, chỉ báo lần này hỏng
                    _dong(i, trang_thai="da_ap", ghi="giữ màu học lần trước (lần học lại không đạt: " + str(e)[:80] + ")")
                    continue
                if ts_cu and la_mau_evoto(ts_cu) and not da_chinh_tay(ts_cu, mt["thu_muc_cs"](), mt):
                    xoa_mau([mt["tep_i"](i)], mt)
            except Exception:                                # noqa: BLE001
                pass
            if tep_khung:                                    # giữ khung hỏng để soi nguyên nhân (evoto_khung/_loi)
                try:
                    loi_ = os.path.join(_thu_muc_khung(mt), "_loi")
                    os.makedirs(loi_, exist_ok=True)
                    os.replace(tep_khung, os.path.join(loi_, os.path.basename(tep_khung)))
                except OSError:
                    pass
            _dong(i, trang_thai="loi", ghi=str(e))
        except Exception as e:                               # noqa: BLE001
            import sys
            import traceback
            print(time.strftime("%H:%M:%S"), "Lấy mẫu Evoto – lỗi ảnh", TT_dong(i).get("ten"), file=sys.stderr)
            traceback.print_exc()                        # vào ~/Library/Logs/LoopRetouch.log – để biết đúng dòng lỗi
            _dong(i, trang_thai="loi", ghi=str(e)[:200])
        finally:
            if tep_khung:
                _xoa_khung(tep_khung)
                _xoa_khung(_tep_da(tep_khung))
                _xoa_khung(_tep_mau(tep_khung))


def _thu_muc_khung(mt):
    """Học từ Evoto: khung chụp xong lưu tạm ở <thư mục dự án>/evoto_khung – chụp không phải chờ học (Evoto rảnh sớm),
    Loop thoát giữa chừng thì lần Chạy tiếp học nốt từ đĩa, không phải lái Evoto chụp lại."""
    return os.path.join(os.path.dirname(mt["tep_tien_do"]()), "evoto_khung")


def _tep_khung(mt, ten):
    return os.path.join(_thu_muc_khung(mt), os.path.splitext(os.path.basename(ten))[0] + ".jpg")


def _luu_khung(mt, ten, khung):
    """Lưu khung chụp (JPEG 96 – ~1,5 MB) -> đường dẫn; lỗi (đầy đĩa…) -> None (giữ khung trong bộ nhớ)."""
    try:
        os.makedirs(_thu_muc_khung(mt), exist_ok=True)
        f = _tep_khung(mt, ten)
        tam = f + ".tam.jpg"
        if not cv2.imwrite(tam, khung, [cv2.IMWRITE_JPEG_QUALITY, 96]):
            return None
        os.replace(tam, f)
        return f
    except Exception:                                      # noqa: BLE001
        return None


def _xoa_khung(f):
    try:
        os.remove(f)
    except OSError:
        pass


# ---------------------------------------------------------------- Evoto: bấm "làm mới" phong cách AI (chế độ nhanh)
# Thẻ phong cách đang chọn (tên chữ VÀNG, vd. "Trung Tính") ở bảng Chỉnh màu AI → Phong cách AI. Ảnh CHƯA áp phong cách
# thì khi rê chuột lên ảnh nhỏ của thẻ, ảnh nhỏ tối đi và hiện vòng 🔄 ở giữa; ảnh đã áp thì không hiện vòng.
# Mỗi ảnh: rê chuột lên thẻ → có vòng thì bấm → sang ảnh kế ngay (không chờ Evoto dựng xong – Evoto tự xử lý nền).
LM = {"dang_chay": False, "dung": False, "buoc": "", "tong": 0, "lam": 0, "bam": 0, "bo_qua": 0, "loi": "", "ds": []}
_LM_DX, _LM_DY = -59.0, 7.5          # tâm vòng 🔄 so với mép trái / giữa chữ tên thẻ (điểm)


@mbn.co_ho
def _bien_cua_so(wid):
    import Quartz
    for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionAll, Quartz.kCGNullWindowID) or []:
        if w.get("kCGWindowNumber") == wid:
            b = w["kCGWindowBounds"]
            return float(b["X"]), float(b["Y"]), float(b["Width"])
    return None


@mbn.co_ho
def evoto_o_truoc(pid):
    try:
        import AppKit
        a = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
        return a is not None and a.processIdentifier() == pid
    except Exception:                                      # noqa: BLE001
        return False


@mbn.co_ho
def dua_evoto_len(pid):
    try:
        import AppKit
        a = AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
        if a is not None:
            a.activateWithOptions_(AppKit.NSApplicationActivateIgnoringOtherApps)
    except Exception:                                      # noqa: BLE001
        pass
    subprocess.run(["open", "-b", EVOTO], capture_output=True, timeout=10)


@mbn.co_ho
def _chuot(loai, x, y):
    import Quartz
    Quartz.CGEventPost(Quartz.kCGHIDEventTap,
                       Quartz.CGEventCreateMouseEvent(None, loai, (x, y), Quartz.kCGMouseButtonLeft))


def tim_the_chon(anh):
    """Tâm vòng 🔄 (điểm ảnh chụp) của thẻ phong cách đang chọn = cụm chữ vàng ở nửa phải cửa sổ. None nếu không thấy."""
    if anh is None:
        return None
    H, W = anh.shape[:2]
    s = W / 1728.0 if W > 2000 else 1.0
    x0 = int(W * 0.55)
    v = anh[int(80 * s):H - int(80 * s), x0:]
    hsv = cv2.cvtColor(v, cv2.COLOR_BGR2HSV)
    vang = ((hsv[..., 0] >= 20) & (hsv[..., 0] <= 34) & (hsv[..., 1] > 110) & (hsv[..., 2] > 170)).astype(np.uint8)
    # nối các chữ cái của một tên thành một cụm
    gop = cv2.dilate(vang, np.ones((max(3, int(4 * s)), max(5, int(10 * s))), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(gop, 8)
    tot = None
    for x, y, w, h, dt in st[1:]:
        if 7 * s <= h <= 24 * s and 30 * s <= w <= 220 * s and vang[y:y + h, x:x + w].sum() > 25 * s * s:
            if tot is None or vang[y:y + h, x:x + w].sum() > tot[4]:
                tot = (x, y, w, h, int(vang[y:y + h, x:x + w].sum()))
    if tot is None:
        return None
    x, y, w, h, _ = tot
    cx = x0 + x + _LM_DX * s
    cy = int(80 * s) + y + h / 2 + _LM_DY * s
    return int(round(cx)), int(round(cy)), s


# mẫu vòng 🔄 (điểm ảnh trắng, chụp ở màn Retina 2×, 44×44)
_VONG_B64 = "iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAAAAAA77wXdAAAAeUlEQVQ4y+2UwQoAIQhEm/7/n2f3sAuVkyBZpzxE6Eu0QUu5dsIgfJxFoEkdhETx3eDB7Dwc4xhY8xjv8TurWxX8HmS/k8z+b9WIKDWiWm7mGAwBk8llYCr1/gYzYO4rg6HMhu6lamDA0Mwa2HaM1KZZWTJ2SK+dtwf4KBsrkEyvBwAAAABJRU5ErkJggg=="
_VONG = {}


def _mau_vong(s):
    if s not in _VONG:
        import base64
        m = cv2.imdecode(np.frombuffer(base64.b64decode(_VONG_B64), np.uint8), cv2.IMREAD_GRAYSCALE)
        if abs(s - 2.0) > 0.05:
            m = cv2.resize(m, None, fx=s / 2, fy=s / 2, interpolation=cv2.INTER_AREA)
        _VONG[s] = m.astype(np.float32)
    return _VONG[s]


def diem_vong_lam_moi(anh, tam):
    """Độ giống vòng 🔄 trắng quanh 'tam' (dò ±8 điểm ảnh 2×): ~0,9 khi có vòng, ~0,2 khi ảnh nhỏ bình thường."""
    if anh is None or tam is None:
        return 0.0
    cx, cy, s = tam
    m = _mau_vong(s)
    r = m.shape[0] // 2 + int(4 * s)
    v = anh[cy - r:cy + r, cx - r:cx + r]
    if v.shape[0] != 2 * r or v.shape[1] != 2 * r:
        return 0.0
    g = cv2.cvtColor(v, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return float(cv2.matchTemplate(g, m, cv2.TM_CCOEFF_NORMED).max())


def co_vong_lam_moi(anh, tam):
    return diem_vong_lam_moi(anh, tam) > 0.55


def lam_moi_bat_dau(so_anh):
    with _KHOA:
        if LM["dang_chay"] or TT["dang_chay"]:
            return {"ok": False, "loi": "Đang chạy việc khác với Evoto"}
    pid, wid = tim_evoto()
    if not wid:
        return {"ok": False, "loi": "Không thấy cửa sổ Evoto"}
    if not co_quyen_tro_nang():
        return {"ok": False, "loi": "Loop Retouch chưa có quyền Trợ năng (để bấm chuột / phím trong Evoto)",
                "quyen": "tro_nang"}
    anh = chup(wid)
    if anh is None or float(anh.std()) < 1.0:
        return {"ok": False, "loi": "Không chụp được cửa sổ Evoto – cần quyền Ghi màn hình", "quyen": "ghi_man_hinh"}
    if tim_the_chon(anh) is None:
        return {"ok": False, "loi": "Không thấy thẻ phong cách đang chọn (tên chữ vàng) – mở Chỉnh màu AI → Phong cách AI "
                                    "trong Evoto, chọn phong cách và để thẻ hiện trên màn hình"}
    with _KHOA:
        LM.update(dang_chay=True, dung=False, buoc="Bắt đầu", tong=int(so_anh), lam=0, bam=0, bo_qua=0, loi="", ds=[])
    threading.Thread(target=_lam_moi_chay, args=(pid, wid, int(so_anh)), daemon=True, name="lam_moi_evoto").start()
    return {"ok": True}


def lam_moi_dung():
    with _KHOA:
        LM.update(dung=True, buoc="Đang dừng…")


def lam_moi_trang_thai():
    with _KHOA:
        return json.loads(json.dumps(LM))


def _lm(**kw):
    with _KHOA:
        LM.update(kw)


def _lm_dong(ten, kq):
    with _KHOA:
        LM["ds"].append({"ten": ten, "kq": kq})
        LM["ds"] = LM["ds"][-300:]


def _lam_moi_mot(pid, wid, dung_):
    """Ảnh đang mở ở Evoto: rê chuột lên thẻ phong cách đang chọn; có vòng 🔄 (chưa áp) thì bấm. Trả về
    "đã bấm 🔄" | "đã bấm (vòng chưa tắt ngay)" | "đã áp – bỏ qua" | "khong_thay_the" | None (đã dừng)."""
    import Quartz
    bien = _bien_cua_so(wid)
    # rê chuột lên thẻ, chờ vòng 🔄 hiện (Evoto cần chút thời gian đổi thẻ theo ảnh mới)
    tam, co, t_het, lac, X, Y = None, False, time.time() + 1.5, 0, 0, 0
    while time.time() < t_het:
        if dung_():
            return None
        anh = chup(wid)
        tam = tim_the_chon(anh) or tam
        if tam is None:
            time.sleep(0.2)
            continue
        cx, cy, s = tam
        X, Y = bien[0] + cx / s, bien[1] + cy / s
        lac = (lac + 1) % 2                                # nhích 1 điểm mỗi lần để Evoto cập nhật trạng thái rê chuột
        _chuot(Quartz.kCGEventMouseMoved, X + lac, Y)
        if co_vong_lam_moi(anh, tam):
            co = True
            break
        time.sleep(0.15)
    if tam is None:
        return "khong_thay_the"
    if not co:
        return "đã áp – bỏ qua"
    while not evoto_o_truoc(pid):                          # bạn đang dùng ứng dụng khác -> chờ, không bấm nhầm
        if dung_():
            return None
        time.sleep(1.0)
    _chuot(Quartz.kCGEventLeftMouseDown, X, Y)
    time.sleep(0.05)
    _chuot(Quartz.kCGEventLeftMouseUp, X, Y)
    for _ in range(6):                                     # kiểm tra: vòng 🔄 phải biến mất (Evoto nhận lệnh)
        time.sleep(0.15)
        if not co_vong_lam_moi(chup(wid), tam):
            return "đã bấm 🔄"
    return "đã bấm (vòng chưa tắt ngay)"


def _lam_moi_chay(pid, wid, so_anh):
    dung_ = lambda: LM["dung"]
    t0 = time.time()
    try:
        dua_evoto_len(pid)
        time.sleep(0.8)
        ten = ten_evoto(pid)
        for n in range(so_anh):
            if dung_():
                break
            if n:
                ten2 = sang_anh_ke(pid, ten, cho=4.0)
                if ten2 is None:
                    _lm(buoc=f"Evoto không sang ảnh mới (đang ở {ten}) – có thể đã tới ảnh cuối")
                    break
                ten = ten2 or ten
            while not evoto_o_truoc(pid):                  # bạn đang dùng ứng dụng khác -> tạm dừng, không bấm nhầm
                if dung_():
                    break
                _lm(buoc="Tạm dừng – đưa cửa sổ Evoto lên trước để chạy tiếp")
                time.sleep(1.0)
            if dung_():
                break
            _lm(buoc=f"Ảnh {n + 1}/{so_anh}: {ten or ''}")
            kq = _lam_moi_mot(pid, wid, dung_)
            if kq is None:
                break
            if kq == "khong_thay_the":
                _lm(loi=f"Ảnh {ten}: không thấy thẻ phong cách đang chọn – đã dừng")
                break
            _lm_dong(ten, kq)
            with _KHOA:
                LM["bo_qua" if "bỏ qua" in kq else "bam"] += 1
                LM["lam"] = n + 1
    except Exception as e:                                 # noqa: BLE001
        _lm(loi=f"Lỗi: {e}")
    with _KHOA:
        LM.update(dang_chay=False, buoc=("Đã dừng" if LM["dung"] else "Xong")
                  + f" · bấm {LM['bam']} · bỏ qua {LM['bo_qua']} · {time.time() - t0:.0f} s")
