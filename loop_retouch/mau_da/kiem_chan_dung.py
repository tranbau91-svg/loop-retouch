"""KIỂM CHỨNG "HỌC CHÂN DUNG TỪNG ẢNH": học từ BẢN XEM TRƯỚC Evoto (mau_da/cd_xem_truoc) rồi áp lên Loop dựng ở 3000 px,
so với ẢNH EVOTO XUẤT đủ độ phân giải (mau_da/evoto_xuat) – thứ Loop chưa từng thấy khi học:
  - hình học: dòng quang học còn lại (Loop ↔ Evoto) trong vùng người, trước / sau khi áp bóp hình;
  - sáng tối / màu từng vùng (da, cổ, mũi, mắt, mày, môi, răng, tóc): |ΔL|, ΔE trung vị sau khi đã bù hình học.
Ra: số đo + tờ so sánh mau_da/kiem_chan_dung_*.jpg"""
import sys, os, json, time
GOC = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(GOC))
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
import cv2, numpy as np
import loop_retouch as lr, loi_chinh_anh as ca, lop_chinh as lc, mat_na_ai as mna, chan_dung_hoc as cdh
lr.DA.id = "20261201214147-1a74ac"; lr.dat_che_do_raw("evoto")
TEP = {os.path.basename(f): f for f in json.load(open(os.path.expanduser("~/Library/Application Support/LoopRetouch/du_an/20261201214147-1a74ac/du_an.json")))["anh"]}
VUNG = {"da": (1,), "co": (14,), "mui": (10,), "mat": (4, 5), "may": (2, 3), "moi": (12, 13), "rang": (11,), "toc": (17,)}
TAT = dict(ev_bat=0, da_moi=0, cd_dang=0, cd_tong=0, **{k: 0 for k in lr.DA_CU + lr.DA_CU_AI})


def dung(g, ts, canh):
    s = canh / max(g.shape[:2])
    x = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    mats = lr._mats_day_du(x)
    return ca.chinh(x.copy(), [dict(m) for m in mats], ca.doc_tham_so(dict(ts, **TAT))), mats


def dong(a, b):
    d = cdh._dis()
    return d.calc(cdh._xam_chuan(b), cdh._xam_chuan(a), None)     # b(x) ≈ a(x + G)


