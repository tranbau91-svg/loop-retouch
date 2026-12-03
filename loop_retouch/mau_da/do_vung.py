"""ĐO EVOTO LÀM GÌ Ở TỪNG VÙNG (so với màu Loop của cùng ảnh, đã căn): mắt (tròng / lòng trắng), mày, môi, tóc, da,
cổ – sáng / màu (trừ phần đổi chung của nền), độ nét 3 cỡ (hồi quy sau/trước); dáng: dòng quang học tại viền hàm, má,
mắt, mũi, môi (theo điểm mốc, đơn vị % bề rộng mặt); nhiễu nền phẳng. Ra: do_vung.jsonl (mỗi khuôn mặt) + do_nen.jsonl."""
import json, os, glob, pickle, sys
import cv2, numpy as np
GOC = os.path.dirname(os.path.abspath(__file__))
CHON = {os.path.splitext(r["ten"])[0]: r for r in json.load(open(GOC + "/chon_50.json"))}
VUNG = {"mat": (4, 5), "may": (2, 3), "moi": (12, 13), "toc": (17,), "da": (1, 10), "co": (14,), "mui": (10,)}
HAM = [172, 136, 150, 149, 176, 148, 152, 377, 400, 378, 379, 365, 397]          # viền hàm (điểm mốc 468)
MA = [234, 93, 132, 58, 454, 323, 361, 288]
MAT_DM = [33, 133, 362, 263, 159, 145, 386, 374]
MUI_DM = [129, 358, 2, 1]
MOI_DM = [61, 291, 0, 17]


def g(x, s):
    return cv2.GaussianBlur(x, (0, 0), max(0.5, s))


def k_hoi_quy(a, b):
    return float((a * b).sum() / max((a * a).sum(), 1e-9)) if a.size > 200 else None


