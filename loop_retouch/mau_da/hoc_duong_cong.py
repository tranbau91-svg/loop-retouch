"""HỌC ĐƯỜNG CONG GIỮ CHI TIẾT DA của Evoto: với mỗi tầng chi tiết (cỡ theo bề rộng mặt) và mỗi mức đậm |chi tiết|/độ
lệch chuẩn da (tối / sáng riêng), hệ số hồi quy  k = Σ(sau·trước) / Σ(trước²)  trên MỌI điểm da (không chỉ đỉnh đốm –
đỉnh nhiễu luôn "mất" nên đo ở đỉnh bị lệch). Áp: chi_tiết_mới = k(mức đậm) · chi_tiết.
Chỉ dùng ảnh HỌC (bỏ 10 ảnh kiểm tra). Ra: mau_da/hoc_da_moi.json (cùng tông da đã học ở tong_da.jsonl)."""
import json, os, glob, pickle
import cv2, numpy as np

GOC = os.path.dirname(os.path.abspath(__file__))
KT = {os.path.splitext(r["ten"])[0] for r in json.load(open(GOC + "/chon_50.json")) if r["kiem_tra"]}
CO = (1.0 / 300, 1.0 / 150, 1.0 / 80)
Z = [0, 0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 14, 99]


def g(x, s):
    return cv2.GaussianBlur(x, (0, 0), max(0.5, s))


def main():
    tu = np.zeros((len(CO), 2, len(Z) - 1))
    mau = np.zeros_like(tu)
    for p in sorted(glob.glob(GOC + "/cap2/*.npz")):
        ten = os.path.basename(p)[:-4]
        if ten in KT:
            continue
        z = np.load(p)
        mats = pickle.loads(z["mats"].tobytes())
        lech = z["lech"].astype(np.float32) / 10
        A0, B0 = cv2.imread(f"{GOC}/cap2/{ten}.mau.jpg"), cv2.imread(f"{GOC}/cap2/{ten}.ev.jpg")
        for f in mats:
            fw = f["box"][2]
            if fw < 120 or f.get("fp") is None:
                continue
            x0, y0, x1, y1, n = f["fp"]
            n = cv2.resize(n, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
            da = np.isin(n, (1, 10)) & (lech[y0:y1, x0:x1] < 1.5)
            da = cv2.erode(da.astype(np.uint8), np.ones((max(3, int(fw / 50)),) * 2, np.uint8)).astype(bool)
            if da.sum() < 2000:
                continue
            LA = cv2.cvtColor(A0[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0]
            LB = cv2.cvtColor(B0[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0]
            for ci, cf in enumerate(CO):
                s = fw * cf
                DA = (g(LA, s) - g(LA, 2.2 * s))[da]
                DB = (g(LB, s) - g(LB, 2.2 * s))[da]
                sd = 1.4826 * float(np.median(np.abs(DA - np.median(DA)))) + 1e-4
                zz = np.abs(DA) / sd
                for si, dau in enumerate((-1, 1)):
                    m0 = (DA * dau) > 0
                    for zi in range(len(Z) - 1):
                        m = m0 & (zz >= Z[zi]) & (zz < Z[zi + 1])
                        tu[ci, si, zi] += float((DA[m] * DB[m]).sum())
                        mau[ci, si, zi] += float((DA[m] ** 2).sum())
        print(ten, flush=True)
    k = np.where(mau > 0, tu / np.maximum(mau, 1e-9), 1.0)
    T = [json.loads(l) for l in open(GOC + "/tong_da.jsonl")]
    T = [t for t in T if "L_nen" in t and t["nhom"] != "30_11" and not t["kiem_tra"]]
    dL = np.array([(t["L_da"][1] - t["L_da"][0]) - (t["L_nen"][1] - t["L_nen"][0]) for t in T])
    a0 = np.array([t["a_da"][0] for t in T]); b0 = np.array([t["b_da"][0] for t in T])
    da_ = np.array([(t["a_da"][1] - t["a_da"][0]) - (t["a_nen"][1] - t["a_nen"][0]) for t in T])
    db_ = np.array([(t["b_da"][1] - t["b_da"][0]) - (t["b_nen"][1] - t["b_nen"][0]) for t in T])
    pa, pb = np.polyfit(a0, da_, 1), np.polyfit(b0, db_, 1)
    hoc = {"nguon": "50 ảnh Evoto xuất 02/12/2026 (40 ảnh học), mau_da/",
           "co": list(CO), "z": [(Z[i] + min(Z[i + 1], 16)) / 2 for i in range(len(Z) - 1)],
           "k": {f"{ci}{'ts'[si]}": [round(float(v), 3) for v in k[ci, si]] for ci in range(len(CO)) for si in range(2)},
           "sang": round(float(np.median(dL)), 2),
           "keo_a": {"dich": round(float(-pa[1] / pa[0]), 2), "muc": round(float(-pa[0]), 3)},
           "keo_b": {"dich": round(float(-pb[1] / pb[0]), 2), "muc": round(float(-pb[0]), 3)},
           "loang_a": round(float(np.median([t["a_loang"][1] / t["a_loang"][0] for t in T])), 3),
           "loang_b": round(float(np.median([t["b_loang"][1] / t["b_loang"][0] for t in T])), 3),
           "so_mat": len(T)}
    json.dump(hoc, open(GOC + "/hoc_da_moi.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(hoc, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
