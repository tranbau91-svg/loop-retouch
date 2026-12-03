"""Kiểm tra da thân & khử nhiễu màu trên ảnh GIỮ RIÊNG, dựng đúng đường Loop (khung 'mac' như lúc học) so Evoto."""
import sys, os, json, cv2, numpy as np, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import loop_retouch as lr, loi_chinh_anh as ca, lop_chinh as lc, da_moi as dm
lr.DA.id = "20261201214147-1a74ac"; lr.dat_che_do_raw("mac")
GOC = os.path.dirname(os.path.abspath(__file__))
TEP = {os.path.basename(f): f for f in json.load(open(os.path.expanduser("~/Library/Application Support/LoopRetouch/du_an/20261201214147-1a74ac/du_an.json")))["anh"]}
KT = [r["ten"] for r in json.load(open(GOC + "/chon_50.json")) if r["kiem_tra"]]
g = lambda x, s: cv2.GaussianBlur(x, (0, 0), max(0.5, s))
kq = []; o = []
for ten in KT:
    f = TEP[ten]; goc = lr.doc_anh(f); s = 3000 / max(goc.shape[:2]); src = cv2.resize(goc, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    mats = lr._mats_day_du(src); ts = dict(lr.doc_phien(f)["ts"]); ts.update(da_moi=100, ev_bat=0)
    A = ca.chinh(src.copy(), [dict(x) for x in mats], ca.doc_tham_so(dict(ts, dm_than=0, dm_nhieu=0)))
    t = time.time(); B = ca.chinh(src.copy(), [dict(x) for x in mats], ca.doc_tham_so(ts)); tt = time.time() - t
    E = cv2.resize(cv2.imread(f"{GOC}/evoto_xuat/{ten[:-4]}.jpg"), (src.shape[1], src.shape[0]), interpolation=cv2.INTER_AREA)
    gg = lambda x: cv2.cvtColor(cv2.resize(x, None, fx=.5, fy=.5), cv2.COLOR_BGR2GRAY).astype(np.float32); M = np.eye(3, dtype=np.float32)
    _, M = cv2.findTransformECC(gg(A), gg(E), M, cv2.MOTION_HOMOGRAPHY, (3, 100, 1e-6), None, 5); S = np.diag([2, 2, 1]).astype(np.float32); M = S @ M @ np.linalg.inv(S)
    E = cv2.warpPerspective(E, M, (E.shape[1], E.shape[0]), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
    H, W = A.shape[:2]; lc.dat_mats(mats, src)
    than = lc._mat_na_nguoi(mats, W, H, (2,)) > 0.6; mat = lc._mat_na_nguoi(mats, W, H, (3,)) > 0.3
    than &= ~cv2.dilate(mat.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool)
    nguoi = lc._mat_na_nguoi(mats, W, H, (1, 2, 3, 4, 5)) > 0.2; nen = ~cv2.dilate(nguoi.astype(np.uint8), np.ones((21, 21), np.uint8)).astype(bool)
    Lab = [cv2.cvtColor(X.astype(np.float32) / 255, cv2.COLOR_BGR2LAB) for X in (A, B, E)]
    r = {"than_dL": dm.THONG_KE.get("than_dL")}
    if than.sum() > 2000:
        for nm, X in (("cu", Lab[0]), ("moi", Lab[1])): r["than_" + nm] = round(float(np.mean(X[..., 0][than] - Lab[2][..., 0][than])), 2)
        if len(o) < 4:
            ys, xs = np.nonzero(than); cy, cx = int(np.median(ys)), int(np.median(xs)); hh = 500
            sl = (slice(max(0, cy - hh), cy + hh), slice(max(0, cx - int(hh * 1.3)), cx + int(hh * 1.3)))
            rr = [cv2.resize(X[sl], (420, int(420 * X[sl].shape[0] / X[sl].shape[1]))) for X in (A, B, E)]
            for im, t in zip(rr, ("Loop truoc", "Loop moi", "Evoto")): cv2.putText(im, t, (6, 22), 0, 0.7, (255, 255, 255), 2)
            o.append(np.hstack(rr))
    if nen.sum() > 20000:
        for nm, X in (("cu", Lab[0]), ("moi", Lab[1])):
            for c, k in ((1, "a"), (2, "b")):
                d = lambda Y: (Y[..., c] - g(Y[..., c], 1.0))[nen]; r[f"hat{k}_{nm}"] = round(float(np.std(d(X)) / np.std(d(Lab[2]))), 3)
    r["s"] = round(tt, 1); kq.append(r); print(ten, r, flush=True)
k = lambda n: [x[n] for x in kq if n in x and x[n] is not None]
print("TB", {n: round(float(np.median(k(n))), 3) for n in ("than_cu", "than_moi", "hata_cu", "hata_moi", "hatb_cu", "hatb_moi", "s")},
      "| |chênh| than tv:", round(float(np.median(np.abs(k("than_cu")))), 2), "->", round(float(np.median(np.abs(k("than_moi")))), 2))
if o:
    w = max(x.shape[1] for x in o); cv2.imwrite(GOC + "/kiem_tra_than.jpg", np.vstack([cv2.copyMakeBorder(x, 0, 0, 0, w - x.shape[1], cv2.BORDER_CONSTANT) for x in o]), [cv2.IMWRITE_JPEG_QUALITY, 90])
lr.dat_che_do_raw("evoto")
