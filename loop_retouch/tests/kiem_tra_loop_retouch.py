"""Kiểm tra Loop Retouch (chạy: ~/.venvs/loop-retouch/bin/python loop_retouch/tests/kiem_tra_loop_retouch.py).

Dùng thư mục tạm cho dữ liệu, ảnh xuất và hồ sơ phong cách – không đụng dữ liệu thật.
"""
import hashlib, json, os, shutil, sys, tempfile, traceback

TAM = tempfile.mkdtemp(prefix="loop_retouch_test_")
os.environ["LOOP_RETOUCH_DU_LIEU"] = os.path.join(TAM, "du_lieu")
os.environ["LOOP_STYLE_HOME"] = os.path.join(TAM, "style_home")
GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, GOC)
import cv2  # noqa: E402
import numpy as np  # noqa: E402
import loop_retouch as lr  # noqa: E402

ca = lr.ca
KQ = []


def kiem(ten):
    def bao(fn):
        try:
            fn()
            KQ.append((ten, "ĐẠT", ""))
        except Exception as e:
            KQ.append((ten, "LỖI", f"{e}\n{traceback.format_exc(limit=3)}"))
        return fn
    return bao


def anh_mau(thu_muc, n=3):
    os.makedirs(thu_muc, exist_ok=True)
    r = np.random.default_rng(1)
    for i in range(n):
        img = np.zeros((600, 400, 3), np.uint8) + np.array([60 + 20 * i, 120, 180], np.uint8)
        img = np.clip(img + r.normal(0, 6, img.shape), 0, 255).astype(np.uint8)
        cv2.imwrite(os.path.join(thu_muc, f"IMG_{i:03d}.jpg"), img)
    open(os.path.join(thu_muc, "ghi_chu.txt"), "w").write("không phải ảnh")
    open(os.path.join(thu_muc, "._IMG_001.jpg"), "wb").write(b"rac exFAT")


TM = os.path.join(TAM, "bo_anh")
anh_mau(TM)


@kiem("Mở thư mục: chỉ lấy ảnh, bỏ file rác ._ và file không phải ảnh")
def _():
    ds = lr.mo_thu_muc(TM)
    assert [os.path.basename(f) for f in ds] == ["IMG_000.jpg", "IMG_001.jpg", "IMG_002.jpg"], ds


@kiem("Ảnh thu nhỏ tạo được và có cache")
def _():
    b = lr.anh_nho(lr.BO.tep[0])
    assert b[:2] == b"\xff\xd8" and os.listdir(lr.THU_MUC_ANH_NHO)


@kiem("Mở ảnh từ đĩa: trả thông tin, đặt ảnh đang làm việc")
def _():
    j = lr.mo_anh(1)
    assert j["ok"] and j["rong"] == 400 and j["cao"] == 600 and lr.TT.goc is not None and j["phien"] is None


@kiem("Phiên chỉnh: lưu / đọc / đánh dấu đã chỉnh; mặc định thì chưa chỉnh")
def _():
    f = lr.BO.tep[0]
    lr.luu_phien(f, dict(ca.MAC_DINH))
    assert not lr.da_chinh(lr.doc_phien(f))
    lr.luu_phien(f, {"phoi_sang": 0.5}, "MAU")
    ph = lr.doc_phien(f)
    assert lr.da_chinh(ph) and ph["cs"] == "MAU" and ph["ts"]["phoi_sang"] == 0.5


@kiem("Ảnh gốc không bị sửa sau khi mở / lưu phiên")
def _():
    h = {f: hashlib.md5(open(f, "rb").read()).hexdigest() for f in lr.BO.tep}
    lr.mo_anh(0)
    lr.luu_phien(lr.BO.tep[0], {"tuong_phan": 20})
    assert h == {f: hashlib.md5(open(f, "rb").read()).hexdigest() for f in lr.BO.tep}


@kiem("Xuất cả bộ: TIFF in + JPEG khách cho từng ảnh theo phiên của nó")
def _():
    ca.THU_MUC_XUAT = os.path.join(TAM, "xuat")
    lr.luu_phien(lr.BO.tep[2], {"phoi_sang": -0.5})
    lr.xuat_bo([0, 2])
    assert not lr.XUAT.loi, lr.XUAT.loi
    tep = sorted(os.listdir(ca.THU_MUC_XUAT))
    assert tep == ["IMG_000_IN.tif", "IMG_000_KHACH.jpg", "IMG_002_IN.tif", "IMG_002_KHACH.jpg"], tep
    a = cv2.imread(os.path.join(ca.THU_MUC_XUAT, "IMG_002_KHACH.jpg"))
    g = cv2.imread(lr.BO.tep[2])
    assert a.shape == g.shape and a.mean() < g.mean() - 5          # phiên ảnh 2 giảm sáng -> ảnh xuất tối hơn


@kiem("Thông số mới mặc định tắt: chinh() mở rộng cho ảnh y hệt bản gốc")
def _():
    img = cv2.imread(lr.BO.tep[1])
    p = ca.doc_tham_so({"tuong_phan": 15})
    assert p["ls_phong_cach"] == "" and np.array_equal(lr._chinh_goc(img.copy(), [], p), ca.chinh(img.copy(), [], p))


@kiem("Học phong cách: tạo hồ sơ, thêm ảnh mẫu, phân tích, áp làm ấm ảnh")
def _():
    lib = lr.thu_vien_phong_cach()
    assert lib is not None, lr._LS["loi"]
    mau = os.path.join(TAM, "mau_am")
    os.makedirs(mau)
    r = np.random.default_rng(2)
    for i in range(6):
        im = np.zeros((500, 400, 3), np.uint8) + np.array([112 + 2 * i, 128, 142], np.uint8)   # xám ám ấm nhẹ (BGR)
        cv2.imwrite(os.path.join(mau, f"m{i}.jpg"), np.clip(im + r.normal(0, 8, im.shape), 0, 255).astype(np.uint8))
    pr = lib.create_profile("Test Ấm")
    lib.add_samples(pr.id, [mau])
    pr = lib.analyze_profile(pr.id)
    assert pr.status == "ready"
    img = np.clip(np.full((500, 400, 3), 128, np.float32) + np.random.default_rng(3).normal(0, 6, (500, 400, 3)),
                  0, 255).astype(np.uint8)                                  # ảnh xám trung tính
    p = ca.doc_tham_so({"ls_phong_cach": pr.id, "ls_muc": 100})
    out = ca.chinh(img.copy(), [], p)
    lab = lambda x: cv2.cvtColor(x, cv2.COLOR_BGR2LAB).reshape(-1, 3).mean(0)  # noqa: E731
    assert lab(out)[2] > lab(img)[2] + 2, (lab(out), lab(img))          # b* tăng (ấm hơn)


@kiem("Giao diện: trang ghép đủ JS & CSS của chinh_anh và phần mở rộng")
def _():
    t = lr.trang()
    assert "/*__JS_CU__*/" not in t and "/*__CSS_CU__*/" not in t
    for k in ("function veThan", "function taiXem", "vePhongCach", "hoanTac", "id=\"film\"", "id=\"tabs\""):
        assert k in t, k


shutil.rmtree(TAM, ignore_errors=True)
for ten, kq, ct in KQ:
    print(f"[{kq}] {ten}" + (f"\n{ct}" if ct else ""))
dat = sum(k == "ĐẠT" for _, k, _ in KQ)
print(f"\nKết quả: {dat}/{len(KQ)} đạt")
sys.exit(0 if dat == len(KQ) else 1)
