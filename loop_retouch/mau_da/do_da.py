"""ĐO Evoto làm gì với da – theo từng khuôn mặt, từng tầng chi tiết (thang đo theo bề rộng mặt fw nên mặt to nhỏ
đều so được):
  t1 vân rất nhỏ (lỗ chân lông)   L − G(fw/200)
  t2 đốm nhỏ (mụn, tàn nhang)     G(fw/200) − G(fw/60)
  t3 mảng loang (thâm, đỏ, sần)   G(fw/60) − G(fw/20)
  t4 khối sáng tối (gò má, hàm)   G(fw/20) − G(fw/6)
Mỗi tầng: độ mạnh (độ lệch chuẩn) TRƯỚC (màu Loop, chưa làm da) và SAU (Evoto) trong vùng da (phân vùng 19 lớp: da +
mũi, co mép; bỏ chỗ Evoto bóp hình). Thêm: màu da trung bình trước/sau (L a b), độ loang màu a/b, số đốm tối/đỏ.
Ra: mau_da/do_da.jsonl (mỗi dòng một khuôn mặt)."""
import json, os, sys, glob, pickle
import cv2, numpy as np

GOC = os.path.dirname(os.path.abspath(__file__))
DD = {}
for d in open(GOC + "/dac_diem.jsonl"):
    d = json.loads(d)
    DD[os.path.splitext(d["ten"])[0]] = d
CHON = {os.path.splitext(r["ten"])[0]: r for r in json.load(open(GOC + "/chon_50.json"))}
DA_LBL = (1, 10)            # da, mũi
CO_LBL = (14,)              # cổ


def g(x, s):
    return cv2.GaussianBlur(x, (0, 0), max(0.6, s))


def tang(x, fw):
    s = [fw / 200, fw / 60, fw / 20, fw / 6]
    G = [x] + [g(x, v) for v in s]
    return [G[k] - G[k + 1] for k in range(4)], G[4]


def mat_na(fp, shape, lbl):
    x0, y0, x1, y1, nhan = fp
    m = np.isin(nhan, lbl).astype(np.uint8) * 255
    m = cv2.resize(m, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR) > 127
    out = np.zeros(shape[:2], bool)
    out[y0:y1, x0:x1] = m
    return out


def dom(b2, m, k=2.5):
    """Số đốm: điểm tầng t2 âm mạnh (tối hơn xung quanh) trong vùng da, theo ngưỡng k·độ lệch chuẩn."""
    v = b2[m]
    if v.size < 100:
        return 0, None
    sd = float(np.std(v))
    o = ((b2 < -k * sd) & m).astype(np.uint8)
    n, _ = cv2.connectedComponents(o)
    return n - 1, sd


def do_mot(ten):
    z = np.load(f"{GOC}/cap2/{ten}.npz")
    mats = pickle.loads(z["mats"].tobytes())
    lech = z["lech"].astype(np.float32) / 10
    mau = cv2.imread(f"{GOC}/cap2/{ten}.mau.jpg")
    ev = cv2.imread(f"{GOC}/cap2/{ten}.ev.jpg")
    A = cv2.cvtColor(mau.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    B = cv2.cvtColor(ev.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    H, W = mau.shape[:2]
    # nền (không phải người): sai khác màu Loop – Evoto ngoài da -> biết phần nào là do màu, không phải do làm da
    kq = []
    dd = DD.get(ten, {})
    for i, f in enumerate(mats):
        fw = f["box"][2]
        if fw < 90 or f.get("fp") is None or f.get("lm") is None:
            continue
        x, y, w, h = [int(v) for v in f["box"]]
        da = mat_na(f["fp"], mau.shape, DA_LBL)
        da = cv2.erode(da.astype(np.uint8), np.ones((max(3, int(fw / 40)),) * 2, np.uint8)).astype(bool)
        da &= lech < 1.5
        if da.sum() < 1500:
            continue
        co = mat_na(f["fp"], mau.shape, CO_LBL) & (lech < 1.5)
        # cắt vùng quanh mặt cho nhanh
        x0, y0, x1, y1 = f["fp"][:4]
        sl = (slice(y0, y1), slice(x0, x1))
        a, b, m = A[sl], B[sl], da[sl]
        r = {"anh": ten, "mat": i, "fw": round(fw, 1), "n_da": int(m.sum()),
             "nhom": CHON.get(ten, {}).get("nhom", "30_11"), "kiem_tra": CHON.get(ten, {}).get("kiem_tra", False)}
        for kenh, ten_k in ((0, "L"), (1, "a"), (2, "b")):
            ta, ca_ = tang(a[..., kenh], fw)
            tb, cb_ = tang(b[..., kenh], fw)
            for k in range(4):
                va, vb = ta[k][m], tb[k][m]
                r[f"{ten_k}{k + 1}_truoc"] = round(float(np.std(va)), 4)
                r[f"{ten_k}{k + 1}_sau"] = round(float(np.std(vb)), 4)
                if ten_k == "L":                       # giữ cấu trúc hay thay mới: tương quan trước/sau
                    r[f"L{k + 1}_tq"] = round(float(np.corrcoef(va, vb)[0, 1]), 3)
            r[f"{ten_k}_tb_truoc"] = round(float(np.mean(a[..., kenh][m])), 3)
            r[f"{ten_k}_tb_sau"] = round(float(np.mean(b[..., kenh][m])), 3)
            if ten_k == "L":
                t2a = ta[1]
                r["dom_truoc"], sd = dom(t2a, m)
                if sd:
                    o = (t2a < -2.5 * sd) & m
                    r["dom_con"] = round(float((tb[1][o] / np.minimum(t2a[o], -1e-3)).mean()), 3) if o.any() else None
        if co.sum() > 1500:
            r["co_L_tb_truoc"] = round(float(np.mean(A[..., 0][co])), 3)
            r["co_L_tb_sau"] = round(float(np.mean(B[..., 0][co])), 3)
        # đặc điểm khuôn mặt (giới, tuổi) từ bảng đặc điểm: mặt gần nhất theo tâm
        cx, cy = (x + w / 2) / W, (y + h / 2) / H
        if dd.get("mats"):
            mm = min(dd["mats"], key=lambda q: (q["x"] - cx) ** 2 + (q["y"] - cy) ** 2)
            if (mm["x"] - cx) ** 2 + (mm["y"] - cy) ** 2 < 0.003:
                r.update(gioi=mm.get("gioi"), tuoi=mm.get("tuoi"), vai=mm.get("vai"))
        kq.append(r)
    return kq


if __name__ == "__main__":
    ra = open(GOC + "/do_da.jsonl", "w")
    for p in sorted(glob.glob(GOC + "/cap2/*.npz")):
        ten = os.path.basename(p)[:-4]
        try:
            for r in do_mot(ten):
                ra.write(json.dumps(r, ensure_ascii=False) + "\n")
            ra.flush()
        except Exception as e:
            print(ten, "LỖI", e, flush=True)
    print("xong")
