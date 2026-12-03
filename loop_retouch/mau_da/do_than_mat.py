"""Da thân so với da mặt (cùng người): L thân − L mặt TRƯỚC (màu Loop) và SAU (Evoto) -> Evoto kéo da thân về gần da
mặt bao nhiêu? Chỉ ảnh học."""
import json, os, glob, pickle, sys
GOC = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(GOC))
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
import cv2, numpy as np
import loop_retouch as lr, lop_chinh as lc
KT = {os.path.splitext(r["ten"])[0] for r in json.load(open(GOC + "/chon_50.json")) if r["kiem_tra"]}
R = []
for p in sorted(glob.glob(GOC + "/cap2/*.npz")):
    ten = os.path.basename(p)[:-4]
    if ten in KT: continue
    z = np.load(p); lech = z["lech"] / 10
    A0 = cv2.imread(f"{GOC}/cap2/{ten}.mau.jpg"); B0 = cv2.imread(f"{GOC}/cap2/{ten}.ev.jpg"); H, W = A0.shape[:2]
    A = cv2.cvtColor(A0.astype(np.float32) / 255, cv2.COLOR_BGR2LAB); B = cv2.cvtColor(B0.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    mats = lr._mats_day_du(A0)
    if not mats: continue
    than = (lc._mat_na_nguoi_cu(mats, W, H, (2,)) > 0.6) & (lech < 1.5)
    mat = (lc._mat_na_nguoi_cu(mats, W, H, (3,)) > 0.6) & (lech < 1.5)
    than &= ~cv2.dilate(mat.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool)
    if than.sum() < 3000 or mat.sum() < 3000: continue
    R.append((float(np.median(A[..., 0][than]) - np.median(A[..., 0][mat])), float(np.median(B[..., 0][than]) - np.median(B[..., 0][mat])),
              float(np.median(B[..., 0][than]) - np.median(A[..., 0][than]))))
R = np.array(R); print("ảnh", len(R))
print("chênh thân−mặt trước: tv", np.median(R[:, 0]).round(2), "pv10/90", np.percentile(R[:, 0], [10, 90]).round(2))
print("chênh thân−mặt sau Evoto: tv", np.median(R[:, 1]).round(2), "pv10/90", np.percentile(R[:, 1], [10, 90]).round(2))
a, b = np.polyfit(R[:, 0], R[:, 2], 1); print("ΔL thân = %.3f·(thân−mặt trước) + %.3f" % (a, b), "tương quan", np.corrcoef(R[:, 0], R[:, 2])[0, 1].round(2))
