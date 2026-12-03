#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
video_mau.py – HỌC MÀU TỪ VIDEO QUAY MÀN HÌNH cho Loop Retouch (bước 1: thử nghiệm).

Người dùng quay màn hình lúc lướt qua các ảnh đã chỉnh (Lightroom, Photos, trình xem bất kỳ). Module này:
  1. trich_khung(video)        : tìm các đoạn DỪNG (màn hình gần như đứng yên ≥ 0,4 s), lấy khung NÉT NHẤT mỗi đoạn,
                                 gộp các đoạn liền nhau cùng một ảnh;
  2. ChiMuc(ds_goc).ghep(khung): tìm đúng ảnh gốc trong timeline (bỏ phiếu SIFT trên mọi ảnh gốc -> 5 ứng viên ->
                                 xác minh bằng RANSAC); ảnh gần giống (chụp liên tiếp) thì so thêm độ khớp viền;
                                 trả về vùng ảnh trong khung (đã bỏ giao diện) + số đo chất lượng;
  3. chuyển màu khung về sRGB  : video gắn nhãn Display P3 thì đổi về sRGB; có thể HIỆU CHUẨN bằng một ảnh gốc
                                 chưa chỉnh có trong video (hieu_chuan / ap_hieu_chuan).
Không phụ thuộc lõi chỉnh ảnh – phần học dùng lại hoc_tu_mau_mo_rong (xem cong_cu/thu_video_mau.py).
"""
import json
import subprocess

import cv2
import numpy as np

FPS_QUET = 8                    # số khung/giây đọc từ video
NGUONG_DUNG = 1.6               # chênh lệch trung bình (mức xám 0-255, ảnh 160 px) dưới mức này = màn hình đứng yên
DUNG_TOI_THIEU = 0.4            # giây
KHOP_TOI_THIEU = 40             # số điểm khớp hợp lệ tối thiểu (giống lõi học cặp ảnh)
CANH_TOI_THIEU = 700            # cạnh dài tối thiểu của ảnh trong khung để học màu tin được


# ---------------------------------------------------------------- đọc video
def thong_tin(duong):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate,pix_fmt,color_space,color_transfer,color_primaries,"
                        "color_range:stream_side_data=rotation:format=duration", "-of", "json", duong],
                       capture_output=True, text=True, check=True)
    j = json.loads(r.stdout)
    s = j["streams"][0]
    s["duration"] = float(j.get("format", {}).get("duration") or 0)
    return s


def doc_khung(duong, fps=FPS_QUET):
    """Sinh (thời điểm giây, ảnh BGR uint8 full-range). Giải mã YUV giới hạn 16-235 -> 0-255 đúng chuẩn."""
    tt = thong_tin(duong)
    W, H = int(tt["width"]), int(tt["height"])
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", duong, "-vf", f"fps={fps},format=bgr24",
                          "-sws_flags", "bicubic+accurate_rnd+full_chroma_int", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE)
    n, co = 0, W * H * 3
    try:
        while True:
            b = p.stdout.read(co)
            if len(b) < co:
                break
            frame = np.frombuffer(b, np.uint8).reshape(H, W, 3)
            if frame.shape[0] != H:
                break
            yield n / fps, frame
            n += 1
    finally:
        p.stdout.close()
        p.wait()


# ---------------------------------------------------------------- màu
_P3_SANG_SRGB = np.array([[1.2249, -0.2247, 0.0], [-0.0420, 1.0419, 0.0], [-0.0197, -0.0786, 1.0979]], np.float32)


def _tuyen_tinh(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def _gamma(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def p3_sang_srgb(bgr):
    f = _tuyen_tinh(bgr[..., ::-1].astype(np.float32) / 255)
    f = f @ _P3_SANG_SRGB.T
    return (_gamma(f)[..., ::-1] * 255 + 0.5).astype(np.uint8)


def la_p3(tt):
    return tt.get("color_primaries") in ("smpte432", "smpte431")


def _dac_trung_mau(f):
    """f: N×3 RGB 0..1 -> đặc trưng bậc 2 (10 cột) cho ánh xạ màu khung -> màu thật."""
    r, g, b = f[:, 0], f[:, 1], f[:, 2]
    return np.stack([r, g, b, r * r, g * g, b * b, r * g, g * b, r * b, np.ones_like(r)], 1)


def hieu_chuan(khung_vung, goc):
    """khung_vung: ảnh (đã cắt) của một ẢNH GỐC CHƯA CHỈNH hiện trên màn hình; goc: chính ảnh gốc đó.
    Học ánh xạ màu khung -> màu thật (lệch do màn hình / hồ sơ màu / nén). Trả về ma trận 10×3 hoặc None."""
    a = can_khop(goc, khung_vung)
    if a is None:
        return None
    g, k, hop = a
    g = cv2.GaussianBlur(g, (0, 0), 1.5)
    k = cv2.GaussianBlur(k, (0, 0), 1.5)
    xam = cv2.cvtColor(g, cv2.COLOR_BGR2GRAY).astype(np.float32)
    canh = cv2.dilate((cv2.Laplacian(xam, cv2.CV_32F, ksize=3) ** 2 > 400).astype(np.uint8), np.ones((5, 5)))
    ok = hop & (canh == 0) & (k.max(2) < 250) & (k.min(2) > 4)
    if ok.sum() < 5000:
        return None
    X = k[ok][:, ::-1].astype(np.float32) / 255
    Y = g[ok][:, ::-1].astype(np.float32) / 255
    if len(X) > 200000:
        chon = np.random.default_rng(0).choice(len(X), 200000, replace=False)
        X, Y = X[chon], Y[chon]
    M, *_ = np.linalg.lstsq(_dac_trung_mau(X), Y, rcond=None)
    return M


def ap_hieu_chuan(bgr, M):
    if M is None:
        return bgr
    f = bgr[..., ::-1].reshape(-1, 3).astype(np.float32) / 255
    y = np.clip(_dac_trung_mau(f) @ M, 0, 1).reshape(bgr.shape)
    return (y[..., ::-1] * 255 + 0.5).astype(np.uint8)


# ---------------------------------------------------------------- tìm đoạn dừng
def _nho_xam(bgr, w=160):
    h = max(1, round(bgr.shape[0] * w / bgr.shape[1]))
    return cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)


def do_net(bgr):
    x = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    s = 1200 / max(x.shape)
    if s < 1:
        x = cv2.resize(x, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(x, cv2.CV_32F).var())


def _chenh_mau(a, b, w=240):
    """Chênh lệch trung bình (0-255) giữa hai khung, ảnh màu thu nhỏ."""
    h = max(1, round(a.shape[0] * w / a.shape[1]))
    x = cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
    y = cv2.resize(b, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
    return float(np.abs(x - y).mean())


def trich_khung(duong, fps=FPS_QUET, ghi=print, chuyen_p3=True):
    """Trả về danh sách {"t": giây, "t_dau", "t_cuoi", "anh": BGR, "net": độ nét} – mỗi phần tử một lần dừng."""
    tt = thong_tin(duong)
    doi_p3 = chuyen_p3 and la_p3(tt)
    ghi(f"Video {tt['width']}×{tt['height']}, {tt['duration']:.1f} s, màu: primaries={tt.get('color_primaries')}"
        f" transfer={tt.get('color_transfer')} range={tt.get('color_range')}" + (" -> đổi P3 sang sRGB" if doi_p3 else ""))
    return tim_dung(doc_khung(duong, fps), fps, ghi, doi_p3)


def trich_tu_anh(ds, ghi=print, p3=True):
    """ds: [(giây, đường dẫn ảnh chụp màn hình)] theo thứ tự thời gian (chụp cửa sổ liên tục, vd screencapture -l).
    Ảnh chụp màn hình trên Mac mang hồ sơ màu của màn hình (Display P3) -> p3=True đổi về sRGB."""
    if len(ds) < 2:
        return []
    fps = (len(ds) - 1) / max(1e-3, ds[-1][0] - ds[0][0])
    ghi(f"{len(ds)} ảnh chụp màn hình, {ds[-1][0] - ds[0][0]:.1f} s (~{fps:.1f} khung/giây)")
    t0 = ds[0][0]
    return tim_dung(((t - t0, cv2.imread(f)) for t, f in ds), fps, ghi, p3)


def tim_dung(nguon, fps, ghi=print, doi_p3=False):
    """nguon: sinh (giây, BGR). Tìm các lần dừng, lấy khung nét nhất mỗi lần."""
    can = max(2, int(round(DUNG_TOI_THIEU * fps)))
    doan, truoc, chay, tot, t_dau = [], None, 0, None, 0.0

    def dong(t_cuoi):
        if chay >= can and tot is not None:
            doan.append({"t": tot[0], "t_dau": t_dau, "t_cuoi": t_cuoi, "anh": tot[1], "net": tot[2]})

    t = 0.0
    for t, fr in nguon:
        nho = _nho_xam(fr)
        d = 999.0 if truoc is None else float(np.abs(nho - truoc).mean())
        truoc = nho
        if d < NGUONG_DUNG:
            if chay == 0:
                t_dau = t
            chay += 1
            n = do_net(fr)
            if tot is None or n > tot[2]:
                tot = (t, fr.copy(), n)
        else:
            dong(t)
            chay, tot = 0, None
    dong(t)
    # gộp các đoạn dừng liền nhau GẦN NHƯ Y HỆT (vd dừng – nhích chuột – dừng). Ngưỡng chặt: ảnh chụp liên tiếp hay
    # ảnh gốc ↔ bản chỉnh của cùng tấm phải được giữ riêng (bước ghép tự chọn khung tốt nhất cho mỗi ảnh gốc)
    gop = []
    for d in doan:
        if gop and _chenh_mau(gop[-1]["anh"], d["anh"]) < 2.0:
            a = gop[-1]
            a["t_cuoi"] = d["t_cuoi"]
            if d["net"] > a["net"]:
                a.update(t=d["t"], anh=d["anh"], net=d["net"])
            continue
        gop.append(d)
    if doi_p3:
        for d in gop:
            d["anh"] = p3_sang_srgb(d["anh"])
    ghi(f"Tìm được {len(gop)} lần dừng (từ {len(doan)} đoạn đứng yên)")
    return gop


# ---------------------------------------------------------------- ghép với ảnh gốc
_SIFT = None


def _sift():
    global _SIFT
    if _SIFT is None:
        _SIFT = cv2.SIFT_create(3000)
    return _SIFT


def _xam_clahe(bgr, canh):
    s = canh / max(bgr.shape[:2])
    x = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else bgr
    return cv2.createCLAHE(2.0, (8, 8)).apply(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY)), min(s, 1.0)


def _diem(bgr, canh, so=3000):
    x, s = _xam_clahe(bgr, canh)
    sift = cv2.SIFT_create(so)
    k, d = sift.detectAndCompute(x, None)
    return np.float32([p.pt for p in k]) / s if k else np.zeros((0, 2), np.float32), d, x.shape


def _cat_vien_phang(bgr, toi_da=0.2):
    """Bỏ dải viền phẳng (nền giao diện) quanh ảnh – khi ảnh đã chỉnh bị crop nhỏ hơn ảnh gốc."""
    x = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    H, W = x.shape
    t, d, tr, p = 0, H, 0, W
    while t < H * toi_da and x[t, tr:p].std() < 2.5:
        t += 1
    while H - d < H * toi_da and x[d - 1, tr:p].std() < 2.5:
        d -= 1
    while tr < W * toi_da and x[t:d, tr].std() < 2.5:
        tr += 1
    while W - p < W * toi_da and x[t:d, p - 1].std() < 2.5:
        p -= 1
    return bgr[t:d, tr:p], (t, d, tr, p)


def can_khop(goc, vung):
    """Đặt ảnh gốc lên đúng vị trí của vùng (cùng cỡ vùng). Trả về (goc_da_can, vung, mặt nạ hợp lệ) hoặc None."""
    k1, d1, _ = _diem(goc, 1600, 4000)
    k2, d2, _ = _diem(vung, 1600, 4000)
    if d1 is None or d2 is None:
        return None
    tot = [a for a, b in cv2.BFMatcher().knnMatch(d1, d2, k=2) if a.distance < 0.75 * b.distance]
    if len(tot) < KHOP_TOI_THIEU:
        return None
    Hh, _ = cv2.findHomography(k1[[a.queryIdx for a in tot]], k2[[a.trainIdx for a in tot]], cv2.RANSAC, 3.0)
    if Hh is None:
        return None
    h, w = vung.shape[:2]
    g = cv2.warpPerspective(goc, Hh, (w, h), flags=cv2.INTER_AREA if goc.shape[1] > w else cv2.INTER_CUBIC)
    hop = cv2.warpPerspective(np.full(goc.shape[:2], 255, np.uint8), Hh, (w, h), flags=cv2.INTER_NEAREST)
    return g, vung, cv2.erode(hop, np.ones((9, 9), np.uint8)) > 0


def nen_tinh(ds_anh, w=640):
    """Trung vị các khung dừng (ảnh xám nhỏ): phần GIAO DIỆN đứng yên giữa các lần dừng, phần ảnh thì đổi."""
    if len(ds_anh) < 3:
        return None
    h = round(ds_anh[0].shape[0] * w / ds_anh[0].shape[1])
    x = [cv2.resize(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), (w, h), interpolation=cv2.INTER_AREA) for a in ds_anh
         if a.shape == ds_anh[0].shape]
    return np.median(np.stack(x), 0).astype(np.float32) if len(x) >= 3 else None


def _bo_giao_dien(khung, nen, hop, nguong=0.85):
    """Thu hẹp hộp ở các mép: hàng / cột mà ≥ 85 % điểm trùng nền tĩnh (giao diện) thì bỏ. Ảnh đã chỉnh bị xoay
    thẳng / cắt làm góc ảnh gốc chiếu ra ngoài phần ảnh đang hiện -> hộp dính thanh công cụ."""
    h, w = nen.shape
    s = w / khung.shape[1]
    x = cv2.resize(cv2.cvtColor(khung, cv2.COLOR_BGR2GRAY), (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
    giong = np.abs(x - nen) < 4
    X0, Y0 = int(hop[0] * s), int(hop[1] * s)
    X1, Y1 = max(X0 + 1, int(hop[2] * s)), max(Y0 + 1, int(hop[3] * s))
    g = giong[Y0:Y1, X0:X1]
    hang, cot = g.mean(1) >= nguong, g.mean(0) >= nguong
    t, d = 0, len(hang)
    while t < d and hang[t]:
        t += 1
    while d > t and hang[d - 1]:
        d -= 1
    tr, ph = 0, len(cot)
    while tr < ph and cot[tr]:
        tr += 1
    while ph > tr and cot[ph - 1]:
        ph -= 1
    if d - t < 0.5 * len(hang) or ph - tr < 0.5 * len(cot):
        return hop
    lo = 2 / s                                             # lề an toàn ~2 điểm ảnh nhỏ
    return (int(hop[0] + tr / s + (lo if tr else 0)), int(hop[1] + t / s + (lo if t else 0)),
            int(hop[0] + ph / s - (lo if ph < len(cot) else 0)), int(hop[1] + d / s - (lo if d < len(hang) else 0)))


class ChiMuc:
    """Chỉ mục SIFT của mọi ảnh gốc trong timeline (ảnh thu nhỏ cạnh dài 1200)."""
    CANH = 1200

    def __init__(self, ds_goc, doc, ghi=print, kho=None):
        """ds_goc: danh sách khoá (đường dẫn); doc(khoá) -> ảnh BGR. kho: OrderedDict giữ điểm đặc trưng giữa các lần
        lập chỉ mục (học từ Evoto: ảnh lân cận khỏi giải mã RAW lại)."""
        self.ds, self.doc, self.cache = list(ds_goc), doc, {}
        mo, nhan, self.kp = [], [], []
        for i, k in enumerate(self.ds):
            if kho is not None and k in kho:
                kho.move_to_end(k)
                pts, d, co = kho[k]
            else:
                img = doc(k)
                pts, d, _ = _diem(img, self.CANH, 1500)
                co = img.shape[:2]
                if kho is not None:
                    kho[k] = (pts, d, co)
                    while len(kho) > 64:
                        kho.popitem(last=False)
            self.kp.append((pts, d, co))
            if d is not None:
                mo.append(d)
                nhan.append(np.full(len(d), i, np.int32))
            if (i + 1) % 25 == 0:
                ghi(f"Đã lập chỉ mục {i + 1}/{len(self.ds)} ảnh gốc")
        self.nhan = np.concatenate(nhan)
        self.flann = cv2.FlannBasedMatcher(dict(algorithm=1, trees=4), dict(checks=64))
        self.flann.add([np.concatenate(mo)])
        self.flann.train()

    def ung_vien(self, d, so=5):
        """Bỏ phiếu: mỗi điểm của khung bầu cho các ảnh có điểm gần gần bằng điểm gần nhất (chịu được ảnh trùng)."""
        k = min(8, len(self.nhan))
        phieu = np.zeros(len(self.ds), np.float32)
        for ms in self.flann.knnMatch(d, k=k):
            if len(ms) < 2:
                continue
            d0, dk = ms[0].distance, ms[-1].distance
            if d0 > 0.8 * dk:                                     # không nổi bật so với điểm thứ k -> nhiễu
                continue
            da = set()
            for m in ms:
                if m.distance <= 1.15 * d0 + 1:
                    da.add(int(self.nhan[m.trainIdx]))
            for i in da:
                phieu[i] += 1.0 / len(da)
        thu_tu = np.argsort(-phieu)[:so]
        return [(int(i), float(phieu[i])) for i in thu_tu if phieu[i] > 3]

    def _xac_minh(self, i, k2, d2):
        k1, d1, (h0, w0) = self.kp[i]
        if d1 is None:
            return None
        tot = [a for a, b in cv2.BFMatcher().knnMatch(d1, d2, k=2) if a.distance < 0.8 * b.distance]
        if len(tot) < 12:
            return None
        Hh, inl = cv2.findHomography(k1[[a.queryIdx for a in tot]], k2[[a.trainIdx for a in tot]], cv2.RANSAC, 4.0)
        if Hh is None:
            return None
        n = int(inl.sum())
        return {"i": i, "so_khop": n, "ti_le": n / len(tot), "H": Hh, "co_goc": (h0, w0)}

    def ghep(self, khung, nen=None, uu_tien=None):
        """khung: ảnh BGR của một lần dừng. Trả về dict kết quả ghép (hoặc {'loi': ...})."""
        Hf, Wf = khung.shape[:2]
        k2, d2, _ = _diem(khung, 1800, 5000)
        if d2 is None or len(d2) < 20:
            return {"loi": "khung không có chi tiết"}
        uv = self.ung_vien(d2)
        kq = [r for r in (self._xac_minh(i, k2, d2) for i, _ in uv) if r]
        if not kq:
            return {"loi": "không thấy ảnh gốc nào khớp", "ung_vien": uv}
        kq.sort(key=lambda r: -r["so_khop"])
        tot = kq[0]
        gan_giong = [r for r in kq[1:] if r["so_khop"] >= 0.7 * tot["so_khop"]]
        if gan_giong:                       # ảnh chụp liên tiếp: chọn theo độ khớp viền sau khi căn
            for r in [tot] + gan_giong:
                r["khop_vien"] = self._khop_vien(r, khung)
            tot = max([tot] + gan_giong, key=lambda r: r["khop_vien"])
            if uu_tien is not None and self.ds[tot["i"]] != uu_tien:   # biết chắc tên ảnh (Evoto báo): ảnh liên tiếp gần
                for r in [kq[0]] + gan_giong:                          # như trùng khít thì theo tên
                    if self.ds[r["i"]] == uu_tien and r["khop_vien"] >= 0.93 * tot["khop_vien"] and \
                            r["so_khop"] >= 0.8 * tot["so_khop"]:
                        tot = r
                        break
        h0, w0 = tot["co_goc"]
        goc4 = np.float32([[0, 0], [w0, 0], [w0, h0], [0, h0]]).reshape(-1, 1, 2)
        p = cv2.perspectiveTransform(goc4, tot["H"]).reshape(-1, 2)
        bi_cat = bool((p[:, 0] < -0.01 * Wf).any() or (p[:, 0] > 1.01 * Wf).any()
                      or (p[:, 1] < -0.01 * Hf).any() or (p[:, 1] > 1.01 * Hf).any())
        x0, y0 = int(np.ceil(max(0, p[:, 0].min()))) + 2, int(np.ceil(max(0, p[:, 1].min()))) + 2
        x1, y1 = int(min(Wf, p[:, 0].max())) - 2, int(min(Hf, p[:, 1].max())) - 2
        if x1 - x0 < 50 or y1 - y0 < 50:
            return {"loi": "vùng ảnh quá nhỏ"}
        if nen is not None:
            x0, y0, x1, y1 = _bo_giao_dien(khung, nen, (x0, y0, x1, y1))
        vung, (t, d, tr, ph) = _cat_vien_phang(khung[y0:y1, x0:x1])
        A = tot["H"][:2, :2]
        r = {"i": tot["i"], "goc": self.ds[tot["i"]], "so_khop": tot["so_khop"], "ti_le": round(tot["ti_le"], 2),
             "vung": vung, "hop": [x0 + tr, y0 + t, x0 + ph, y0 + d], "bi_cat": bi_cat,
             "canh_dai": int(max(vung.shape[:2])), "net": round(do_net(vung), 1),
             "xoay": round(float(np.degrees(np.arctan2(A[1, 0], A[0, 0]))), 2),
             "gan_giong": [self.ds[g["i"]] for g in [kq[0]] + gan_giong if g is not tot]}
        canh_bao = []
        if r["so_khop"] < KHOP_TOI_THIEU:
            canh_bao.append("ít điểm khớp")
        if r["canh_dai"] < CANH_TOI_THIEU:
            canh_bao.append(f"ảnh trên màn hình nhỏ ({r['canh_dai']} px)")
        if bi_cat:
            canh_bao.append("ảnh bị cắt khỏi khung hình / ảnh chỉnh đã crop")
        if r["gan_giong"]:
            canh_bao.append("có ảnh gần giống – nên kiểm tra")
        r["canh_bao"] = canh_bao
        r["dat"] = r["so_khop"] >= KHOP_TOI_THIEU and r["canh_dai"] >= CANH_TOI_THIEU and not bi_cat
        return r

    def _khop_vien(self, r, khung):
        """Tương quan viền (ảnh xám CLAHE) giữa ảnh gốc đã căn và khung – phân biệt ảnh chụp liên tiếp."""
        if r["i"] not in self.cache:
            self.cache[r["i"]] = _xam_clahe(self.doc(self.ds[r["i"]]), self.CANH)
        g, sg = self.cache[r["i"]]
        x, s = _xam_clahe(khung, 1800)
        S = np.diag([s, s, 1.0]) @ r["H"] @ np.diag([1 / sg, 1 / sg, 1.0])
        w = cv2.warpPerspective(g, S, (x.shape[1], x.shape[0]))
        hop = cv2.warpPerspective(np.full(g.shape, 255, np.uint8), S, (x.shape[1], x.shape[0])) > 0

        def vien(a):
            a = cv2.GaussianBlur(a.astype(np.float32), (0, 0), 1.5)
            return np.hypot(cv2.Sobel(a, cv2.CV_32F, 1, 0), cv2.Sobel(a, cv2.CV_32F, 0, 1))
        a, b = vien(w)[hop], vien(x)[hop]
        a, b = a - a.mean(), b - b.mean()
        return float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6))


def ghep_tat_ca(chi_muc, ds_khung, ghi=print):
    """Ghép từng khung; mỗi ảnh gốc chỉ giữ khung tốt nhất (đạt chuẩn trước, rồi nhiều điểm khớp, rồi ảnh to)."""
    kq = []
    nen = nen_tinh([k["anh"] for k in ds_khung])
    for n, k in enumerate(ds_khung):
        r = chi_muc.ghep(k["anh"], nen)
        r.update(t=k["t"], t_dau=k["t_dau"], t_cuoi=k["t_cuoi"], so=n)
        kq.append(r)
        ghi(f"Khung {n + 1}/{len(ds_khung)} ({k['t']:.1f} s): " +
            (f"{r['loi']}" if "loi" in r else f"{r['goc']} – {r['so_khop']} điểm khớp, {r['canh_dai']} px"
             + (f" [{'; '.join(r['canh_bao'])}]" if r["canh_bao"] else "")))
    # một ảnh gốc có nhiều khung: khung có màu gần ảnh gốc hơn hẳn các khung kia = ẢNH CHƯA CHỈNH (người dùng lướt
    # qua cả bản gốc) -> không học từ nó (sẽ học ra "không chỉnh gì"), dùng nó để hiệu chuẩn màu màn hình
    nhom = {}
    for r in kq:
        if "loi" not in r:
            nhom.setdefault(r["goc"], []).append(r)
    for g, ds in nhom.items():
        if len(ds) < 2:
            continue
        img = chi_muc.doc(g)
        for r in ds:
            r["lech_goc"] = lech_mau(img, r["vung"])
        ds.sort(key=lambda r: r["lech_goc"])
        if ds[0]["lech_goc"] * 2 < ds[1]["lech_goc"]:
            ds[0]["chua_chinh"] = True
            ds[0]["canh_bao"].append("giống ảnh gốc chưa chỉnh – dùng để hiệu chuẩn, không học")
            ghi(f"Khung {ds[0]['t']:.1f} s là ảnh gốc CHƯA CHỈNH của {g} (lệch {ds[0]['lech_goc']:.1f} so với "
                f"{ds[1]['lech_goc']:.1f})")
    tot = {}
    for r in kq:
        if "loi" in r or r.get("chua_chinh"):
            continue
        diem = (r["dat"], r["so_khop"] * min(1.0, r["canh_dai"] / 1500))
        if r["goc"] not in tot or diem > tot[r["goc"]][0]:
            tot[r["goc"]] = (diem, r)
    for r in kq:
        r["chon"] = "loi" not in r and r["goc"] in tot and tot[r["goc"]][1] is r
    return kq


def lech_mau(goc, vung):
    """Chênh lệch màu trung bình (0-255) giữa ảnh gốc đã căn khớp và vùng ảnh trong khung; 1e9 nếu không căn được."""
    ck = can_khop(goc, vung)
    if ck is None:
        return 1e9
    g, k, hop = ck
    return float(np.abs(cv2.GaussianBlur(g, (0, 0), 2).astype(np.float32) -
                        cv2.GaussianBlur(k, (0, 0), 2))[hop].mean())


def khung_hieu_chuan(kq):
    """Các kết quả ghép được nhận là ảnh gốc chưa chỉnh (dùng hieu_chuan)."""
    return [r for r in kq if r.get("chua_chinh")]
