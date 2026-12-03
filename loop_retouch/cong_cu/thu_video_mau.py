#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
thu_video_mau.py – THỬ NGHIỆM học màu từ video quay màn hình (bước 1, chạy bằng dòng lệnh, không đụng phần mềm).

  # A. Tạo video GIẢ LẬP quay màn hình từ ảnh gốc + một cài sẵn làm "bản chỉnh thật" (đo được ΔE ngay):
  python cong_cu/thu_video_mau.py tao --goc "ANH CHINH THU" --cai-san "Mẫu 1" --ra /tmp/thu_video [--lech-p3] [--hieu-chuan]

  # B. Chạy trên video (giả lập hoặc THẬT):
  python cong_cu/thu_video_mau.py chay --video quay.mov --goc <thư mục ảnh gốc> --ra <thư mục kết quả>
         [--that <thư mục ảnh đã xuất thật, cùng tên gốc>] [--hieu-chuan <tên ảnh gốc chưa chỉnh có trong video>]

Kết quả: bao_cao.json, bang_so_sanh.jpg (khung trích | ảnh gốc | học từ video | bản thật), và bảng ΔE2000 khi có
--that: so "học từ video" với "học từ file xuất thật" -> biết video làm mất bao nhiêu độ chính xác.
Không ghi gì vào CAI SAN (thư mục cài sẵn được đổi sang thư mục tạm trong lúc chạy).
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, GOC)
os.environ.setdefault("LOOP_RETOUCH_DU_LIEU", tempfile.mkdtemp(prefix="lr_thu_video_"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

import loi_chinh_anh as ca  # noqa: E402
import video_mau as vm  # noqa: E402

CANH_LAM_VIEC = 1800
LECH_CAN_HIEU_CHUAN = 4.0      # thử giả lập: lệch P3 nhỏ (3,0) thì hiệu chuẩn không lợi -> chỉ bật khi lệch lớn
DUOI = (".jpg", ".jpeg", ".png", ".tif", ".tiff")


def _lr():
    import loop_retouch as lr  # noqa: E402  (nạp phần mở rộng: học thích ứng, áp màu 3 bước)
    return lr


def doc(duong):
    return ca.doc_anh_bytes(open(duong, "rb").read(), os.path.basename(duong))


def ds_anh(thu_muc):
    return sorted(f for f in glob.glob(os.path.join(thu_muc, "*")) if f.lower().endswith(DUOI)
                  and not os.path.basename(f).startswith("."))


def mats_cua(img):
    m = ca.tim_mat(img, ca.THU_MUC_GOC)
    m = ca.nhan_dien_vai(img, m, ca.THU_MUC_GOC)
    m = ca.phan_vung_nguoi(img, m, ca.THU_MUC_GOC)
    return ca.phan_vung_than(img, m, ca.THU_MUC_GOC)


def ap_cai_san(img, mats, ten, thu_muc, tat_chi_tiet=False):
    lr = _lr()
    d = json.load(open(os.path.join(thu_muc, ten + ".json"), encoding="utf-8"))
    if tat_chi_tiet:
        d.update(hoc_d1=0, hoc_d2=0, hoc_d3=0, hoc_d4=0)
    cu = ca.THU_MUC_CONG_THUC
    ca.THU_MUC_CONG_THUC = thu_muc
    try:
        p = ca.doc_tham_so(lr.cai_san_3_buoc(d))
        return ca.chinh(img.copy(), [dict(m) for m in mats], p)
    finally:
        ca.THU_MUC_CONG_THUC = cu


def hoc(goc, mau, ten, thu_muc):
    lr = _lr()
    cu = ca.THU_MUC_CONG_THUC
    ca.THU_MUC_CONG_THUC = thu_muc
    try:
        return lr.hoc_tu_mau_mo_rong(goc, mau, ten, thu_muc, ghi=lambda *a: None)
    finally:
        ca.THU_MUC_CONG_THUC = cu


# ---------------------------------------------------------------- ΔE2000
def _lab(bgr):
    return cv2.cvtColor(bgr[..., ::-1].astype(np.float32) / 255, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float64)


def de2000(a_bgr, b_bgr):
    L1, a1, b1 = _lab(a_bgr).T
    L2, a2, b2 = _lab(b_bgr).T
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cm = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cm ** 7 / (Cm ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p, h2p = np.degrees(np.arctan2(b1, a1p)) % 360, np.degrees(np.arctan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(C1p * C2p == 0, 0, dh)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))
    Lm, Cmp = (L1 + L2) / 2, (C1p + C2p) / 2
    hs = h1p + h2p
    hm = np.where(C1p * C2p == 0, hs, np.where(np.abs(h1p - h2p) <= 180, hs / 2,
                                               np.where(hs < 360, (hs + 360) / 2, (hs - 360) / 2)))
    T = (1 - 0.17 * np.cos(np.radians(hm - 30)) + 0.24 * np.cos(np.radians(2 * hm))
         + 0.32 * np.cos(np.radians(3 * hm + 6)) - 0.20 * np.cos(np.radians(4 * hm - 63)))
    SL = 1 + 0.015 * (Lm - 50) ** 2 / np.sqrt(20 + (Lm - 50) ** 2)
    SC, SH = 1 + 0.045 * Cmp, 1 + 0.015 * Cmp * T
    RT = -2 * np.sqrt(Cmp ** 7 / (Cmp ** 7 + 25 ** 7)) * np.sin(np.radians(60 * np.exp(-((hm - 275) / 25) ** 2)))
    return np.sqrt((dLp / SL) ** 2 + (dCp / SC) ** 2 + (dHp / SH) ** 2 + RT * (dCp / SC) * (dHp / SH))


def so_de(a, b):
    if a.shape != b.shape:
        b = cv2.resize(b, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_AREA)
    a, b = a[::2, ::2], b[::2, ::2]
    d = de2000(a, b)
    return {"tb": round(float(d.mean()), 2), "trung_vi": round(float(np.median(d)), 2),
            "p95": round(float(np.percentile(d, 95)), 2), "duoi3": round(float((d < 3).mean() * 100), 1)}


# ---------------------------------------------------------------- A. tạo video giả lập
def _srgb_sang_p3(bgr):
    M = np.linalg.inv(vm._P3_SANG_SRGB)
    f = vm._tuyen_tinh(bgr[..., ::-1].astype(np.float32) / 255) @ M.T
    return (vm._gamma(f)[..., ::-1] * 255 + 0.5).astype(np.uint8)


def _man_hinh(anh, W=2560, H=1600, dich=0.0, anh_ke=None, chuot=(0, 0), phim=()):
    """Vẽ một khung 'giao diện trình xem ảnh': nền tối, thanh trái, thanh trên, dải ảnh nhỏ dưới, ảnh giữa."""
    m = np.full((H, W, 3), 30, np.uint8)
    m[:, :260] = 42
    m[:64] = 48
    for y in range(110, 900, 56):
        cv2.rectangle(m, (24, y), (230, y + 30), (70, 70, 70), -1)
    vung = (290, 90, W - 30, H - 200)
    vw, vh = vung[2] - vung[0], vung[3] - vung[1]

    def dat(img, dx):
        s = min(vw / img.shape[1], vh / img.shape[0]) * 0.96
        im = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        x = int(vung[0] + (vw - im.shape[1]) / 2 + dx)
        y = int(vung[1] + (vh - im.shape[0]) / 2)
        x0, x1 = max(x, 260), min(x + im.shape[1], W)
        if x1 > x0:
            m[y:y + im.shape[0], x0:x1] = im[:, x0 - x:x1 - x]
    dat(anh, -dich * vw)
    if anh_ke is not None and dich > 0:
        dat(anh_ke, (1 - dich) * vw)
    m[:, :260] = np.maximum(m[:, :260], 42) if dich else m[:, :260]
    x = 300
    for p in phim:
        t = cv2.resize(p, (int(120 * p.shape[1] / p.shape[0]), 120), interpolation=cv2.INTER_AREA)
        if x + t.shape[1] > W:
            break
        m[H - 160:H - 40, x:x + t.shape[1]] = t
        x += t.shape[1] + 14
    cx, cy = map(int, chuot)
    tri = np.array([[cx, cy], [cx, cy + 34], [cx + 10, cy + 25], [cx + 24, cy + 24]], np.int32)
    cv2.fillPoly(m, [tri], (250, 250, 250))
    cv2.polylines(m, [tri], True, (0, 0, 0), 2)
    return m


def tao(a):
    os.makedirs(a.ra, exist_ok=True)
    tam = tempfile.mkdtemp(prefix="lr_cs_")
    for f in os.listdir(ca.THU_MUC_CONG_THUC):          # so tên theo NFC (macOS / exFAT lưu tên dạng NFD)
        ten, duoi = os.path.splitext(f)
        if unicodedata.normalize("NFC", ten) == unicodedata.normalize("NFC", a.cai_san):
            shutil.copy(os.path.join(ca.THU_MUC_CONG_THUC, f), os.path.join(tam, a.cai_san + duoi))
    if not os.path.exists(os.path.join(tam, a.cai_san + ".json")):
        sys.exit(f"Không thấy cài sẵn '{a.cai_san}' trong CAI SAN")
    d_goc, d_that = os.path.join(a.ra, "goc"), os.path.join(a.ra, "that")
    os.makedirs(d_goc, exist_ok=True)
    os.makedirs(d_that, exist_ok=True)
    da_chinh, goc_ds = [], []
    for f in ds_anh(a.goc):
        ten = os.path.splitext(os.path.basename(f))[0]
        img = ca.thu_nho(doc(f), 2400)
        print("Chỉnh 'thật' bằng cài sẵn:", ten)
        out = ap_cai_san(img, mats_cua(img), a.cai_san, tam)
        cv2.imwrite(os.path.join(d_goc, ten + ".jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        cv2.imwrite(os.path.join(d_that, ten + ".png"), out)
        da_chinh.append(out)
        goc_ds.append(img)
    fps, giu, chuyen = 30, 1.2, 0.4
    trinh = [(g, True) for g in goc_ds[:1]] if a.hieu_chuan else []
    trinh += [(x, False) for x in da_chinh]
    phim = [x for x in da_chinh]
    duong = os.path.join(a.ra, "video.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "2560x1600",
                          "-r", str(fps), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv",
                          "-c:v", "libx264", "-crf", str(a.crf), "-preset", "fast", "-pix_fmt", "yuv420p",
                          "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                          "-color_range", "tv", duong], stdin=subprocess.PIPE)
    rng = np.random.default_rng(1)
    for k, (img, _) in enumerate(trinh):
        ke = trinh[k + 1][0] if k + 1 < len(trinh) else None
        c0 = rng.uniform([800, 400], [2200, 1200])
        for n in range(int(giu * fps)):
            c = c0 + (n > fps * 0.6) * (n - fps * 0.6) * np.array([3, 1])      # chuột nhích ở nửa sau
            fr = _man_hinh(img, chuot=c, phim=phim)
            p.stdin.write((_srgb_sang_p3(fr) if a.lech_p3 else fr).tobytes())
        if ke is not None:
            for n in range(int(chuyen * fps)):
                x = (n + 1) / (chuyen * fps)
                fr = _man_hinh(img, dich=x * x * (3 - 2 * x), anh_ke=ke, chuot=c0, phim=phim)
                p.stdin.write((_srgb_sang_p3(fr) if a.lech_p3 else fr).tobytes())
    p.stdin.close()
    p.wait()
    print("Đã tạo:", duong, "| ảnh gốc:", d_goc, "| bản chỉnh thật:", d_that,
          "| lệch màu P3 (không gắn nhãn):" if a.lech_p3 else "", "có" if a.lech_p3 else "")


# ---------------------------------------------------------------- B. chạy
def _anh_nho(img, h=360):
    return cv2.resize(img, (int(img.shape[1] * h / img.shape[0]), h), interpolation=cv2.INTER_AREA)


def _nhan(img, chu):
    img = img.copy()
    cv2.rectangle(img, (0, 0), (img.shape[1], 30), (0, 0, 0), -1)
    cv2.putText(img, chu, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    return img


def chay(a):
    t0 = time.time()
    os.makedirs(a.ra, exist_ok=True)
    print("== 1. Trích khung từ video")
    khung = vm.trich_khung(a.video)
    print("== 2. Lập chỉ mục ảnh gốc và ghép")
    goc_ds = ds_anh(a.goc)
    _cache = {}

    def doc_goc(f):
        if f not in _cache:
            _cache[f] = doc(f)
        return _cache[f]
    cm = vm.ChiMuc(goc_ds, doc_goc)
    kq = vm.ghep_tat_ca(cm, khung)
    t_ghep = time.time() - t0

    M = None
    tu_dong = vm.khung_hieu_chuan(kq)
    if tu_dong and not a.hieu_chuan and not a.khong_hieu_chuan:
        r_hc = max(tu_dong, key=lambda r: r["canh_dai"])
        if r_hc["lech_goc"] < LECH_CAN_HIEU_CHUAN:
            print(f"== Màn hình gần đúng màu (lệch {r_hc['lech_goc']:.1f} < {LECH_CAN_HIEU_CHUAN}) – không cần hiệu chuẩn")
            tu_dong = []
    if tu_dong and not a.hieu_chuan and not a.khong_hieu_chuan:
        M = vm.hieu_chuan(r_hc["vung"], doc_goc(r_hc["goc"]))
        r_hc["hieu_chuan"] = True
        print("== Tự hiệu chuẩn màu bằng ảnh gốc chưa chỉnh lúc", round(r_hc["t"], 1), "s:",
              "được" if M is not None else "KHÔNG được")
    elif a.hieu_chuan:
        f_hc = [f for f in goc_ds if os.path.splitext(os.path.basename(f))[0] == a.hieu_chuan]
        ung = [r for r in kq if "loi" not in r and f_hc and r["goc"] == f_hc[0]]
        if ung:
            g = doc_goc(f_hc[0])

            def lech(r):
                ck = vm.can_khop(g, r["vung"])
                return 1e9 if ck is None else float(np.abs(ck[0].astype(np.float32) - ck[1])[ck[2]].mean())
            r_hc = min(ung, key=lech)
            M = vm.hieu_chuan(r_hc["vung"], g)
            r_hc["chon"], r_hc["hieu_chuan"] = False, True
            con = [r for r in ung if r is not r_hc]
            if con:
                max(con, key=lambda r: (r["dat"], r["so_khop"]))["chon"] = True
            print("== Hiệu chuẩn màu bằng khung lúc", round(r_hc["t"], 1), "s:", "được" if M is not None else "KHÔNG được")
        else:
            print("!! Không thấy ảnh hiệu chuẩn", a.hieu_chuan, "trong video")

    print("== 3. Học màu từng cặp và đo")
    tam = tempfile.mkdtemp(prefix="lr_hoc_")
    hang, bang = [], []
    for r in kq:
        if not r.get("chon"):
            continue
        ten = os.path.splitext(os.path.basename(r["goc"]))[0]
        goc_img = doc_goc(r["goc"])
        vung = vm.ap_hieu_chuan(r["vung"], M)
        cv2.imwrite(os.path.join(a.ra, f"khung_{ten}.jpg"), vung, [cv2.IMWRITE_JPEG_QUALITY, 92])
        g = ca.thu_nho(goc_img, CANH_LAM_VIEC)
        mats = mats_cua(g)
        dong = {"anh": ten, "t": round(r["t"], 1), "so_khop": r["so_khop"], "canh_dai": r["canh_dai"],
                "dat": r["dat"], "canh_bao": r["canh_bao"]}
        t1 = time.time()
        try:
            bc = hoc(goc_img, vung, "v_" + ten, tam)
            dong["giay_hoc"] = round(time.time() - t1, 1)
            dong["hoc_de_sau"] = bc.get("de_sau")
            out_v = ap_cai_san(g, mats, "v_" + ten, tam, tat_chi_tiet=True)
            out_vc = ap_cai_san(g, mats, "v_" + ten, tam, tat_chi_tiet=False)
        except Exception as e:
            dong["loi"] = str(e)
            hang.append(dong)
            print("  ", ten, "LỖI học:", e)
            continue
        cv2.imwrite(os.path.join(a.ra, f"ket_qua_{ten}.jpg"), out_v, [cv2.IMWRITE_JPEG_QUALITY, 92])
        o = [_nhan(_anh_nho(vung), "khung trich"), _nhan(_anh_nho(g), "goc"), _nhan(_anh_nho(out_v), "hoc tu video")]
        f_that = [f for f in (ds_anh(a.that) if a.that else []) if os.path.splitext(os.path.basename(f))[0] == ten]
        if f_that:
            that = cv2.resize(doc(f_that[0]), (g.shape[1], g.shape[0]), interpolation=cv2.INTER_AREA)
            dong["de_goc_vs_that"] = so_de(g, that)
            dong["de_video"] = so_de(out_v, that)
            dong["de_video_giu_chi_tiet"] = so_de(out_vc, that)
            bc2 = hoc(goc_img, doc(f_that[0]), "f_" + ten, tam)
            out_f = ap_cai_san(g, mats, "f_" + ten, tam)
            dong["de_tu_file"] = so_de(out_f, that)
            dong["hoc_de_sau_file"] = bc2.get("de_sau")
            o += [_nhan(_anh_nho(out_f), "hoc tu file"), _nhan(_anh_nho(that), "ban that")]
        bang.append(np.hstack(o))
        hang.append(dong)
        print("  ", ten, json.dumps({k: v for k, v in dong.items() if k.startswith("de_")}, ensure_ascii=False))

    if bang:
        w = max(b.shape[1] for b in bang)
        cv2.imwrite(os.path.join(a.ra, "bang_so_sanh.jpg"),
                    np.vstack([np.pad(b, ((0, 6), (0, w - b.shape[1]), (0, 0))) for b in bang]),
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
    ghep = [{k: (os.path.basename(v) if k == "goc" else v) for k, v in r.items() if k not in ("vung",)}
            for r in kq]
    for r in ghep:
        r["gan_giong"] = [os.path.basename(x) for x in r.get("gan_giong", [])]
    bc = {"video": a.video, "so_lan_dung": len(khung), "so_goc": len(goc_ds), "giay_trich_va_ghep": round(t_ghep, 1),
          "hieu_chuan": M is not None, "ghep": ghep, "ket_qua": hang}
    json.dump(bc, open(os.path.join(a.ra, "bao_cao.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1,
              default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    print("\n== TÓM TẮT")
    print(f"Lần dừng: {len(khung)}  | ghép được: {sum(1 for r in kq if 'loi' not in r)}"
          f"  | chọn học: {len(hang)}  | trích+ghép: {t_ghep:.1f} s")
    if any("de_video" in d for d in hang):
        print(f"{'ảnh':40s} {'gốc→thật':>9s} {'từ file':>8s} {'video':>7s} {'video+CT':>9s}  (ΔE2000 trung bình)")
        for d in hang:
            if "de_video" in d:
                print(f"{d['anh'][:40]:40s} {d['de_goc_vs_that']['tb']:9.2f} {d['de_tu_file']['tb']:8.2f}"
                      f" {d['de_video']['tb']:7.2f} {d['de_video_giu_chi_tiet']['tb']:9.2f}")
    print("Kết quả:", a.ra)


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="lenh", required=True)
    t = sp.add_parser("tao")
    t.add_argument("--goc", required=True)
    t.add_argument("--cai-san", required=True)
    t.add_argument("--ra", required=True)
    t.add_argument("--lech-p3", action="store_true", help="giả lập máy quay ghi màu P3 nhưng gắn nhãn sRGB/BT.709")
    t.add_argument("--hieu-chuan", action="store_true", help="đầu video có 1 ảnh gốc chưa chỉnh (để hiệu chuẩn)")
    t.add_argument("--crf", type=int, default=23)
    c = sp.add_parser("chay")
    c.add_argument("--video", required=True)
    c.add_argument("--goc", required=True)
    c.add_argument("--ra", required=True)
    c.add_argument("--that")
    c.add_argument("--hieu-chuan", help="tên ảnh gốc (không đuôi) có bản CHƯA CHỈNH trong video – thường tự nhận ra")
    c.add_argument("--khong-hieu-chuan", action="store_true", help="tắt tự hiệu chuẩn (để so sánh)")
    a = ap.parse_args()
    tao(a) if a.lenh == "tao" else chay(a)


if __name__ == "__main__":
    main()
