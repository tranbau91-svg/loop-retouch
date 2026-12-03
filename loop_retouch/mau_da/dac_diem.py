"""Đo đặc điểm từng ảnh của dự án để chọn ảnh mẫu học da: khuôn mặt (cỡ, giới, tuổi, vai), da (độ sần, độ loang
đỏ, sáng), cảnh (sáng tối, ấm lạnh, ngoài trời). Dùng JPEG nhúng trong RAW (nhanh). Ghi dac_diem.jsonl (chạy tiếp được)."""
import json, os, sys
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
os.chdir("/Volumes/SAMSUNG DO/3 PHAN MEM/31 ANH/CHINH ANH AI/loop_retouch"); sys.path.insert(0, ".")
import cv2, numpy as np, rawpy
import loi_chinh_anh as ca, nhan_nguoi as nn
RA = sys.argv[1]
TEP = json.load(open(os.path.expanduser("~/Library/Application Support/LoopRetouch/du_an/20261201214147-1a74ac/du_an.json")))["anh"]
xong = set()
if os.path.exists(RA):
    for d in open(RA):
        try: xong.add(json.loads(d)["i"])
        except Exception: pass
OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148,
        176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]


def anh_nhung(f):
    with rawpy.imread(f) as r:
        t = r.extract_thumb()
    a = cv2.imdecode(np.frombuffer(t.data, np.uint8), cv2.IMREAD_COLOR) if t.format == rawpy.ThumbFormat.JPEG else None
    if a is None: return None
    s = 1600 / max(a.shape[:2])
    return cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else a


def da_mat(img, f):
    lm = f.get("lm")
    if lm is None: return None
    lm = np.asarray(lm, np.float32)[:, :2]
    mk = np.zeros(img.shape[:2], np.uint8); cv2.fillPoly(mk, [lm[OVAL].astype(np.int32)], 1)
    # bỏ mắt, mày, môi: lấy vùng má + trán bằng co mặt nạ
    w = f["box"][2]; mk = cv2.erode(mk, np.ones((max(3, int(w * .08)),) * 2, np.uint8)).astype(bool)
    if mk.sum() < 200: return None
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[..., 0]; s = max(1.0, w / 60)
    hp = L - cv2.GaussianBlur(L, (0, 0), s)                  # chi tiết nhỏ (lỗ chân lông, mụn) theo cỡ mặt
    lp = cv2.GaussianBlur(L, (0, 0), 4 * s) - cv2.GaussianBlur(L, (0, 0), 16 * s)   # loang vừa
    a = lab[..., 1]
    return {"san": round(float(np.std(hp[mk])), 2), "loang": round(float(np.std(lp[mk])), 2),
            "do_std": round(float(np.std(cv2.GaussianBlur(a, (0, 0), 2 * s)[mk])), 2),
            "L": round(float(np.median(L[mk]) / 2.55), 1), "a": round(float(np.median(a[mk]) - 128), 1),
            "b": round(float(np.median(lab[..., 2][mk]) - 128), 1)}


with open(RA, "a") as out:
    for i, f in enumerate(TEP):
        if i in xong: continue
        try:
            img = anh_nhung(f)
            if img is None: raise ValueError("không có JPEG nhúng")
            H, W = img.shape[:2]
            mats = ca._mat_huu_han(ca.tim_mat(img, ca.THU_MUC_GOC)) or []
            nd = nn.nhan_dien(img, mats) if mats else []
            ms = []
            for f_, n_ in zip(mats, nd):
                x, y, w, h = f_["box"]
                ms.append({"w": round(w / max(H, W), 4), "x": round((x + w / 2) / W, 3), "y": round((y + h / 2) / H, 3),
                           "lm": f_.get("lm") is not None, **{k: n_.get(k) for k in ("gioi", "tuoi", "vai")},
                           "da": da_mat(img, f_) if w / max(H, W) > 0.04 else None})
            lab = cv2.cvtColor(cv2.resize(img, (64, 64), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB).astype(np.float32)
            hsv = cv2.cvtColor(cv2.resize(img, (160, 160)), cv2.COLOR_BGR2HSV)
            xanh = float((((hsv[..., 0] > 35) & (hsv[..., 0] < 85)) & (hsv[..., 1] > 60)).mean())
            troi = float(((hsv[..., 0] > 90) & (hsv[..., 0] < 130) & (hsv[..., 2] > 150))[:60].mean())
            vt = cv2.resize(lab, (12, 12), interpolation=cv2.INTER_AREA).round(1).tolist()
            d = {"i": i, "ten": os.path.basename(f), "doc": H > W, "mats": ms,
                 "L": round(float(lab[..., 0].mean() / 2.55), 1), "b": round(float(lab[..., 2].mean() - 128), 1),
                 "ngoai": round(xanh + troi, 3), "vt": vt}
        except Exception as e:
            d = {"i": i, "ten": os.path.basename(f), "loi": str(e)[:120]}
        out.write(json.dumps(d, ensure_ascii=False) + "\n"); out.flush()
        if i % 50 == 0: print(i, flush=True)
print("xong")
