#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SỔ MÃ CHỨC NĂNG Loop Retouch. Không cần thư viện ngoài.
  python3 docs/so/so.py                 danh sách mã + số lần chỉnh
  python3 docs/so/so.py tt              TÌNH TRẠNG: việc dở, Loop có chạy, gói nâng cấp, lượt học, git
  python3 docs/so/so.py mo EVO "định làm gì | file"   ghi việc ĐANG LÀM trước khi sửa
  python3 docs/so/so.py dong EVO        xoá việc đang làm của mã đó (sau khi đã ghi sổ)
  python3 docs/so/so.py EVO [n]         neo code + n lần chỉnh gần nhất (mặc định 3)
  python3 docs/so/so.py tim "hạt xám"   tìm trong lịch sử
  python3 docs/so/so.py ghi EVO "việc | vì sao | file: hàm | đã thử | chưa xong"   -> tự đánh số EVO-08
  python3 docs/so/so.py kiem            kiểm neo code còn tồn tại, số lần không trùng / thiếu
"""
import os, re, sys, time
D = os.path.dirname(os.path.abspath(__file__)); GOC = os.path.dirname(os.path.dirname(D))
doc = lambda f: open(f, encoding="utf-8").read()
def luu(f, t):
    with open(f + ".tam", "w", encoding="utf-8") as fh: fh.write(t); fh.flush(); os.fsync(fh.fileno())
    os.replace(f + ".tam", f)
MA = sorted(f[:-3] for f in os.listdir(D) if re.fullmatch(r"[A-Z]+\.md", f))
tep = lambda m: os.path.join(D, m + ".md")
def lan(m): return [int(x) for x in re.findall(rf"^## {m}-(\d+)", doc(tep(m)), re.M)]
def lenh(*c):
    import subprocess
    try: return subprocess.run(c, capture_output=True, text=True, timeout=20, cwd=GOC).stdout
    except Exception: return ""
DL = os.path.join(D, "DANG_LAM.md")
def tinh_trang():
    import glob, hashlib, json
    from collections import Counter
    print(doc(DL).strip(), "\n")
    chay = bool([x for x in lenh("pgrep", "-fl", "loop_retouch_app.py|loop_retouch/loop_retouch.py").splitlines() if "ython" in x])
    print("Loop Retouch:", "ĐANG CHẠY -> KHÔNG sửa loop_retouch/, làm trên bản sao" if chay else "đã tắt")
    for g in sorted(glob.glob(os.path.join(GOC, "nang_cap_*", "goc.sha256"))):
        m, n = os.path.dirname(g), Counter()
        bam = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest() if os.path.exists(f) else None
        for x in os.listdir(os.path.join(m, "moi")):
            if not x.endswith(".py") or x.startswith("._"): continue
            b = bam(os.path.join(GOC, "loop_retouch", x)); cu = dict(reversed(l.split()) for l in doc(g).splitlines())
            n["mới" if b == bam(os.path.join(m, "moi", x)) else "gốc" if b == cu.get(x) else "khác"] += 1
        print(os.path.basename(m) + ":", "ĐÃ CÀI" if set(n) == {"mới"} else "CHƯA CÀI" if set(n) == {"gốc"} else "LẪN LỘN – xem kỹ", dict(n))
    ds = glob.glob(os.path.expanduser("~/Library/Application Support/LoopRetouch/du_an/*/evoto_tien_do.json"))
    if ds:
        f = max(ds, key=os.path.getmtime)
        try:
            d = json.loads(doc(f)); print(f"Học Evoto {f.split('/')[-2]}: {d.get('trang_thai')}, {d.get('cap_nhat')},", dict(Counter(v.get("kq") for v in d.get("hoc", {}).values())), f"/ {len(d.get('ds', []))} ảnh")
        except ValueError: print("Học Evoto: tệp tiến độ hỏng", f)
    import shutil
    print(f"Ổ đĩa còn {shutil.disk_usage(GOC).free/1e9:.0f} GB · git: {len(lenh('git', 'status', '--short').splitlines())} mục chưa lưu, lần cuối {lenh('git', 'log', '-1', '--format=%h %ad', '--date=short').strip()}")
    ct = [(m, max(lan(m) or [0])) for m in MA]; print("Mã:", " ".join(f"{m}-{n:02d}" for m, n in ct))
def main(a):
    if a and a[0] == "tt": tinh_trang(); return 0
    if a and a[0] in ("mo", "dong"):
        m = a[1].upper()
        if m not in MA: print("Không có mã", m, "– có:", *MA); return 1
        if a[0] == "mo":
            luu(DL, doc(DL).rstrip() + f"\n- [{m}] {time.strftime('%d/%m/%Y %H:%M')} · {a[2]}\n"); print("đã ghi việc đang làm"); return 0
        t = doc(DL); t2 = re.sub(rf"^- \[{m}\].*\n(?:  .*\n)*", "", t, flags=re.M)
        luu(DL, t2); print("đã xoá" if t2 != t else "không có việc đang làm của mã này"); return 0
    if not a:
        for m in MA: print(f"{m:5}{max(lan(m) or [0]):3} lần  {doc(tep(m)).splitlines()[0][2:]}")
    elif a[0] == "kiem":
        loi = 0
        for m in MA:
            s = lan(m)
            if sorted(s) != list(range(1, len(s) + 1)): loi += 1; print(m, "số lần sai:", s)
            for f, h in re.findall(r"^- neo: `([^`:]+)(?::([^`]+))?`", doc(tep(m)), re.M):
                p = os.path.join(GOC, f)
                if not os.path.exists(p): loi += 1; print(m, "không còn file", f); continue
                if os.path.isdir(p): continue
                t = doc(p)
                for x in filter(None, (h or "").split(",")):
                    if x.strip() not in t: loi += 1; print(m, f, "không còn", x.strip())
        print("ĐẠT" if not loi else f"{loi} lỗi"); return 1 if loi else 0
    elif a[0] == "tim":
        for m in MA:
            for k in re.split(r"(?=^## )", doc(tep(m)), flags=re.M)[1:]:
                if a[1].lower() in k.lower(): print(k.strip(), "\n")
    elif a[0] == "ghi":
        m, p = a[1].upper(), [x.strip() for x in a[2].split("|")]
        if m not in MA: print("Không có mã", m, "– có:", *MA); return 1
        n = max(lan(m) or [0]) + 1; ten = ["Việc", "Vì sao", "Ở đâu", "Đã thử", "Chưa xong"]
        k = f"## {m}-{n:02d} · {time.strftime('%d/%m/%Y %H:%M')} · {p[0]}\n" + "".join(f"- {t}: {x}\n" for t, x in zip(ten[1:], p[1:]) if x)
        dau, *cu = re.split(r"(?=^## )", doc(tep(m)), maxsplit=1, flags=re.M)
        luu(tep(m), dau.rstrip() + "\n\n" + k + "\n" + "".join(cu)); print("đã ghi", f"{m}-{n:02d}", f"– gắn chú thích  # [{m}-{n:02d}]  ở chỗ vừa sửa")
    elif a[0].upper() in MA:
        dau, *k = re.split(r"(?=^## )", doc(tep(a[0].upper())), flags=re.M)
        print(dau.strip(), "\n"); print("".join(k[:int(a[1]) if len(a) > 1 else 3]).strip())
    else: print(__doc__); return 1
    return 0
sys.exit(main(sys.argv[1:]))