def main():
    fv, fn = open(GOC + "/do_vung.jsonl", "w"), open(GOC + "/do_nen.jsonl", "w")
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    for p in sorted(glob.glob(GOC + "/cap2/*.npz")):
        ten = os.path.basename(p)[:-4]
        z = np.load(p); mats = pickle.loads(z["mats"].tobytes())
        A0, B0 = cv2.imread(f"{GOC}/cap2/{ten}.mau.jpg"), cv2.imread(f"{GOC}/cap2/{ten}.ev.jpg")
        LA0 = cv2.cvtColor(A0.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        LB0 = cv2.cvtColor(B0.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        # nền: phần không phải người – sai khác tông chung & nhiễu ở chỗ phẳng
        nguoi = np.zeros(A0.shape[:2], bool)
        for f in mats:
            x, y, w, h = [int(v) for v in f["box"]]
            nguoi[max(0, y - h):y + 5 * h, max(0, x - w):x + 2 * w] = True
        nen = ~nguoi
        hpA = LA0[..., 0] - g(LA0[..., 0], 1.0); hpB = LB0[..., 0] - g(LB0[..., 0], 1.0)
        phang = nen & (g(np.abs(LA0[..., 0] - g(LA0[..., 0], 4)), 6) < 1.0)
        dn = {"anh": ten, "kt": CHON.get(ten, {}).get("kiem_tra", False)}
        if phang.sum() > 5000:
            dn["nhieu"] = [round(float(np.std(hpA[phang])), 4), round(float(np.std(hpB[phang])), 4)]
        if nen.sum() > 5000:
            dn["nen_dL"] = round(float(np.mean(LB0[..., 0][nen] - LA0[..., 0][nen])), 3)
            dn["nen_da"] = round(float(np.mean(LB0[..., 1][nen] - LA0[..., 1][nen])), 3)
            dn["nen_db"] = round(float(np.mean(LB0[..., 2][nen] - LA0[..., 2][nen])), 3)
        fn.write(json.dumps(dn) + "\n")
        for i, f in enumerate(mats):
            fw = f["box"][2]
            if fw < 110 or f.get("fp") is None or f.get("lm") is None:
                continue
            x0, y0, x1, y1, n = f["fp"]
            n = cv2.resize(n, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
            A, B = LA0[y0:y1, x0:x1], LB0[y0:y1, x0:x1]
            r = {"anh": ten, "mat": i, "fw": round(fw), "kt": CHON.get(ten, {}).get("kiem_tra", False),
                 "nhom": CHON.get(ten, {}).get("nhom", "30_11")}
            # độ mờ của mặt (năng lượng chi tiết nhỏ quanh mắt, chuẩn theo cỡ mặt)
            mat_m = np.isin(n, VUNG["mat"])
            mat_d = cv2.dilate(mat_m.astype(np.uint8), np.ones((max(3, int(fw / 25)),) * 2, np.uint8)).astype(bool)
            s0 = fw / 200
            r["net_mat"] = round(float(np.std((A[..., 0] - g(A[..., 0], s0))[mat_d])) if mat_d.sum() > 50 else -1, 3)
            for tv, lbl in VUNG.items():
                m = np.isin(n, lbl)
                if tv == "mat":
                    m = mat_d
                if m.sum() < 150:
                    continue
                d = {}
                for c, kn in enumerate("Lab"):
                    d["d" + kn] = round(float(np.mean(B[..., c][m] - A[..., c][m])), 3)
                for ci, cf in enumerate((1 / 300, 1 / 100, 1 / 40)):
                    s = fw * cf
                    DA = (g(A[..., 0], s) - g(A[..., 0], 2.2 * s))[m]
                    DB = (g(B[..., 0], s) - g(B[..., 0], 2.2 * s))[m]
                    d[f"k{ci}"] = k_hoi_quy(DA, DB)
                if tv == "mat":                       # tròng (tối) / lòng trắng (sáng) trong khe mắt
                    em = mat_m & (cv2.erode(mat_m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
                    if em.sum() > 60:
                        La = A[..., 0][em]
                        t, s_ = np.percentile(La, 35), np.percentile(La, 75)
                        tr, sa = em & (A[..., 0] <= t), em & (A[..., 0] >= s_)
                        d["trong_dL"] = round(float(np.mean(B[..., 0][tr] - A[..., 0][tr])), 3)
                        d["trang_dL"] = round(float(np.mean(B[..., 0][sa] - A[..., 0][sa])), 3)
                        d["trang_dC"] = round(float(np.mean(np.hypot(B[..., 1][sa], B[..., 2][sa]) - np.hypot(A[..., 1][sa], A[..., 2][sa]))), 3)
                r[tv] = d
            # dáng: dòng quang học (Loop -> Evoto) tại các điểm mốc, % bề rộng mặt; hướng vào tâm mặt = dương
            ga = cv2.cvtColor((np.clip(A[..., 0] / 100, 0, 1) * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)[..., 0]
            gb = cv2.cvtColor((np.clip(B[..., 0] / 100, 0, 1) * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)[..., 0]
            fl = cv2.GaussianBlur(dis.calc(ga, gb, None), (0, 0), max(1.0, fw / 60))
            lm = np.asarray(f["lm"], np.float32)[:, :2] - [x0, y0]
            tam = lm[[1]].mean(0)
            for ten_d, ids in (("ham", HAM), ("ma", MA), ("mat_dm", MAT_DM), ("mui", MUI_DM), ("moi_dm", MOI_DM)):
                v = []
                for j in ids:
                    xx, yy = int(lm[j, 0]), int(lm[j, 1])
                    if 0 <= xx < fl.shape[1] and 0 <= yy < fl.shape[0]:
                        dv = fl[yy, xx]
                        huong = tam - lm[j]; huong /= (np.linalg.norm(huong) + 1e-6)
                        v.append(float(np.dot(dv, huong)) / fw * 100)
                r["dang_" + ten_d] = round(float(np.mean(v)), 3) if v else None
            fv.write(json.dumps(r, ensure_ascii=False) + "\n"); fv.flush()
        print(ten, flush=True)


if __name__ == "__main__":
    main()
