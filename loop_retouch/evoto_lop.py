# -*- coding: utf-8 -*-
"""[EVO-09] Biết Evoto đã áp xong lớp chân dung / da của MỘT ảnh chưa – theo sổ của Evoto, KHÔNG nhìn hình.
Evoto dựng mỗi ảnh hai bước và ghi dấu ra bộ đệm: c_p_f_o (chỉ màu) -> vài giây sau c_p_f_e (đủ hiệu ứng). Mỗi dấu kèm
processUuid = mã lần chỉnh. Đủ khi c_p_f_e/<tên>_info có processUuid TRÙNG processUuid của ảnh trong EvotoLibraryBase.db
(đổi thông số là Evoto đổi mã -> dấu cũ tự hết hiệu lực). Chỉ ĐỌC sổ và dấu; không đọc hình trong bộ đệm.
Đo 04/12: có dấu thì trùng 158/158, 463/463, 472/472, 726/734. Evoto đổi cách ghi -> trang() trả None, Loop báo rõ."""
import json
import os
import sqlite3

GOC = os.path.expanduser("~/Library/Application Support/Evoto_pro")


def _dong(ten, tep):
    db = os.path.join(GOC, "db", "EvotoLibraryBase.db")
    if not os.path.isfile(db):
        return None
    c = sqlite3.connect(f"file:{db.replace('?', '%3f').replace('#', '%23')}?mode=ro", uri=True, timeout=1.0)
    try:
        c.row_factory = sqlite3.Row
        ds = c.execute("select l.id, l.fileName, l.uuidKey, l.userId, l.processUuid, l.presetId, l.fileSize from LibraryImages l "
                       "left join Project p on p.id = l.projectId where l.fileName = ? and l.inRecycleBin = 0 "
                       "order by p.visitTime desc, l.id desc", (ten,)).fetchall()   # cùng tên ở nhiều bộ: bộ mở gần nhất trước
    finally:
        c.close()
    if tep:
        try:
            cung = [r for r in ds if r["fileSize"] == os.path.getsize(tep)]
            ds = cung                                      # khác cỡ file = ảnh của bộ khác
        except OSError:
            pass
    return ds[0] if ds else None


def trang(ten, tep=None):
    """{"can": ảnh này có lớp hiệu ứng để chờ không, "xong": bool, "luc": giờ Evoto ghi xong} – None nếu không đọc được."""
    try:
        r = _dong(ten, tep)
        if r is None or not r["uuidKey"]:
            return None
        u = str(r["uuidKey"]).split("_", 1)[-1]
        f = os.path.join(GOC, "cache", str(r["userId"]), u[:1], u[:4], u, "thumbnail_cache", "c_p_f_e",
                         os.path.splitext(r["fileName"])[0] + "_info")
        try:
            with open(f, encoding="utf-8") as fh:
                ma = json.load(fh).get("processUuid")
            luc = os.path.getmtime(f)
        except (OSError, ValueError):                      # chưa có / đang ghi dở
            return {"can": True, "xong": False, "luc": 0.0, "ma": r["processUuid"]}
        # [EVO-13] bấm 🔄 phong cách / mở lại ảnh thì Evoto dựng lại màu mà processUuid GIỮ NGUYÊN: dấu đủ hiệu ứng cũ vẫn trùng mã
        # dù màn hình chưa có da (04/12: 4/5 ảnh). Dấu phải mới hơn mọi lần dựng màu.
        g, mau = os.path.dirname(os.path.dirname(f)), 0.0
        for lop in ("c_p_o_p", "c_p_f_o"):
            try:
                mau = max(mau, os.path.getmtime(os.path.join(g, lop, os.path.basename(f))))
            except OSError:
                pass
        return {"can": True, "xong": bool(ma) and ma == r["processUuid"] and luc >= mau, "luc": luc, "ma": r["processUuid"]}
    except Exception:                                      # noqa: BLE001
        return None
