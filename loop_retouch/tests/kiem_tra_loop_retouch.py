"""Kiểm tra Loop Retouch (chạy: ~/.venvs/loop-retouch/bin/python loop_retouch/tests/kiem_tra_loop_retouch.py).

Dùng thư mục tạm cho dữ liệu, ảnh xuất và hồ sơ phong cách – không đụng dữ liệu thật.
"""
import hashlib, json, os, shutil, sys, tempfile, time, traceback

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
BAM = {}


@kiem("Chuyển dữ liệu bản cũ (1 thư mục + phiên chung) thành dự án")
def _():
    lr.luu_cau_hinh(thu_muc=TM)
    lr.ghi_json(os.path.join(lr.DU_LIEU, "phien", lr.khoa_anh(os.path.join(TM, "IMG_000.jpg")) + ".json"),
                {"ts": {"phoi_sang": 0.3}})
    lr.chuyen_du_lieu_cu()
    ds = lr.ds_du_an()
    assert len(ds) == 1 and ds[0]["so_anh"] == 3, ds
    lr.mo_du_an(ds[0]["id"])
    assert lr.doc_phien(os.path.join(TM, "IMG_000.jpg"))["ts"]["phoi_sang"] == 0.3
    lr.chuyen_du_lieu_cu()
    assert len(lr.ds_du_an()) == 1                       # chỉ chạy một lần
    lr.xoa_du_an(ds[0]["id"])


@kiem("Dự án: tạo từ thư mục (bỏ file rác ._ và file không phải ảnh), mở, đổi tên, chuyển nhóm")
def _():
    d = lr.tao_du_an("Tiệc thử", TM)
    BAM["id"] = d["id"]
    assert [os.path.basename(f) for f in d["anh"]] == ["IMG_000.jpg", "IMG_001.jpg", "IMG_002.jpg"], d["anh"]
    lr.mo_du_an(d["id"])
    assert lr.DA.id == d["id"] and len(lr.DA.tep) == 3
    lr.sua_du_an(d["id"], ten="Tiệc Lan Anh", nhom="Tháng 10")
    x = [a for a in lr.ds_du_an() if a["id"] == d["id"]][0]
    assert x["ten"] == "Tiệc Lan Anh" and x["nhom"] == "Tháng 10" and lr.DA.ten == "Tiệc Lan Anh"


@kiem("Dự án: thêm thư mục ảnh không nhân đôi ảnh đã có")
def _():
    tm2 = os.path.join(TAM, "bo_2")
    anh_mau(tm2, 2)
    assert lr.them_vao_du_an(BAM["id"], tm2) == 2
    assert lr.them_vao_du_an(BAM["id"], tm2) == 0
    assert len(lr.DA.tep) == 5


@kiem("Ảnh thu nhỏ tạo được (JPEG giải mã thu nhỏ) và có cache")
def _():
    b = lr.anh_nho(lr.DA.tep[0])
    assert b[:2] == b"\xff\xd8" and os.listdir(lr.THU_MUC_ANH_NHO)


@kiem("Mở ảnh NHANH: trả về ngay, phân tích khuôn mặt chạy nền rồi gắn vào ảnh đang mở")
def _():
    t = time.time()
    j = lr.mo_anh(1)
    assert j["ok"] and j["rong"] == 400 and j["cao"] == 600 and time.time() - t < 1.5
    for _ in range(100):
        if lr.ket_qua_phan_tich(lr.DA.tep[1]) is not None:
            break
        time.sleep(0.1)
    assert lr.ket_qua_phan_tich(lr.DA.tep[1]) is not None
    for _ in range(50):                                   # ảnh kế bên cũng được phân tích sẵn
        if lr.ket_qua_phan_tich(lr.DA.tep[2]) is not None:
            break
        time.sleep(0.1)
    assert lr.ket_qua_phan_tich(lr.DA.tep[2]) is not None


@kiem("Phiên chỉnh theo dự án: lưu / đọc / đánh dấu đã chỉnh")
def _():
    f = lr.DA.tep[0]
    lr.luu_phien(f, dict(ca.MAC_DINH))
    assert not lr.da_chinh(lr.doc_phien(f))
    lr.luu_phien(f, {"phoi_sang": 0.5}, "MAU")
    ph = lr.doc_phien(f)
    assert lr.da_chinh(ph) and ph["cs"] == "MAU" and ph["ts"]["phoi_sang"] == 0.5


@kiem("Xem trước độ phân giải cao khi phóng to (≤ 4000 px, có bộ đệm)")
def _():
    lr.mo_anh(0)
    for _ in range(100):                                  # đợi phân tích nền xong (xong thì bộ đệm được làm mới – đúng ý)
        if lr.ket_qua_phan_tich(lr.DA.tep[0]) is not None:
            break
        time.sleep(0.1)
    time.sleep(0.3)
    b1 = lr.xem_lon(ca.doc_tham_so({"phoi_sang": 0.2}))
    img = cv2.imdecode(np.frombuffer(b1, np.uint8), cv2.IMREAD_COLOR)
    assert img.shape[:2] == (600, 400)
    assert lr.xem_lon(ca.doc_tham_so({"phoi_sang": 0.2})) is b1


@kiem("Ảnh gốc không bị sửa sau khi mở / lưu phiên / xuất")
def _():
    h = {f: hashlib.md5(open(f, "rb").read()).hexdigest() for f in lr.DA.tep}
    lr.mo_anh(0)
    lr.luu_phien(lr.DA.tep[0], {"tuong_phan": 20})
    lr.xuat_bo([0], {"thu_muc": os.path.join(TAM, "x0"), "dang": "jpg"})
    assert h == {f: hashlib.md5(open(f, "rb").read()).hexdigest() for f in lr.DA.tep}