def main(ds, so_to=6):
    kq, to = [], []
    for ten in ds:
        f = TEP[ten]; B = cv2.imread(f"{GOC}/cd_xem_truoc/{ten[:-4]}.png"); E = cv2.imread(f"{GOC}/evoto_xuat/{ten[:-4]}.jpg")
        if B is None or E is None:
            continue
        t0 = time.time()
        g = lr.doc_anh(f); ts = dict((lr.doc_phien(f) or {}).get("ts") or {})
        L, mats = dung(g, ts, max(B.shape[:2]))                       # Loop dựng cỡ bản xem trước
        H, W = L.shape[:2]
        nguoi = lc._mat_na_nguoi_cu(mats, W, H, (1, 2, 3, 4, 5))
        du = cdh.hoc(L, B, nguoi)
        t_hoc = time.time() - t0
        if du is None:
            print(ten, "không có người"); continue
        R0, m3 = dung(g, ts, 3000)                                    # Loop dựng 3000 px (chưa chân dung)
        R1 = cdh.ap(R0, du, 1.0, 1.0)
        H3, W3 = R0.shape[:2]
        Ec = cv2.resize(E, (W3, H3), interpolation=cv2.INTER_AREA)
        ng3 = lc._mat_na_nguoi_cu(m3, W3, H3, (1, 2, 3, 4, 5)) > 0.2
        nen = ~cv2.dilate(ng3.astype(np.uint8), np.ones((61, 61), np.uint8)).astype(bool)
        # căn ảnh xuất về Loop bằng mô hình CO GIÃN ĐỀU (SIFT, mọi điểm khớp) – KHÔNG căn theo nền: Evoto kéo chân dài giãn
        # cả dải ngang (nền lẫn người), căn theo nền sẽ nuốt mất một phần bóp hình -> phép đo sai (đo 03/12)
        Ms = cdh.can_dac_trung(R0, Ec)[0]
        if Ms is not None:
            Ec = cv2.warpPerspective(Ec, Ms, (W3, H3), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
        vn = cv2.dilate(ng3.astype(np.uint8), np.ones((21, 21), np.uint8)).astype(bool)
        bien = np.zeros((H3, W3), bool); bien[30:-30, 30:-30] = True                 # bỏ mép ảnh (dòng quang học kém)
        r = {"anh": ten, "s_hoc": round(t_hoc, 1), **{k: v for k, v in du["bc"].items() if k in ("dich_p95_px", "can_toan_canh", "logo_pt")}}
        gx, gy = np.meshgrid(np.arange(W3, dtype=np.float32), np.arange(H3, dtype=np.float32))
        m3 = mna.phan_vung_mat_chi_tiet(R0, m3)
        for nm, R in (("truoc", R0), ("sau", R1)):
            G = cv2.GaussianBlur(dong(R, Ec), (0, 0), 3)                # Ec(x) ≈ R(x + G)
            mag = np.hypot(G[..., 0], G[..., 1])[vn]
            r[f"hinh_{nm}_tv"], r[f"hinh_{nm}_p95"] = round(float(np.median(mag)), 2), round(float(np.percentile(mag, 95)), 2)
            mn = np.hypot(G[..., 0], G[..., 1])[~vn & bien]                 # NỀN (Evoto kéo chân dài giãn cả dải nền)
            r[f"nen_{nm}_tv"], r[f"nen_{nm}_p95"] = round(float(np.median(mn)), 2), round(float(np.percentile(mn, 95)), 2)
            Rw = cv2.remap(R, gx + G[..., 0], gy + G[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            lab = lambda X: cv2.cvtColor(cv2.GaussianBlur(X, (0, 0), 2).astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
            D = lab(Ec) - lab(Rw)
            for v, lbl in VUNG.items():
                mm = np.zeros((H3, W3), bool)
                for fz in m3:
                    if fz.get("fp") is None: continue
                    x0, y0, x1, y1, n = fz["fp"]; x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
                    mm[y0:y1, x0:x1] |= np.isin(cv2.resize(n, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST), lbl)
                mm = cv2.erode(mm.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
                if mm.sum() > 60:
                    r[f"{v}_dL_{nm}"] = round(float(np.median(D[..., 0][mm])), 2)
                    r[f"{v}_dE_{nm}"] = round(float(np.median(np.linalg.norm(D[mm], axis=1))), 2)
        kq.append(r); print(json.dumps(r, ensure_ascii=False), flush=True)
        if len(to) < so_to and m3:
            fz = max(m3, key=lambda q: q["box"][2]); x, y, w, h = [int(v) for v in fz["box"]]
            c = int(max(w, h) * 1.5); cx, cy = x + w // 2, y + h // 2
            sl = (slice(max(0, cy - c // 2), cy + c // 2), slice(max(0, cx - c // 2), cx + c // 2))
            rr = [cv2.resize(X[sl], (420, 420), interpolation=cv2.INTER_AREA) for X in (R0, R1, Ec)]
            for im, t in zip(rr, ("Loop truoc", "Loop + chan dung hoc", "Evoto xuat")):
                cv2.putText(im, t, (8, 24), 0, 0.65, (0, 0, 0), 3); cv2.putText(im, t, (8, 24), 0, 0.65, (255, 255, 255), 1)
            toan = [cv2.resize(X, (420, 420 * H3 // W3) if W3 >= H3 else (420 * W3 // H3, 420), interpolation=cv2.INTER_AREA) for X in (R0, R1, Ec)]
            toan = [cv2.copyMakeBorder(t_, 0, 420 - t_.shape[0], 0, 420 - t_.shape[1], cv2.BORDER_CONSTANT) for t_ in toan]
            to.append(np.vstack([np.hstack(rr), np.hstack(toan)]))
    if to:
        cv2.imwrite(f"{GOC}/kiem_chan_dung_mat{os.environ.get('HAU_TO', '')}.jpg", np.vstack([t[:420] for t in to]), [cv2.IMWRITE_JPEG_QUALITY, 90])
        cv2.imwrite(f"{GOC}/kiem_chan_dung_toan{os.environ.get('HAU_TO', '')}.jpg", np.vstack([t[420:] for t in to]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    json.dump(kq, open(f"{GOC}/kiem_chan_dung{os.environ.get('HAU_TO', '')}.json", "w"), ensure_ascii=False, indent=1)
    tv = lambda k: round(float(np.median([x[k] for x in kq if k in x])), 2) if any(k in x for x in kq) else None
    print("TRUNG VỊ", len(kq), "ảnh | hình học tv", tv("hinh_truoc_tv"), "->", tv("hinh_sau_tv"), "| p95", tv("hinh_truoc_p95"), "->", tv("hinh_sau_p95"))
    print("   nền: tv", tv("nen_truoc_tv"), "->", tv("nen_sau_tv"), "| p95", tv("nen_truoc_p95"), "->", tv("nen_sau_p95"))
    lam_te = [x["anh"] for x in kq if x.get("hinh_sau_p95", 0) > x.get("hinh_truoc_p95", 0) + 0.3 or x.get("nen_sau_p95", 0) > x.get("nen_truoc_p95", 0) + 0.3]
    print("   ảnh bị làm lệch thêm (người hoặc nền, > 0,3 px):", len(lam_te), lam_te)
    for v in VUNG:
        print(f"  {v:5s} |ΔL| {tv(v + '_dL_truoc')} -> {tv(v + '_dL_sau')}   ΔE {tv(v + '_dE_truoc')} -> {tv(v + '_dE_sau')}")


if __name__ == "__main__":
    ds = sys.argv[1:] or sorted(os.path.basename(p)[:-4] + ".RW2" for p in __import__("glob").glob(GOC + "/cd_xem_truoc/*.png"))
    main(ds)
