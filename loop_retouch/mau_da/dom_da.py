"""ĐO THEO TỪNG ĐỐM: trên da mặt (màu Loop, chưa làm da) tìm mọi đốm nhỏ – tối (mụn, thâm, nốt ruồi, lông) hoặc sáng
(bóng, hạt) – ở 3 cỡ theo bề rộng mặt; so với ảnh Evoto xem đốm đó còn bao nhiêu (tỉ lệ biên độ sau/trước).
Ghi từng đốm (đặc điểm + còn lại) -> dom_da.jsonl, và tông da từng mặt (sáng / đỏ / vàng trước–sau, so với nền
quanh mặt để tách phần đổi màu chung) -> tong_da.jsonl.
Mục đích: học "con mắt" của Evoto – đốm nào bị xoá, đốm nào được giữ (theo độ đậm, cỡ, màu, vị trí)."""
import json, os, glob, pickle
import cv2, numpy as np

GOC = os.path.dirname(os.path.abspath(__file__))
CHON = {os.path.splitext(r["ten"])[0]: r for r in json.load(open(GOC + "/chon_50.json"))}
NGUONG = float(os.environ.get('NGUONG_DOM', 3.0))
CO = (1.0 / 300, 1.0 / 150, 1.0 / 80)          # cỡ đốm (σ) theo bề rộng mặt


def g(x, s):
    return cv2.GaussianBlur(x, (0, 0), max(0.5, s))


def nhan_vung(fp, shape):
    x0, y0, x1, y1, nhan = fp
    n = cv2.resize(nhan, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
    return (x0, y0, x1, y1), n


def do_anh(ten):
    z = np.load(f"{GOC}/cap2/{ten}.npz")
    mats = pickle.loads(z["mats"].tobytes())
    lech = z["lech"].astype(np.float32) / 10
    A0 = cv2.imread(f"{GOC}/cap2/{ten}.mau.jpg")
    B0 = cv2.imread(f"{GOC}/cap2/{ten}.ev.jpg")
    dom, tong = [], []
    for i, f in enumerate(mats):
        fw = f["box"][2]
        if fw < 120 or f.get("fp") is None:
            continue
        (x0, y0, x1, y1), n = nhan_vung(f["fp"], A0.shape)
        A = cv2.cvtColor(A0[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        B = cv2.cvtColor(B0[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        lv = lech[y0:y1, x0:x1]
        da = np.isin(n, (1, 10)) & (lv < 1.5)
        da_co = cv2.erode(da.astype(np.uint8), np.ones((max(3, int(fw / 50)),) * 2, np.uint8)).astype(bool)
        if da_co.sum() < 2000:
            continue
        nen = (n == 0) & (lv < 1.5)
        # khoảng cách tới chỗ không phải da (mắt, mày, môi, tóc…) / fw
        kc = cv2.distanceTransform(np.isin(n, (1, 10)).astype(np.uint8), cv2.DIST_L2, 5) / fw
        r = {"anh": ten, "mat": i, "fw": round(fw, 1), "nhom": CHON.get(ten, {}).get("nhom", "30_11"),
             "kiem_tra": CHON.get(ten, {}).get("kiem_tra", False)}
        for k, c in enumerate("Lab"):
            r[c + "_da"] = [round(float(np.mean(A[..., k][da_co])), 3), round(float(np.mean(B[..., k][da_co])), 3)]
            if nen.sum() > 2000:
                r[c + "_nen"] = [round(float(np.mean(A[..., k][nen])), 3), round(float(np.mean(B[..., k][nen])), 3)]
        # độ loang màu da (tầng thấp của a, b) và hạt nhiễu (tầng rất nhỏ của L) trước/sau
        for k, c in ((1, "a"), (2, "b")):
            ta = g(A[..., k], fw / 60) - g(A[..., k], fw / 12)
            tb = g(B[..., k], fw / 60) - g(B[..., k], fw / 12)
            r[c + "_loang"] = [round(float(np.std(ta[da_co])), 4), round(float(np.std(tb[da_co])), 4)]
        h1a = A[..., 0] - g(A[..., 0], fw / 300)
        h1b = B[..., 0] - g(B[..., 0], fw / 300)
        r["hat"] = [round(float(np.std(h1a[da_co])), 4), round(float(np.std(h1b[da_co])), 4)]
        if nen.sum() > 2000:
            r["hat_nen"] = [round(float(np.std(h1a[nen])), 4), round(float(np.std(h1b[nen])), 4)]
        tong.append(r)
        # ---- đốm
        LA, LB = A[..., 0], B[..., 0]
        aA, aB = A[..., 1], B[..., 1]
        da_sd = None
        for ci, cf in enumerate(CO):
            s = fw * cf
            DA = g(LA, s) - g(LA, 2.2 * s)
            DB = g(LB, s) - g(LB, 2.2 * s)
            Da = g(aA, s) - g(aA, 2.2 * s)
            sd = 1.4826 * float(np.median(np.abs(DA[da_co] - np.median(DA[da_co]))))
            if da_sd is None:
                da_sd = sd
            for dau in (-1, 1):                        # -1: đốm tối, +1: đốm sáng
                v = dau * DA
                cuc = (v >= cv2.dilate(v, np.ones((max(3, int(3 * s)) | 1,) * 2, np.float32))) & (v > NGUONG * sd) & da_co
                ys, xs = np.nonzero(cuc)
                if len(ys) > 400:                      # giữ 400 đốm đậm nhất mỗi cỡ
                    o = np.argsort(-v[ys, xs])[:400]
                    ys, xs = ys[o], xs[o]
                for yy, xx in zip(ys, xs):
                    tr, sa = float(DA[yy, xx]), float(DB[yy, xx])
                    dom.append({"anh": ten, "mat": i, "co": ci, "dau": dau, "bien": round(abs(tr) / max(sd, 1e-4), 2),
                                "bien_tuyet": round(abs(tr), 3), "con": round(sa / tr, 3), "do": round(float(Da[yy, xx]) * -dau, 3),
                                "kc": round(float(kc[yy, xx]), 3), "L": round(float(LA[yy, xx]), 1), "fw": round(fw, 1),
                                "kiem_tra": r["kiem_tra"]})
    return dom, tong


if __name__ == "__main__":
    fd, ft = open(GOC + os.environ.get("TEP_DOM", "/dom_da.jsonl"), "w"), open(GOC + "/tong_da.jsonl", "w")
    for p in sorted(glob.glob(GOC + "/cap2/*.npz")):
        ten = os.path.basename(p)[:-4]
        try:
            d, t = do_anh(ten)
            for x in d:
                fd.write(json.dumps(x) + "\n")
            for x in t:
                ft.write(json.dumps(x, ensure_ascii=False) + "\n")
            print(ten, "mặt", len(t), "đốm", len(d), flush=True)
        except Exception as e:
            print(ten, "LỖI", e, flush=True)
    print("xong")