@kiem("Xuất: thư mục tuỳ chọn, chỉ JPEG, cạnh dài, hậu tố, không ghi đè (_2)")
def _():
    out = os.path.join(TAM, "xuat")
    lr.luu_phien(lr.DA.tep[2], {"phoi_sang": -0.5})
    tc = {"thu_muc": out, "dang": "jpg", "chat_luong": 90, "hau_to": "_loop", "canh_dai": 300}
    lr.xuat_bo([0, 2], tc)
    lr.xuat_bo([0], tc)
    assert not lr.XUAT.loi, lr.XUAT.loi
    assert sorted(os.listdir(out)) == ["IMG_000_loop.jpg", "IMG_000_loop_2.jpg", "IMG_002_loop.jpg"], os.listdir(out)
    a = cv2.imread(os.path.join(out, "IMG_002_loop.jpg"))
    assert max(a.shape[:2]) == 300
    g = cv2.resize(cv2.imread(lr.DA.tep[2]), (a.shape[1], a.shape[0]))
    assert a.mean() < g.mean() - 5                        # phiên ảnh 2 giảm sáng -> ảnh xuất tối hơn


@kiem("Xuất: TIFF in + JPEG khách; vào chính thư mục ảnh gốc thì tự thêm hậu tố")
def _():
    lr.xuat_bo([1], {"thu_muc": TM, "dang": "ca_hai"})
    assert not lr.XUAT.loi, lr.XUAT.loi
    assert os.path.exists(os.path.join(TM, "IMG_001_loop_IN.tif")) and os.path.exists(os.path.join(TM, "IMG_001_loop_KHACH.jpg"))


@kiem("Thông số mới mặc định tắt: chinh() mở rộng cho ảnh y hệt bản gốc")
def _():
    img = cv2.imread(lr.DA.tep[1])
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
                  0, 255).astype(np.uint8)
    out = ca.chinh(img.copy(), [], ca.doc_tham_so({"ls_phong_cach": pr.id, "ls_muc": 100}))
    lab = lambda x: cv2.cvtColor(x, cv2.COLOR_BGR2LAB).reshape(-1, 3).mean(0)  # noqa: E731
    assert lab(out)[2] > lab(img)[2] + 2, (lab(out), lab(img))


@kiem("Xoá dự án: xoá dữ liệu dự án, KHÔNG xoá ảnh gốc")
def _():
    lr.xoa_du_an(BAM["id"])
    assert not os.path.exists(os.path.join(lr.THU_MUC_DU_AN, BAM["id"])) and lr.DA.id == ""
    assert os.path.exists(os.path.join(TM, "IMG_000.jpg"))


@kiem("AI phục hồi mặt (GFPGAN) mặc định TẮT: có mức phục hồi nhưng chưa bật công tắc thì không chạy")
def _():
    goi = []
    goc = lr._chinh_goc
    lr._chinh_goc = lambda img, mats, p, *a: goi.append(p["phuc_hoi"]) or goc(img, mats, p, *a)
    try:
        img = cv2.imread(lr.DA.tep[0] if lr.DA.tep else os.path.join(TM, "IMG_000.jpg"))
        ca.chinh(img.copy(), [], ca.doc_tham_so({"phuc_hoi": 60}))
        ca.chinh(img.copy(), [], ca.doc_tham_so({"phuc_hoi": 60, "gfp_bat": 1}))
    finally:
        lr._chinh_goc = goc
    assert ca.MAC_DINH["gfp_bat"] == 0 and goi == [0, 60], goi


@kiem("Xoá cài sẵn: chuyển vào thùng rác (kèm .cube), khôi phục lại được")
def _():
    cs = ca.THU_MUC_CONG_THUC
    tam_cs = os.path.join(TAM, "cai_san")
    os.makedirs(tam_cs)
    ca.THU_MUC_CONG_THUC, lr.THUNG_RAC_CS = tam_cs, os.path.join(tam_cs, "_da_xoa")
    try:
        lr.ghi_json(os.path.join(tam_cs, "Thử.json"), {"lut": "Thử.cube"})
        open(os.path.join(tam_cs, "Thử.cube"), "w").write("LUT_3D_SIZE 2")
        assert lr.xoa_cai_san_vao_thung_rac("Thử")["ok"]
        assert not os.path.exists(os.path.join(tam_cs, "Thử.json")) and not os.path.exists(os.path.join(tam_cs, "Thử.cube"))
        ds = lr.ds_cai_san_da_xoa()
        assert len(ds) == 1
        assert lr.khoi_phuc_cai_san(ds[0])["ok"]
        assert os.path.exists(os.path.join(tam_cs, "Thử.json")) and os.path.exists(os.path.join(tam_cs, "Thử.cube"))
        assert lr.ds_cai_san_da_xoa() == []
    finally:
        ca.THU_MUC_CONG_THUC, lr.THUNG_RAC_CS = cs, os.path.join(cs, "_da_xoa")


@kiem("Giao diện: trang ghép đủ JS & CSS của lõi và phần mở rộng")
def _():
    t = lr.trang()
    assert "/*__JS_CU__*/" not in t and "/*__CSS_CU__*/" not in t
    for k in ("function veThan", "function taiXem", "vePhongCach", "hoanTac", "datPhanTram", "taoDA", "batDauXuat",
              'id="film"', 'id="tabs"', 'id="khungXem"'):
        assert k in t, k


shutil.rmtree(TAM, ignore_errors=True)
for ten, kq, ct in KQ:
    print(f"[{kq}] {ten}" + (f"\n{ct}" if ct else ""))
dat = sum(k == "ĐẠT" for _, k, _ in KQ)
print(f"\nKết quả: {dat}/{len(KQ)} đạt")
sys.exit(0 if dat == len(KQ) else 1)
