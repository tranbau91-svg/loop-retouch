"""Chuẩn bị cặp học da: RAW -> màu Loop (đã học từ Evoto, chưa làm da) và ảnh Evoto xuất (có làm da), cùng cỡ 3000 px,
căn khớp (dịch toàn ảnh + bản đồ chỗ Evoto bóp hình như xoá nọng cằm), kèm khuôn mặt (điểm mốc + phân vùng 19 lớp).
Ra: mau_da/cap2/<tên>.{mau.jpg, ev.jpg, npz}. Chạy lại thì bỏ qua cặp đã có."""
import json, os, sys, glob, pickle
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
GOC = os.path.dirname(os.path.abspath(__file__))
os.chdir(os.path.dirname(GOC)); sys.path.insert(0, ".")
import cv2, numpy as np
import loop_retouch as lr, loi_chinh_anh as ca, mat_na_ai as mna
lr.DA.id = "20261201214147-1a74ac"; lr.dat_che_do_raw()
TEP = {os.path.basename(f): f for f in json.load(open(os.path.expanduser(
    "~/Library/Application Support/LoopRetouch/du_an/20261201214147-1a74ac/du_an.json")))["anh"]}
CANH = 3000
nguon = [(p, "50") for p in sorted(glob.glob(GOC + "/evoto_xuat/*.jpg"))] + \
        [(p, "30_11") for p in sorted(glob.glob(GOC + "/evoto_30_11/*.jpg"))]
for duong, bo in nguon:
    ten = os.path.splitext(os.path.basename(duong))[0]
    ra = f"{GOC}/cap2/{ten}"
    if os.path.exists(ra + ".npz"):
        continue
    try:
        f = TEP[ten + ".RW2"]
        g = lr.doc_anh(f); ev = cv2.imread(duong)
        if ev.shape[:2] != g.shape[:2]:
            ev = cv2.resize(ev, (g.shape[1], g.shape[0]), interpolation=cv2.INTER_AREA)
        s = CANH / max(g.shape[:2])
        g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        ev = cv2.resize(ev, (g.shape[1], g.shape[0]), interpolation=cv2.INTER_AREA)
        mats = lr._mats_day_du(g)
        ts = dict((lr.doc_phien(f) or {}).get("ts") or {}); ts["ev_bat"] = 0
        mau = ca.chinh(g.copy(), [dict(x) for x in mats], ca.doc_tham_so(ts))
        # căn: (1) phối cảnh toàn ảnh bằng ECC (Evoto sửa méo ống kính -> ảnh phóng ~1,2 %, góc lệch ~15 px);
        # (2) tinh chỉnh bằng dòng quang học LÀM MƯỢT mạnh (chỉ sửa hình học, không "căn mất" phần da Evoto sửa);
        # (3) phần dòng còn lại sau căn = chỗ Evoto bóp hình (xoá nọng cằm, đầy mặt) -> 'lech' để bỏ khi đo.
        def xam(x, k):
            return cv2.cvtColor(cv2.resize(x, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        a, b = xam(mau, 0.25).astype(np.float32), xam(ev, 0.25).astype(np.float32)
        M = np.eye(3, dtype=np.float32)
        _, M = cv2.findTransformECC(a, b, M, cv2.MOTION_HOMOGRAPHY,
                                    (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6), None, 5)
        S = np.diag([4, 4, 1]).astype(np.float32)
        M = S @ M @ np.linalg.inv(S)
        ev = cv2.warpPerspective(ev, M, (ev.shape[1], ev.shape[0]), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                                 borderMode=cv2.BORDER_REFLECT)
        dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        fl = dis.calc(xam(mau, 0.5), xam(ev, 0.5), None)
        fm = cv2.resize(cv2.GaussianBlur(fl, (0, 0), 30), (ev.shape[1], ev.shape[0])) * 2
        gx, gy = np.meshgrid(np.arange(ev.shape[1], dtype=np.float32), np.arange(ev.shape[0], dtype=np.float32))
        ev = cv2.remap(ev, gx + fm[..., 0], gy + fm[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        fl2 = cv2.GaussianBlur(dis.calc(xam(mau, 0.5), xam(ev, 0.5), None), (0, 0), 3)
        lech = cv2.resize(np.hypot(fl2[..., 0], fl2[..., 1]) * 2, (g.shape[1], g.shape[0]))
        dx, dy = float(M[0, 2]), float(M[1, 2])
        mats = mna.phan_vung_mat_chi_tiet(mau, mats)
        mm = [{"box": [float(v) for v in m["box"]], "lm": None if m.get("lm") is None else np.asarray(m["lm"], np.float32),
               "fp": m.get("fp")} for m in mats]
        cv2.imwrite(ra + ".mau.jpg", mau, [cv2.IMWRITE_JPEG_QUALITY, 97])
        cv2.imwrite(ra + ".ev.jpg", ev, [cv2.IMWRITE_JPEG_QUALITY, 97])
        np.savez_compressed(ra + ".npz", lech=np.clip(lech * 10, 0, 255).astype(np.uint8),
                            mats=np.frombuffer(pickle.dumps(mm), np.uint8), dich=np.float32([dx, dy]), M=M, bo=bo)
        print(ten, bo, "mặt", len(mm), "dịch", round(dx, 2), round(dy, 2), "tỉ lệ", round(float(M[0, 0]), 4), "lệch>2px %", round(float((lech > 2).mean() * 100), 2), flush=True)
    except Exception as e:
        print(ten, "LỖI", e, flush=True)
print("xong")
