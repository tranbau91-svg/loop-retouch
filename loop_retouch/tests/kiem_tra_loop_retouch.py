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


@kiem("Gần giống: chỉ mục CLIP gợi ý đúng ảnh mẫu cùng tông, khoá gan: áp tập ảnh mẫu đó (bỏ qua nếu thiếu CLIP)")
def _():
    if not lr.gym.co_mo_hinh():
        return
    lib = lr.thu_vien_phong_cach()
    mau = os.path.join(TAM, "mau_gan")
    os.makedirs(mau)
    r = np.random.default_rng(4)
    for i in range(10):          # 5 ảnh cam ấm, 5 ảnh xanh lạnh (BGR)
        mau_bgr = [40 + 4 * i, 120, 230] if i < 5 else [230, 130, 40 + 4 * i]
        im = np.zeros((480, 360, 3), np.uint8) + np.array(mau_bgr, np.uint8)
        cv2.imwrite(os.path.join(mau, f"{'am' if i < 5 else 'lanh'}{i}.jpg"),
                    np.clip(im + r.normal(0, 8, im.shape), 0, 255).astype(np.uint8))
    pr = lib.create_profile("Test Gần giống")
    lib.add_samples(pr.id, [mau])
    pr = lib.analyze_profile(pr.id)
    assert lr.gym.can_lap(lr.DU_LIEU, pr)
    lr.gym.lap_chi_muc(lr.DU_LIEU, pr)
    assert not lr.gym.can_lap(lr.DU_LIEU, pr) and not lr.gym.trang_thai(pr.id)["loi"]
    ten = {s.id: os.path.basename(s.path) for s in pr.samples}
    q = np.clip(np.zeros((480, 360, 3), np.float32) + np.array([50, 125, 225]), 0, 255).astype(np.uint8)
    _, kq = lr.gym.goi_y(lr.DU_LIEU, pr.id, q, "thu_am", 3)
    assert len(kq) == 3 and all(ten[x["sid"]].startswith("am") for x in kq), [(ten[x["sid"]], x["diem"]) for x in kq]
    dam = lr.gym.goi_y_dam(lr.DU_LIEU, pr.id, q, "thu_am", {s: ten[s][:2] for s in ten}, 2)   # 2 "đám": am*, la*
    assert [d["dam"] for d in dam] == ["am", "la"] and dam[0]["so_anh"] == 5 and len(dam[0]["sids"]) == 5, dam
    khoa = lr.gym.khoa_tap_con(lr.DU_LIEU, pr.id, kq[0]["sid"], so_kem=3)
    ds = khoa.split(":")[2].split(",")
    assert khoa.startswith("gan:" + pr.id + ":") and len(ds) == 4 and all(ten[s].startswith("am") for s in ds), khoa
    hs = lr.gym.ho_so(lib, khoa)
    assert hs.status == "ready" and len(hs.usable_samples()) == 4 and lr.gym.ho_so(lib, khoa) is hs
    img = np.clip(np.full((480, 360, 3), 128, np.float32) + r.normal(0, 6, (480, 360, 3)), 0, 255).astype(np.uint8)
    lanh = next(s.id for s in pr.samples if ten[s.id].startswith("lanh"))
    khoa_l = lr.gym.khoa_tap_con(lr.DU_LIEU, pr.id, lanh, so_kem=3)
    assert all(ten[s].startswith("lanh") for s in khoa_l.split(":")[2].split(",")), khoa_l
    am = ca.chinh(img.copy(), [], ca.doc_tham_so({"ls_phong_cach": khoa, "ls_muc": 100})).astype(np.float32)
    la = ca.chinh(img.copy(), [], ca.doc_tham_so({"ls_phong_cach": khoa_l, "ls_muc": 100})).astype(np.float32)
    assert np.abs(am - img).mean() > 1 and np.abs(am - la).mean() > 1, (np.abs(am - img).mean(), np.abs(am - la).mean())


@kiem("Học màu: chặn cặp ảnh khác tấm trước khi học (không tạo cài sẵn sai), cùng tấm đã chỉnh màu vẫn khớp")
def _():
    def van(seed):
        r = np.random.default_rng(seed)
        im = cv2.GaussianBlur(r.integers(0, 255, (900, 1200, 3), dtype=np.uint8), (0, 0), 3)
        for _ in range(60):
            cv2.circle(im, (int(r.integers(0, 1200)), int(r.integers(0, 900))), int(r.integers(8, 60)),
                       [int(v) for v in r.integers(0, 255, 3)], -1)
        return im
    goc = van(5)
    chinh = np.clip(goc.astype(np.float32) * [0.9, 1.0, 1.12] + 8, 0, 255).astype(np.uint8)   # cùng tấm, ấm hơn
    assert lr.so_diem_khop(goc, chinh) >= lr.KHOP_TOI_THIEU
    assert lr.so_diem_khop(goc, van(6)) < lr.KHOP_TOI_THIEU
    tm = os.path.join(TAM, "hoc_sai")
    os.makedirs(tm)
    try:
        ca.hoc_tu_mau(goc, van(6), "sai", tm, ghi=lambda *a: None)
        raise AssertionError("phải báo lỗi khác tấm")
    except RuntimeError as e:
        assert "không phải cùng tấm" in str(e), e
    assert os.listdir(tm) == []
    # khác tấm -> học TONE của ảnh đã chỉnh (tệp lẻ): lưu vào hồ sơ "Ảnh mẫu lẻ", khoá gan: áp được; học lại không trùng
    lr.TT.mau_chinh = np.clip(van(7).astype(np.float32) * [0.8, 1.0, 1.25], 0, 255).astype(np.uint8)
    j = lr.hoc_tone_khac_tam({"ten": "mau_le.jpg"})
    assert j["ok"] and j["khoa"].startswith("gan:"), j
    j2 = lr.hoc_tone_khac_tam({"ten": "mau_le.jpg"})
    assert j2["ok"] and j2["khoa"] == j["khoa"], (j, j2)
    lib = lr.thu_vien_phong_cach()
    pr = lib.store.find_by_name(lr.HO_SO_MAU_LE)
    assert len(pr.samples) == 1 and len(os.listdir(os.path.join(lr.DU_LIEU, "mau_phong_cach", lr.HO_SO_MAU_LE))) == 1
    assert lr.hoc_tone_khac_tam({"pid": pr.id, "sid": pr.samples[0].id})["khoa"] == j["khoa"]
    img = cv2.imread(os.path.join(TM, "IMG_000.jpg"))
    out = ca.chinh(img.copy(), [], ca.doc_tham_so({"ls_phong_cach": j["khoa"], "ls_muc": 100}))
    assert np.abs(out.astype(np.float32) - img).mean() > 1


@kiem("Lớp chỉnh: không mặt nạ thì y hệt lõi; 👁 tắt nhóm = nhóm về gốc (cả khi xuất); ảnh chỉ có mặt nạ vẫn tính đã chỉnh")
def _():
    img = cv2.imread(os.path.join(TM, "IMG_000.jpg"))
    goc = ca.chinh(img.copy(), [], ca.doc_tham_so({}))
    tat = ca.chinh(img.copy(), [], ca.doc_tham_so({"phoi_sang": 0.8, "tuong_phan": 40, "tat_nhom": ["Màu sắc|Tông màu", "rac"]}))
    assert np.array_equal(goc, tat)
    p = ca.doc_tham_so({"phoi_sang": 0.8, "tat_nhom": ["Màu sắc|Ưu tiên"]})
    assert p["phoi_sang"] == 0.8 and p["tat_nhom"] == ["Màu sắc|Ưu tiên"]
    assert lr.da_chinh({"ts": {"mat_na": [{"loai": "nen", "ts": {"phoi_sang": 0.3}}]}})


@kiem("Mặt nạ cọ tô: chỉ đổi đúng vùng tô, nét xoá trừ bớt, mặt nạ ẩn không tác dụng, dữ liệu sai bị bỏ")
def _():
    img = cv2.imread(os.path.join(TM, "IMG_001.jpg"))
    mn = {"id": "a", "loai": "co", "co": [{"d": [[0.5, 0.25]], "r": 0.08, "cung": 1},
                                          {"d": [[0.5, 0.25]], "r": 0.02, "cung": 1, "xoa": 1}], "ts": {"phoi_sang": 1.5}}
    p = ca.doc_tham_so({"mat_na": [mn, {"loai": "xyz"}, "rac", {"loai": "nen", "ts": {"khong_co": 5}}]})
    assert len(p["mat_na"]) == 2 and p["mat_na"][1]["ts"] == {}
    goc = ca.chinh(img.copy(), [], ca.doc_tham_so({}))
    out = ca.chinh(img.copy(), [], p)
    d = np.abs(out.astype(int) - goc.astype(int)).sum(axis=2)
    assert d[150, 200 + 30] > 30                       # trong nét cọ (cách tâm 30 px, bán kính 48 px): sáng hơn
    assert d[150, 200] < 3                              # nét xoá ở tâm
    assert d[500, 200] < 3 and d[150, 20] < 3           # ngoài vùng tô: y nguyên
    an = ca.chinh(img.copy(), [], ca.doc_tham_so({"mat_na": [dict(mn, an=1)]}))
    assert np.array_equal(an, goc)


@kiem("Tự động = nút Áp dụng: ra thông số cụ thể, ảnh gần kết quả tự động của lõi hơn")
def _():
    lr.mo_anh(0)
    r = lr.tu_dong_ap({}, "tat_ca")
    assert r["ok"] and "nhiet_do_k" in r["gia_tri"] and r["gia_tri"]["do_tuoi"] == 10, r
    assert r["sai_so"][1] < r["sai_so"][0] * 0.6, r
    w = lr.tu_dong_ap({}, "wb")
    assert set(w["gia_tri"]) == {"nhiet_do_k", "sac_thai"}


@kiem("Ống hút cân bằng trắng: điểm bấm thành trung tính (a*, b* ≈ 0)")
def _():
    lr.mo_anh(0)
    r = lr.ong_hut({}, 0.5, 0.5)
    assert r["ok"], r
    out = ca.chinh(ca.TT.xem.copy(), [], ca.doc_tham_so(r["gia_tri"]))
    lab = cv2.cvtColor(out[280:320, 180:220].astype(np.float32) / 255, cv2.COLOR_BGR2LAB).mean(axis=(0, 1))
    lab0 = cv2.cvtColor(ca.TT.xem[280:320, 180:220].astype(np.float32) / 255, cv2.COLOR_BGR2LAB).mean(axis=(0, 1))
    assert abs(lab[1]) + abs(lab[2]) < 0.25 * (abs(lab0[1]) + abs(lab0[2])), (lab, lab0)


@kiem("Thông số chụp (EXIF): ISO, khẩu, tốc độ, tiêu cự")
def _():
    from PIL import Image
    f = os.path.join(TAM, "exif.jpg")
    im = Image.new("RGB", (64, 48), (120, 120, 120))
    ex = Image.Exif()
    ex[0x0110] = "LUMIX S5"
    ex.get_ifd(0x8769).update({0x8827: 800, 0x829D: 3.2, 0x829A: 1 / 160, 0x920A: 15.0})
    im.save(f, exif=ex)
    e = lr.lc.exif(f)
    assert e.get("iso") == 800 and abs(e.get("khau", 0) - 3.2) < 0.01 and e.get("toc_do_chu") == "1/160 s", e
    assert round(e.get("tieu_cu", 0)) == 15


@kiem("Phối màu nhiều ảnh: thông số ghi vào phiên ảnh đích, màu gần ảnh chuẩn hơn")
def _():
    lr.mo_anh(0)
    ts_chuan = {"nhiet_do_k": 3500, "phoi_sang": 0.4}
    r = lr.phoi_mau_mot(2, "tong", ts_chuan)
    assert r["ok"], r
    ph = lr.doc_phien(lr.DA.tep[2])
    assert ph["ts"]["nhiet_do_k"] == r["gia_tri"]["nhiet_do_k"]
    nho_c = ca.thu_nho(ca.TT.xem, 400)
    chuan = lr.lc.thong_ke(ca.chinh(nho_c, [], ca.doc_tham_so(ts_chuan)))
    nho = ca.thu_nho(lr.doc_anh(lr.DA.tep[2]), 400)
    truoc = lr.lc._kc_thong_ke(lr.lc.thong_ke(nho), chuan)
    sau = lr.lc._kc_thong_ke(lr.lc.thong_ke(ca.chinh(nho, [], ca.doc_tham_so(ph["ts"]))), chuan)
    assert sau < truoc * 0.5, (truoc, sau)
    assert not lr.phoi_mau_mot(0, "tong", ts_chuan)["ok"]          # không phối chính ảnh chuẩn


@kiem("Thư viện phong cách: ảnh minh hoạ mẫu đề xuất / cài sẵn trên ảnh đang mở")
def _():
    lr.mo_anh(0)
    b = lr.xem_mau("goi_y", "den_trang", None)
    img = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR)
    assert max(img.shape[:2]) == 220 and cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 1].mean() < 12
    assert lr.xem_mau("goi_y", "khong_co", None) is None


@kiem("Xoá thông minh: vùng tô được lấp giống xung quanh, ngoài vùng tô giữ nguyên, có bộ đệm, giữ qua thông số")
def _():
    import xoa_thong_minh as xtm
    yy, xx = np.mgrid[0:400, 0:600]
    img = np.dstack([(xx * 0.3 + 60), (yy * 0.3 + 80), np.full_like(xx, 150.0)]).astype(np.uint8)
    img = np.clip(img.astype(int) + np.random.default_rng(2).normal(0, 3, img.shape), 0, 255).astype(np.uint8)
    ban = img.copy()
    cv2.circle(ban, (300, 200), 30, (10, 10, 10), -1)                  # "vật" cần xoá
    net = xtm.lam_sach([{"d": [[0.5, 0.5]], "r": 0.065}, {"rac": 1}, "x", {"d": [["a", 1]]}])
    assert len(net) == 1
    t = time.time()
    out = xtm.ap_xoa(ban, net)
    t1 = time.time() - t
    d = np.abs(out[185:215, 285:315].astype(int) - img[185:215, 285:315].astype(int)).mean()
    assert d < 25, d                                                    # đã lấp, gần nền thật
    assert np.array_equal(out[:, :150], ban[:, :150]) and np.array_equal(out[:100], ban[:100])
    t = time.time()
    assert np.array_equal(xtm.ap_xoa(ban, net), out) and time.time() - t < max(0.05, t1 / 5)
    p = ca.doc_tham_so({"xoa": [{"d": [[0.5, 0.5]], "r": 0.065}]})
    assert p["xoa"] == net and lr.da_chinh({"ts": {"xoa": [{"d": [[0.1, 0.1]], "r": 0.01}]}})
    o2 = ca.chinh(ban.copy(), [], p)
    assert np.abs(o2[185:215, 285:315].astype(int) - img[185:215, 285:315].astype(int)).mean() < 25


@kiem("Mặt nạ người bằng Apple Vision (ảnh cưới thật nếu có): chi tiết hơn và chia được từng người")
def _():
    import mat_na_ai as ma
    thu = os.path.join(GOC, "ANH CHINH THU", "P1064540_074030_KHACH.jpg")
    if not os.path.exists(thu):
        print("  (bỏ qua: không có ảnh thật)")
        return
    img = ca.thu_nho(lr.doc_anh(thu), 1600)
    mats, _ = lr.phan_tich(img)
    H, W = img.shape[:2]
    kq = ma.nguoi(img, mats, ca._ghep_mat_na, W, H)
    assert kq is not None, ma._LOI
    nhom, nhan = kq
    assert 0.12 < float((nhom > 0.5).mean()) < 0.45
    so = len(set(np.unique(nhan)) - {-1})
    assert so >= len(mats) * 0.8, (so, len(mats))
    for i, f in enumerate(mats):                                        # mặt của ai thì thuộc người đó
        x, y, w, h = [int(v) for v in f["box"]]
        assert np.mean(nhan[y + h // 3:y + 2 * h // 3, x + w // 3:x + 2 * w // 3] == i) > 0.8, i
    lr.lc.dat_mats(mats, img)
    a = lr.lc._mat_na_nguoi(mats, W, H, lr.lc.PHAM_VI["ca"])
    assert np.abs(a - nhom).max() < 1e-5


@kiem("Gắn sao theo dự án, lọc được; Tự động cho từng ảnh ghi vào phiên; gói mẫu Màu AI nạp từ thư mục mau_ai")
def _():
    assert lr.dat_sao([0, 2], 4) == 4 and lr.dat_sao([2], 0) == 0
    sao = lr.doc_sao()
    assert sao.get(lr.khoa_anh(lr.DA.tep[0])) == 4 and lr.khoa_anh(lr.DA.tep[2]) not in sao
    r = lr.tu_dong_mot(1)
    assert r["ok"] and lr.doc_phien(lr.DA.tep[1])["ts"]["do_tuoi"] == r["gia_tri"]["do_tuoi"]
    ds = lr.ds_goi_y()
    goi = [g for g in ds if "/" in g["id"]]
    assert len(ds) > len(lr.GOI_Y) and goi and all(isinstance(g["ts"], dict) for g in goi)
    for g in goi:                                                       # mọi khoá trong gói đều là thông số thật
        assert set(g["ts"]) <= set(ca.MAC_DINH), set(g["ts"]) - set(ca.MAC_DINH)
    lr.mo_anh(0)
    assert lr.xem_mau("goi_y", goi[0]["id"], None)[:2] == b"\xff\xd8"


@kiem("Nguồn cập nhật mẫu Màu AI: cài gói mới, chỉ tải khi phiên bản tăng, lọc thông số lạ, sai sha256 bị từ chối, gỡ cất vào _cu")
def _():
    import subprocess
    import http.server
    import threading as th
    ng = os.path.join(TAM, "nguon_mau")
    os.makedirs(ng)

    def ghi(ten, ban, ts):
        json.dump({"goi": "Gói thử", "phien_ban": ban, "mau": [{"id": "a", "ten": "A", "ts": ts}, {"id": "x y", "ts": {}}]},
                  open(os.path.join(ng, ten), "w"))
    ghi("goi_thu.json", "1", {"nhiet_do_k": 99999, "phoi_sang": 0.3, "khong_co": 5, "lut": "x.cube", "min_da": 50})
    r = subprocess.run([sys.executable, os.path.join(GOC, "cong_cu", "xuat_muc_luc.py"), ng], capture_output=True, text=True)
    assert r.returncode == 0 and os.path.exists(os.path.join(ng, "muc_luc.json")), r.stdout + r.stderr
    lr.luu_cau_hinh(mau_ai_nguon={"loai": "thu_muc", "duong": ng, "tu_dong": True})
    bc = lr.kiem_tra_mau()
    assert len(bc["them"]) == 1 and not bc["loi"], bc
    g = lr.cnm.goi_da_cai(lr.THU_MUC_MAU_TAI)["goi_thu.json"]
    assert g["mau"][0]["ts"] == {"nhiet_do_k": 12000.0, "phoi_sang": 0.3} and len(g["mau"]) == 1, g
    assert any(x["id"] == "goi_thu/a" for x in lr.ds_goi_y())
    assert lr.kiem_tra_mau()["giu"] == ["goi_thu.json"]                 # cùng phiên bản: không tải lại
    assert lr.kiem_tra_mau(tu_dong=True) is None                        # vừa kiểm tra: tự động chưa chạy lại
    ghi("goi_thu.json", "2", {"phoi_sang": 0.5})
    ml = json.load(open(os.path.join(ng, "muc_luc.json")))
    ml["goi"][0]["phien_ban"] = "2"                                     # mục lục báo bản mới nhưng mã sha256 cũ
    json.dump(ml, open(os.path.join(ng, "muc_luc.json"), "w"))
    bc = lr.kiem_tra_mau()
    assert bc["loi"] and "sha256" in bc["loi"][0], bc
    subprocess.run([sys.executable, os.path.join(GOC, "cong_cu", "xuat_muc_luc.py"), ng], capture_output=True)
    bc = lr.kiem_tra_mau()
    assert len(bc["sua"]) == 1 and os.listdir(os.path.join(lr.THU_MUC_MAU_TAI, "_cu")), bc
    # nguồn https: chỉ chấp nhận https (http chỉ cho máy này để thử)
    assert not lr.cnm._url_hop_le("http://vi-du.com/mau") and lr.cnm._url_hop_le("https://vi-du.com/mau")

    class Im(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=ng, **k)

        def log_message(self, *a):
            pass
    may = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Im)
    th.Thread(target=may.serve_forever, daemon=True).start()
    try:
        lr.cnm.go_goi(lr.THU_MUC_MAU_TAI, "goi_thu.json")
        assert "goi_thu.json" not in lr.cnm.goi_da_cai(lr.THU_MUC_MAU_TAI)
        lr.luu_cau_hinh(mau_ai_nguon={"loai": "url", "duong": f"http://127.0.0.1:{may.server_address[1]}/"})
        bc = lr.kiem_tra_mau()
        assert len(bc["them"]) == 1 and lr.cnm.goi_da_cai(lr.THU_MUC_MAU_TAI)["goi_thu.json"]["phien_ban"] == "2", bc
    finally:
        may.shutdown()
    lr.luu_cau_hinh(mau_ai_nguon={})


@kiem("Dáng toàn thân: tắt thì y nguyên; bật thì uốn đúng người; theo nhóm (Cô dâu) chỉ đổi người thuộc nhóm đó")
def _():
    import dang_nguoi_ai as da
    img = np.full((600, 900, 3), 200, np.uint8)
    for cx in (250, 650):                                              # 2 "người": mặt + thân đơn giản
        cv2.rectangle(img, (cx - 70, 170), (cx + 70, 560), (60, 60, 140), -1)
        cv2.circle(img, (cx, 120), 45, (150, 170, 210), -1)
    mats = [{"box": (cx - 40, 75, 80, 90), "lm": None, "vai": "", "nhom": ""} for cx in (250, 650)]
    assert np.array_equal(ca.chinh(img.copy(), mats, ca.doc_tham_so({})), ca.chinh(img.copy(), mats, ca.doc_tham_so({"dang_mem": 40})))
    out = ca.chinh(img.copy(), mats, ca.doc_tham_so({"eo_t": 100, "eo_p": 100, "lam_thon": 100}))
    rong = lambda a, cx: int((a[400, cx - 150:cx + 150, 0] < 120).sum())  # bề ngang thân ở tầm eo
    assert rong(out, 250) < rong(img, 250) - 8 and rong(out, 650) < rong(img, 650) - 8, (rong(out, 250), rong(img, 250))
    cv2.line(img, (0, 20), (899, 20), (0, 0, 0), 1)                     # nét mảnh xa người: không được dịch
    out = ca.chinh(img.copy(), mats, ca.doc_tham_so({"eo_t": 100, "eo_p": 100, "lam_thon": 100}))
    assert np.array_equal(out[:40], img[:40])
    p = ca.doc_tham_so({"nhom": {"co_dau": {"tong": 100, "rieng": {"eo_t": 100, "eo_p": 100, "lam_thon": 100}}}})
    m2 = [dict(mats[0], vai="co_dau"), dict(mats[1])]
    if "co_dau" in dict(ca.NHOM_MAT):
        o2 = ca.chinh(img.copy(), m2, p)
        assert rong(o2, 250) < rong(img, 250) - 8 and abs(rong(o2, 650) - rong(img, 650)) <= 2
    cao = ca.chinh(img.copy(), mats, ca.doc_tham_so({"chieu_cao": 100}))
    assert np.abs(cao[:150].astype(int) - img[:150].astype(int)).mean() < 1                  # phần trên giữ nguyên
    assert (cao[560:600, 250, 0] < 120).sum() > (img[560:600, 250, 0] < 120).sum()             # chân dài ra
    assert set(da.KHOA) - {"dang_mem", "dang_giu_nen"} <= set(ca.K_MAT) and "Dáng" in ca.TAB_MAT and "dang_giu_nen" not in ca.K_MAT


@kiem("Da kiểu Evoto: đồng bộ màu da nhiều người, chọn tông da + mức độ, theo nhóm; AI dáng có kiểu theo nhóm")
def _():
    img = np.full((500, 800, 3), 210, np.uint8)
    mau = [(120, 140, 215), (110, 175, 205)]                         # BGR: người 1 da hồng đỏ, người 2 da vàng
    for cx, m in zip((220, 580), mau):
        cv2.ellipse(img, (cx, 160), (55, 75), 0, 0, 360, m, -1)
    img = np.clip(img + np.random.default_rng(3).normal(0, 2, img.shape), 0, 255).astype(np.uint8)
    mats = [{"box": (cx - 50, 90, 100, 140), "lm": None, "vai": "", "nhom": ""} for cx in (220, 580)]
    lab = lambda a, cx: cv2.cvtColor(a[168:188, cx - 15:cx + 15].astype(np.float32) / 255, cv2.COLOR_BGR2LAB).reshape(-1, 3).mean(0)
    lech = lambda a: float(np.abs(lab(a, 220)[1:] - lab(a, 580)[1:]).sum())
    lr.lc.dat_mats(mats, img)
    goc = ca.chinh(img.copy(), mats, ca.doc_tham_so({}))
    lr.lc.dat_mats(mats, img)
    db = ca.chinh(img.copy(), mats, ca.doc_tham_so({"dong_bo_nhieu": 100}))
    assert lech(db) < lech(goc) * 0.35, (lech(goc), lech(db))
    lr.lc.dat_mats(mats, img)
    t = ca.chinh(img.copy(), mats, ca.doc_tham_so({"da_tong": 100, "da_tong_L": 72, "da_tong_a": 14, "da_tong_b": 12}))
    for cx in (220, 580):
        assert abs(lab(t, cx)[1] - 14) < 3 and abs(lab(t, cx)[2] - 12) < 3, lab(t, cx)
    p = ca.doc_tham_so({"nhom": {"co_dau": {"tong": 100, "rieng": {"da_tong": 100, "da_tong_L": 72, "da_tong_a": 14, "da_tong_b": 12}}}})
    m2 = [dict(mats[0], vai="co_dau"), dict(mats[1])]
    lr.lc.dat_mats(m2, img)
    o = ca.chinh(img.copy(), m2, p)
    assert abs(lab(o, 220)[1] - 14) < 3 and np.abs(lab(o, 580) - lab(goc, 580)).max() < 1.0
    import da_ai as dai
    assert set(dai.KHOA) <= set(ca.K_MAT)
    import dang_nguoi_ai as da
    assert da.kieu_ai({"ai_kieu": 0}, {"vai": "co_dau"}) == 1 and da.kieu_ai({"ai_kieu": 0}, {"nhom": "nam"}) == 2
    assert da.kieu_ai({"ai_kieu": 3}, {"vai": "co_dau"}) == 3 and da.kieu_ai({}, {}) == 4


@kiem("Cắt & Xoay: khung cắt theo tỉ lệ, xoay 90°, lật; lúc đang chỉnh khung thì xem cả ảnh; tính là đã chỉnh")
def _():
    img = np.zeros((400, 600, 3), np.uint8)
    img[:200, :300] = (0, 0, 255)                                     # góc trên trái đỏ
    p = ca.doc_tham_so({"cat_tl": 9, "cat_x": 0.1, "cat_y": 0.0, "cat_w": 0.5, "cat_h": 1.0})
    out = ca.chinh(img.copy(), [], p)
    assert out.shape[:2] == (400, 300), out.shape
    assert ca.chinh(img.copy(), [], ca.doc_tham_so({"cat_w": 0.5, "cat_h": 1.0, "cat_bo_qua": 1})).shape[:2] == (400, 600)
    r = ca.chinh(img.copy(), [], ca.doc_tham_so({"xoay90": 1}))
    assert r.shape[:2] == (600, 400) and r[10, 390, 2] == 255 and r[590, 10, 2] == 0     # xoay phải: góc đỏ sang trên phải
    l = ca.chinh(img.copy(), [], ca.doc_tham_so({"lat_ngang": 1}))
    assert l[10, 590, 2] == 255 and l[10, 10, 2] == 0
    assert lr.da_chinh({"ts": {"xoay90": 1}}) and lr.da_chinh({"ts": {"cat_w": 0.5, "cat_h": 0.5}})
    assert np.array_equal(ca.chinh(img.copy(), [], ca.doc_tham_so({})), img)
    assert any(t[0].startswith("5:7") for t in lr.TI_LE_CAT) and any(t[0].startswith("2:3") for t in lr.TI_LE_CAT)


@kiem("Bố cục AI: đúng tỉ lệ, đặt mắt / chủ thể theo 1/3 · giữa · tỉ lệ vàng, không cắt đầu, giữ trọn chủ thể")
def _():
    import bo_cuc as bc
    import dang_nguoi_ai as da
    img = np.full((1000, 1500, 3), 180, np.uint8)
    f = {"box": (900, 200, 80, 100), "lm": None, "vai": "", "nhom": ""}               # một người đứng lệch phải
    tt = [{"co": (940 / 1500, 330 / 1000), "vai_a": (990 / 1500, 360 / 1000), "vai_b": (890 / 1500, 360 / 1000),
           "hong_a": (970 / 1500, 600 / 1000), "hong_b": (910 / 1500, 600 / 1000), "goi_a": (965 / 1500, 760 / 1000),
           "goi_b": (915 / 1500, 760 / 1000), "chan_a": (965 / 1500, 920 / 1000), "chan_b": (915 / 1500, 920 / 1000)}]
    for qt, tx, ty in ((1, None, 1 / 3), (2, 0.5, 1 / 3), (3, None, 0.382)):
        kq = bc.tinh(img, [f], tt, da._khung_nguoi, 4 / 5, qt, 3, 0)
        x, y, w, h = kq["khung"]
        assert abs(w * 1500 / (h * 1000) - 0.8) < 0.01, kq                           # đúng tỉ lệ 4:5
        mat_y = (200 + 0.42 * 100) / 1000
        assert abs((mat_y - y) / h - ty) < 0.06, (qt, (mat_y - y) / h)               # mắt đúng đường bố cục
        cx = 940 / 1500
        if tx:
            assert abs((cx - x) / w - tx) < 0.08, (qt, (cx - x) / w)
        assert y * 1000 < 200 - 20 and x * 1500 < 900 and (x + w) * 1500 > 980          # không cắt đầu, giữ trọn mặt
    tt_full = bc.tinh(img, [f], tt, da._khung_nguoi, 3 / 2, 2, 1, 0)["khung"]
    assert (tt_full[1] + tt_full[3]) * 1000 >= 920                                      # toàn thân: giữ cổ chân
    lr.mo_anh(0)
    r = lr.tu_dong_cat_i(2, {"ti_le": 2})
    assert not r["ok"] or lr.doc_phien(lr.DA.tep[2])["ts"]["cat_w"] > 0                 # ảnh mẫu không có người: báo lỗi


@kiem("Dải ảnh nhanh: danh sách có mã phiên bản ảnh, ảnh nhỏ được trình duyệt giữ đệm, giữ kết nối HTTP/1.1")
def _():
    import http.client
    may, cong = lr.khoi_dong(0)
    try:
        c = http.client.HTTPConnection("127.0.0.1", cong, timeout=10)
        c.request("GET", "/bo_anh")
        r = c.getresponse()
        ds = json.loads(r.read())["ds"]
        assert ds and all(a["k"] for a in ds)
        c.request("GET", f"/anh_nho?i=0&k={ds[0]['k']}")          # cùng kết nối (keep-alive)
        r = c.getresponse()
        b = r.read()
        assert r.status == 200 and b[:2] == b"\xff\xd8" and "immutable" in r.getheader("Cache-Control", "")
        c.request("POST", "/sao", body=json.dumps({"ds": [], "sao": 0}))
        assert c.getresponse().status == 200
        c.close()
    finally:
        may.shutdown()
    t = lr.trang()
    assert "capNhatO" in t and "taiTruocFilm" in t


@kiem("Mức chất lượng xem: Thấp / Vừa / Cao nhất cho đúng cỡ ảnh; tỉ lệ nhập tay (đảo 5:7 -> 7:5) dùng cho bố cục AI")
def _():
    lr.mo_anh(0)
    p = ca.doc_tham_so({})
    co = {}
    for cl in (1, 2, 3):
        b = lr.dung_xem(p, lr.CHAT_LUONG[cl][0], lr.CHAT_LUONG[cl][2])
        co[cl] = max(cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR).shape[:2])
    assert co[1] <= co[2] <= co[3] and co[3] == 600, co                 # ảnh mẫu 600 px: không phóng to quá cỡ gốc
    assert lr.xem_lon(p, 3) is not None
    import bo_cuc as bc
    import dang_nguoi_ai as da
    img = np.full((1000, 1500, 3), 180, np.uint8)
    f = {"box": (700, 200, 80, 100), "lm": None, "vai": "", "nhom": ""}
    for r in (5 / 7, 7 / 5, 1.6):
        x, y, w, h = bc.tinh(img, [f], [{}], da._khung_nguoi, r, 2, 3, 0)["khung"]
        assert abs(w * 1500 / (h * 1000) - r) < 0.01, (r, w, h)


@kiem("Xuất theo cài sẵn: cỡ in đúng pixel & ppi, cạnh dài, giới hạn dung lượng, thư mục con; cài sẵn riêng lưu / xoá được")
def _():
    from PIL import Image
    ra = os.path.join(TAM, "xuat_cs")
    f = lr.DA.tep[0]
    c = {"dang": "jpg", "kich": "in", "in_rong": 5, "in_cao": 3, "dpi": 200, "lap": "day", "chat_luong": 95, "thu_muc": ra,
         "thu_muc_con": "IN NHO"}
    x = lr.xuat_mot(f, ca.doc_tham_so({}), c)[0]
    with Image.open(x) as im:                                           # ảnh mẫu dọc 400×600 -> khổ xoay theo dọc
        assert im.size == (round(3 / 2.54 * 200), round(5 / 2.54 * 200)) and round(im.info["dpi"][0]) == 200, (im.size, im.info.get("dpi"))
    assert os.path.basename(os.path.dirname(x)) == "IN NHO"
    y = lr.xuat_mot(f, ca.doc_tham_so({}), dict(c, kich="canh", canh_dai=300, thu_muc_con=""))[0]
    with Image.open(y) as im:
        assert max(im.size) == 300
    z = lr.xuat_mot(f, ca.doc_tham_so({}), dict(c, kich="goc", dang="tif", thu_muc_con=""))[0]
    assert z.endswith(".tif")
    big = np.random.default_rng(0).integers(0, 255, (900, 1200, 3), np.uint8)
    fb = os.path.join(TAM, "nhieu.jpg")
    cv2.imwrite(fb, big, [cv2.IMWRITE_JPEG_QUALITY, 100])
    lr._luu_anh(big, fb + ".out.jpg", {"dang": "jpg", "chat_luong": 100, "toi_da_mb": 0.4})
    assert os.path.getsize(fb + ".out.jpg") <= 0.4 * 1024 * 1024 or os.path.getsize(fb + ".out.jpg") < os.path.getsize(fb)
    ds = lr.ds_xuat_cs()
    assert any(c["id"] == "in13x18" for c in ds) and all(c["mo_ta"] for c in ds)


@kiem("Áp cho nhiều ảnh đang chọn: gộp một phần thông số vào phiên từng ảnh (giữ phần còn lại), thay=về gốc")
def _():
    import http.client
    may, cong = lr.khoi_dong(0)
    try:
        f1, f2 = lr.DA.tep[1], lr.DA.tep[2]
        lr.luu_phien(f1, {"cat_w": 0.5, "cat_h": 0.5, "phoi_sang": 0.3})
        lr.luu_phien(f2, {"xoa": [{"d": [[0.5, 0.5]], "r": 0.01}]})
        c = http.client.HTTPConnection("127.0.0.1", cong, timeout=20)
        c.request("POST", "/dong_bo_phan", body=json.dumps({"ds": [1, 2], "ts": {"phoi_sang": -0.5, "tat_nhom": None}, "cs": "MAU"}))
        j = json.loads(c.getresponse().read())
        assert j["ok"] and j["so_anh"] == 2
        t1 = lr.doc_phien(f1)
        assert t1["ts"]["phoi_sang"] == -0.5 and t1["ts"]["cat_w"] == 0.5 and t1["cs"] == "MAU"
        assert lr.doc_phien(f2)["ts"]["xoa"]
        c.request("POST", "/dong_bo_phan", body=json.dumps({"ds": [1], "ts": {}, "thay": True, "cs": None}))
        assert json.loads(c.getresponse().read())["da_chinh"]["1"] is False
        c.close()
    finally:
        may.shutdown()
    t = lr.trang()
    for k in ("apChoChon", "veGoc", "denToi", "moMenuXuat", 'id="menuXuat"', 'id="nVeGoc"'):
        assert k in t, k


@kiem("Phối hợp nhiều chức năng: mẫu màu >100% không sinh điểm hỏng (NaN); xem hình học gốc khi tô bỏ qua cắt / xoay / uốn")
def _():
    import warnings
    img = cv2.imread(os.path.join(TM, "IMG_000.jpg"))
    cube = [f for f in os.listdir(ca.THU_MUC_CONG_THUC) if f.endswith(".cube")]
    if cube:
        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            out, _ = ca.mau_sac(img, ca.doc_tham_so({"lut": cube[0], "hoc_muc": 200, "nhiet_do_k": 6500, "phoi_sang": 0.5}))
        assert out.dtype == np.uint8
    # Học màu từ cặp ảnh gọi bảng màu với 2 đối số (không có độ mạnh) – lớp bọc phải nhận được
    lut = np.stack(np.meshgrid(*[np.linspace(0, 1, 5)] * 3, indexing="ij"), -1)[..., ::-1].astype(np.float32)
    f = np.random.rand(8, 8, 3).astype(np.float32)
    assert np.allclose(ca._ap_lut3d(f, lut), ca._ap_lut3d(f, lut, 1.0))
    p = {"cat_w": 0.5, "cat_h": 0.5, "xoay90": 1, "xoay": 10, "lat_ngang": 1}
    assert ca.chinh(img.copy(), [], ca.doc_tham_so(p)).shape[:2] != img.shape[:2]
    assert ca.chinh(img.copy(), [], ca.doc_tham_so(dict(p, xem_goc_hinh=1))).shape[:2] == img.shape[:2]
    t = lr.trang()
    assert "canGocHinh" in t and "xem_goc_hinh" in t


@kiem("Tự nhận đối tượng (CLIP) + da theo đối tượng + AI sáng da theo nền: cô dâu sáng nhất, người được nâng sáng (ảnh thật nếu có)")
def _():
    import nhan_nguoi as nn
    thu = os.path.join(GOC, "ANH CHINH THU", "P1064540_074030_KHACH.jpg")
    if not (os.path.exists(thu) and nn.co_mo_hinh()):
        print("  (bỏ qua: không có ảnh thật / mô hình CLIP)")
        return
    goc = lr.doc_anh(thu)
    m0, ng = lr.phan_tich(goc)
    assert sum(1 for f in m0 if f.get("ai")) >= len(m0) * 0.9
    nhom = [f.get("nhom") for f in m0]
    assert "nu" in nhom and "nam" in nhom and any(f.get("vai") == "co_dau" for f in m0), nhom
    xem = ca.thu_nho(goc, 1800)
    mats = ca.doi_ty_le(m0, 1800 / max(goc.shape[:2]))
    lam = lambda a, f: float(np.median(cv2.cvtColor(a, cv2.COLOR_BGR2LAB)[int(f["box"][1] + f["box"][3] * .4):int(f["box"][1] + f["box"][3] * .6),
                                                                         int(f["box"][0] + f["box"][2] * .3):int(f["box"][0] + f["box"][2] * .7), 0]))
    g = ca.chinh(xem.copy(), mats, ca.doc_tham_so({}), ng)
    o = ca.chinh(xem.copy(), mats, ca.doc_tham_so({"da_sang_nen": 80}), ng)
    tang = [lam(o, f) - lam(g, f) for f in mats]
    assert sum(t > 3 for t in tang) >= len(mats) * 0.7, tang
    cd = [i for i, f in enumerate(mats) if f.get("vai") == "co_dau"][0]
    assert lam(o, mats[cd]) >= np.median([lam(o, f) for f in mats])           # cô dâu sáng hơn mức giữa của nhóm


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


@kiem("Học màu thích ứng: bỏ mặt trùng, học đúng mức kéo da, cân trắng / sáng, cài sẵn cũ không đổi")
def _():
    htu, dai = lr.htu, lr.dai
    m = [{"box": [100, 100, 40, 40]}, {"box": [104, 102, 44, 44]}, {"box": [200, 100, 40, 40]}]
    assert len(htu.loc_trung(m)) == 2
    # Evoto: sau = trước + 3 + 0.3·(đích − trước) -> học lại đúng β, c
    tr = np.array([50, 55, 60, 65, 70.0])
    b, c = htu._khop_keo(tr, tr + 3 + 0.3 * (66 - tr), np.full(5, 66.0))
    assert abs(b - 0.3) < 1e-3 and abs(c - 3) < 1e-3
    # ảnh xám ám vàng + tối hơn ảnh gốc mẫu -> bớt vàng, sáng lên
    img = np.zeros((300, 400, 3), np.uint8)
    img[:] = (150, 165, 175)
    lab0 = htu._lab(img)
    p = {"hoc_thich_ung": 100, "hoc_tt_co": 1, "hoc_tt_a": 0, "hoc_tt_b": 0, "hoc_L_nen": float(lab0[0, 0, 0]) + 8, "lut": "khong_co.cube"}
    out, muc, ghi = htu.thich_ung(img, p, TAM)
    lab1 = htu._lab(out)
    assert abs(lab1[0, 0, 2]) < abs(lab0[0, 0, 2]) - 2 and lab1[0, 0, 0] > lab0[0, 0, 0] + 3 and muc == 1.0, (ghi, lab1[0, 0])
    # cài sẵn cũ (không có hoc_thich_ung / da_hoc): mau_sac đi đường cũ
    assert ca.mau_sac is lr.mau_sac_thich_ung
    q = ca.doc_tham_so({"phoi_sang": 0.3})
    assert np.array_equal(ca.mau_sac(img, q)[0], lr._mau_sac_lop(img, q)[0])
    assert not dai.can_chinh({"da_hoc_L": 66, "da_keo_L": 0.3, "da_hoc_khop": 1})


@kiem("Áp bảng màu nhanh (8 luồng) ra Y HỆT lõi; giữ chi tiết hạ vùng cháy, không đổi ảnh không cháy")
def _():
    rng = np.random.default_rng(1)
    lut = np.clip(rng.random((33, 33, 33, 3), dtype=np.float32) * 0.2 + np.stack(np.meshgrid(*[np.linspace(0, 1, 33)] * 3,
                                                                                           indexing="ij"), -1) * 0.9, 0, 1.1)
    f = rng.random((700, 500, 3), dtype=np.float32)
    for muc in (1.0, 0.6, 1.5):
        assert np.array_equal(lr.lc._ap_lut3d_an_toan(f, lut, muc), np.maximum(lr.lc._lut_goc(f, lut, muc), 0)), muc
    gct = lr.gct
    goc = np.full((600, 800, 3), 200, np.uint8)
    goc[::7] = 180                                           # vân vải
    out = np.full_like(goc, 255)                             # màu áp làm cháy trắng
    kq = gct.giu(goc, out, 0.6, 0.4)
    assert gct.ty_le_chay(kq)[0] < 1 and gct.ty_le_chay(out)[0] > 99
    assert kq[::7].mean() < kq[3::7].mean()                  # lấy lại vân vải từ ảnh gốc
    tb = np.full_like(goc, 128)
    assert gct.giu(tb, tb.copy(), 0.6, 0.4) is not None and np.array_equal(gct.giu(tb, tb.copy(), 0.6, 0.4), tb)


@kiem("Tạo khối 3D: đọc lưới mặt chuẩn, khớp 3D đúng hướng mặt quay, khối không đổi độ sáng chung")
def _():
    tk = lr.tk
    V, T, (ZS, ZT) = tk.luoi_mat(ca.THU_MUC_GOC)
    assert V.shape == (468, 3) and T.shape == (898, 3) and set(ZS) >= {"song_mui", "go_ma"} and len(tk.VUNG_TOI["ham"]) > 5
    # mặt chuẩn quay 25° sang phải, chiếu lên ảnh (y xuống) -> khớp phải lấy lại pháp tuyến của mặt đã quay
    g = np.radians(25)
    R = np.array([[np.cos(g), 0, np.sin(g)], [0, 1, 0], [-np.sin(g), 0, np.cos(g)]])
    Vr = V @ R.T
    lm = np.c_[300 + Vr[:, 0] * 20, 300 - Vr[:, 1] * 20].astype(np.float32)
    _, n = tk.dung_3d(lm, V, T)
    _, n0 = tk.dung_3d(np.c_[300 + V[:, 0] * 20, 300 - V[:, 1] * 20], V, T)
    assert float(np.median(np.sum(n * (n0 @ R.T), 1))) > 0.97
    # mặt da đều màu: khối 3D chỉ phân bố lại sáng tối (trung bình ~0), không có tham số thì ảnh giữ nguyên
    img = np.full((600, 600, 3), (120, 150, 190), np.uint8)
    f = {"box": [150, 130, 300, 360], "lm": lm}
    mk = lambda W, H: np.pad(np.ones((360, 260), np.float32), ((140, 100), (170, 170)))
    assert tk.ap(img, [f], ca.doc_tham_so({}), ca.tham_so_mat, mk, ca.THU_MUC_GOC) is img
    out = tk.ap(img, [f], ca.doc_tham_so({"khoi_ai": 100}), ca.tham_so_mat, mk, ca.THU_MUC_GOC)
    L0, L1 = (cv2.cvtColor(x, cv2.COLOR_BGR2LAB)[..., 0].astype(float) for x in (img, out))
    vung = mk(600, 600) > 0
    assert np.abs(L1 - L0)[vung].max() > 3 and abs((L1 - L0)[vung].mean()) < 1.0


def _mat_gia(cx=320, cy=380, s=18):
    """Khuôn mặt tổng hợp từ lưới mặt chuẩn: điểm mốc, ảnh nền sáng, da, tóc (phân vùng: 1 tóc, 3 da mặt)."""
    V, T, _ = lr.tk.luoi_mat(ca.THU_MUC_GOC)
    lm = np.c_[cx + V[:, 0] * s, cy - V[:, 1] * s].astype(np.float32)
    img = np.full((700, 640, 3), 235, np.uint8)
    seg = np.zeros((700, 640), np.uint8)
    toc = np.zeros((700, 640), np.uint8)
    top = int(lm[10][1])
    cv2.ellipse(toc, (cx, top + 60), (int(9 * s), int(9 * s)), 0, 0, 360, 1, -1)
    toc[cy:] = 0                                                          # mái tóc trên đầu + hai bên tới giữa mặt
    mat = np.zeros((700, 640), np.uint8)
    cv2.fillPoly(mat, [np.round(lm[ca.OVAL]).astype(np.int32)], 1)
    toc[mat > 0] = 0
    img[toc > 0] = (35, 30, 30)
    img[mat > 0] = (150, 170, 215)
    seg[toc > 0], seg[mat > 0] = 1, 3
    x0, y0, w, h = cv2.boundingRect(mat)
    f = {"box": (x0, y0, w, h), "lm": lm, "seg": (0, 0, 640, 700, seg), "vai": "", "nhom": "nu"}
    return img, f, toc, mat


@kiem("Tóc: che chân tóc thưa chỉ phủ da đầu trong khối tóc (nền sau đầu giữ nguyên); dọn tóc gãy xoá sợi bay ngoài tóc")
def _():
    img, f, toc, mat = _mat_gia()
    ys, xs = np.nonzero(toc)
    y_top = ys.min()
    img[y_top + 25:y_top + 75, 316:323] = (150, 170, 215)                # ngôi rẽ lộ da đầu
    out = lr.tai.che_hoi(img, [f], ca.doc_tham_so({"che_hoi": 100}), ca.tham_so_mat, ca._mat_na_phan_vung)
    ngoi = lambda a: float(a[y_top + 35:y_top + 65, 317:322].astype(float).mean())
    assert ngoi(out) < ngoi(img) - 40, (ngoi(img), ngoi(out))
    ngoai = cv2.dilate(toc, np.ones((15, 15), np.uint8)) == 0
    ngoai &= mat == 0
    assert np.array_equal(out[ngoai], img[ngoai])                          # nền sáng sau đầu không bị phủ
    # sợi tóc bay: nét tối mảnh trên nền sáng ngay ngoài khối tóc -> bị xoá, nền xa giữ nguyên
    img2 = img.copy()
    cv2.line(img2, (155, 262), (122, 212), (40, 35, 35), 1)
    o2 = lr.tai.don_toc(img2, [f], ca.doc_tham_so({"don_toc": 100}), ca.tham_so_mat, ca._mat_na_phan_vung)
    soi = np.abs(img2.astype(int) - img.astype(int)).max(2) > 30
    assert soi.sum() > 20 and np.abs(o2.astype(int) - img.astype(int)).max(2)[soi].mean() < 40
    assert lr.tai.don_toc(img2, [f], ca.doc_tham_so({}), ca.tham_so_mat, ca._mat_na_phan_vung) is img2


@kiem("Thẩm mỹ mặt: đo chân tóc, hạ chân tóc dọc trục mặt (lông mày, mắt đứng yên), AI cân 3 phần mặt")
def _():
    img, f, toc, mat = _mat_gia()
    d = lr.tmm.do_ty_le(img, f, ca._mat_na_phan_vung)
    assert d["co_toc"] and d["tren"] > 0 and d["giua"] > 0
    out = lr.tmm.ap(img, [f], ca.doc_tham_so({"ha_chan_toc": 100}), ca.tham_so_mat, ca._mat_na_phan_vung)
    vien = lambda a: int(np.argmax(a[:, 320, 0] > 100))                  # hàng đầu tiên (từ trên) là da ở giữa trán
    dau_toc = lambda a: int(np.argmax(a[:, 320, 0] < 100))
    cot = lambda a: [y for y in range(dau_toc(a), 700) if a[y, 320, 0] > 100][0]
    assert cot(out) > cot(img) + 3, (cot(img), cot(out))
    y_may = int(f["lm"][9][1]) + 5
    assert np.array_equal(out[y_may:], img[y_may:])
    assert lr.tmm.ap(img, [f], ca.doc_tham_so({}), ca.tham_so_mat, ca._mat_na_phan_vung) is img


@kiem("Hài hoà mặt sáng: chỉ hạ mặt sáng vượt mức (so cổ, người khác, mức đẹp theo vai); không chỉnh thì giữ nguyên")
def _():
    ds = [{"Lf": 84, "af": 5, "bf": 4, "Lb": 72, "ab": 10, "bb": 12}, {"Lf": 68, "af": 9, "bf": 12, "Lb": None},
          {"Lf": 66, "af": 9, "bf": 12, "Lb": None}]
    mats = [{"vai": "co_dau"}, {"nhom": "nu"}, {"nhom": "nam"}]
    assert lr.hhm.muc_ha(0, ds, mats, 1.0) < -3 and lr.hhm.muc_ha(1, ds, mats, 1.0) == 0
    assert lr.hhm.muc_ha(0, ds, mats, 0.0) == 0
    img, f, toc, mat = _mat_gia()
    mk = lambda W, H: mat.astype(np.float32)
    assert lr.hhm.ap(img, [f], ca.doc_tham_so({}), ca.tham_so_mat, mk, lambda W, H: None) is img


@kiem("Trang điểm: son đúng môi (không tô răng / ngoài mặt), má hồng, phấn mắt theo màu chọn; tắt thì y nguyên")
def _():
    img, f, toc, mat = _mat_gia()
    mk = lambda W, H: mat.astype(np.float32)
    assert lr.td.ap(img, [f], ca.doc_tham_so({}), ca.tham_so_mat, mk) is img
    out = lr.td.ap(img, [f], ca.doc_tham_so({"son": 100, "son_mau": 0xB0182C, "ma_hong": 100, "mat_phan": 100}),
                   ca.tham_so_mat, mk)
    lab = lambda a: cv2.cvtColor(a, cv2.COLOR_BGR2LAB).astype(float)
    moi = np.zeros(mat.shape, np.uint8)
    cv2.fillPoly(moi, [np.round(f["lm"][ca.MOI_NGOAI]).astype(np.int32)], 1)
    trong = np.zeros(mat.shape, np.uint8)
    cv2.fillPoly(trong, [np.round(f["lm"][ca.MOI_TRONG]).astype(np.int32)], 1)
    moi = cv2.erode(moi, np.ones((5, 5), np.uint8)) & (cv2.dilate(trong, np.ones((7, 7), np.uint8)) == 0)
    assert moi.sum() > 30 and (lab(out)[..., 1] - lab(img)[..., 1])[moi > 0].mean() > 8
    ngoai = cv2.dilate(mat, np.ones((31, 31), np.uint8)) == 0
    assert np.array_equal(out[ngoai], img[ngoai])
    assert int(lr.td.mau_lab(0, "son_mau")[1]) > 30 and set(lr.td.KHONG_NHAN) <= ca.KHONG_NHAN_TONG
    assert any(t["tab"] == "Trang điểm" for t in ca.GIAO_DIEN) and "Trang điểm" in ca.TAB_MAT


@kiem("Tạo khối: gợi ý theo dáng mặt / ánh sáng / vai, ảnh minh hoạ 3D trên mặt mẫu")
def _():
    tk = lr.tk
    ts, ly = tk.goi_y_mot({"manh": 3, "loang": 4, "ty": 0.9}, "co_dau")
    assert ts["khoi_kieu"] == 2 and ts["khoi_ai"] > 30 and ly
    ts, _ = tk.goi_y_mot({"manh": 12, "loang": 1, "ty": 0.8}, "chu_re")
    assert ts["khoi_kieu"] == 5 and ts["khoi_ai"] <= 15
    ts, _ = tk.goi_y_mot({"manh": 3, "loang": 4, "ty": 0.8}, "tre_em")
    assert ts["khoi_ai"] == ts["khoi_toi_ai"] == 0
    a = tk.minh_hoa({"khoi_kieu": 2, "khoi_sang_ai": 60, "khoi_toi_ai": 60}, ca.THU_MUC_GOC)
    b = tk.minh_hoa({}, ca.THU_MUC_GOC)
    assert a.shape == (360, 360, 3) and np.abs(a.astype(int) - b.astype(int)).mean() > 1


@kiem("AI tự chỉnh: nhận loại khung, giữ tông sảnh sáng, nâng da tối không cháy mặt, làm đều phơi sáng theo cảnh")
def _():
    tda = lr.tda
    img = np.full((600, 900, 3), 200, np.uint8)
    assert tda.loai_khung(img, [])[0] == "khong_nguoi"
    assert tda.loai_khung(img, [{"box": (300, 100, 150, 180)}])[0] == "can_mat"
    assert tda.loai_khung(img, [{"box": (300 + 40 * i, 100, 30, 36)} for i in range(6)])[0] == "nhom"
    # ảnh không người: chỉ màu / nét – không có nhóm, không đổi phơi sáng
    ts, ghi, so = tda.de_xuat(img, [], dict(ca.MAC_DINH), lambda a, m, t: a, lr.nhom_mat_cua, None, lr.hhm, None, {})
    assert not ts.get("nhom") and ts["phoi_sang"] == 0 and ts["do_sac_net"] > 0
    # làm đều cảnh: 3 ảnh giống nhau, phơi sáng lệch -> kéo về trung vị một nửa
    ck = np.zeros(48)
    kq = [("a", ck, 0.4, {"phoi_sang": 0.4}), ("b", ck + 1, 0.0, {"phoi_sang": 0.0}), ("c", ck, 0.0, {"phoi_sang": 0.0}),
          ("d", ck + 50, 0.3, {"phoi_sang": 0.3})]
    canh = tda.lam_deu_canh(kq)
    assert len(canh) == 2 and kq[0][3]["phoi_sang"] == 0.2 and kq[3][3]["phoi_sang"] == 0.3
    # vùng cháy hạ xuống không thành mảng xám: sắc độ được mượn từ da xung quanh
    goc = np.full((200, 200, 3), (150, 175, 225), np.uint8)
    goc[70:130, 70:130] = 255
    out = lr.gct.giu(goc, goc.copy(), 1.0, 0)
    lab = cv2.cvtColor(out.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    assert lab[100, 100, 0] < 99 and np.hypot(lab[100, 100, 1], lab[100, 100, 2]) > 3
    assert any(s.get("id") == "ai_tu_chinh" for t in ca.GIAO_DIEN if t["tab"] == "Màu AI" for s in t["sections"])


@kiem("Áp màu 3 bước: chuẩn hoá ảnh gốc về ảnh gốc mẫu (trắng, sáng), cảnh khác chỉ khớp nhẹ, lớp 2 có giới hạn")
def _():
    chm = lr.chm
    rng = np.random.default_rng(5)
    mau = np.clip(rng.normal(150, 40, (300, 400, 3)), 0, 255).astype(np.uint8)
    mau[:100] = (200, 200, 200)                                           # tường trắng trung tính
    lech = np.clip(mau.astype(float) * [0.93, 1.0, 1.07] * 0.75, 0, 255).astype(np.uint8)  # ám vàng nhẹ + tối
    m = chm.thong_ke(mau)
    ch, ghi, t = chm.tinh_va_cong(lech, [], m)
    ra = chm.thong_ke(chm.ap_chuan_hoa(lech, ch))
    assert abs(ra["nb"] - m["nb"]) < abs(t["nb"] - m["nb"]) * 0.4 and abs(ra["Lp"][2] - m["Lp"][2]) < 3, (t, ra, m)
    assert chm.do_gan(m, m) > 0.99
    toi = dict(m, Lp=[1, 3, 10, 20, 45], nf=0.0)                          # sân khấu tối: cảnh khác hẳn
    assert chm.do_gan(toi, m) < 0.1
    c2, _ = chm.tinh_chuan_hoa(dict(toi, na=0, nb=-10, nf=0.05), m, chm.do_gan(toi, m))
    assert abs(c2["ev"]) <= 0.45                                          # không nâng cảnh tối lên bằng sảnh sáng
    assert np.array_equal(chm.ap_chuan_hoa(mau, ch, 0), mau)


@kiem("Giao diện: trang ghép đủ JS & CSS của lõi và phần mở rộng")
def _():
    t = lr.trang()
    assert "/*__JS_CU__*/" not in t and "/*__CSS_CU__*/" not in t
    for k in ("function veThan", "function taiXem", "vePhongCach", "hoanTac", "datPhanTram", "taoDA", "batDauXuat",
              'id="film"', 'id="tabs"', 'id="khungXem"', 'id="cacBang"', "VE_RIENG", "moBang", "/ong_hut", "veMatNa",
              "batTatNhom", 'id="thoiGianThuc"', "rgb2lab", "chonPham", "ganSao", "veThanhXoa", "veCapLR", "datLaiBang", "nXoaTM", "veTongDa", "veKieuDa", "aiRaThanh", "batHutDa", "apDaDoiTuong", "veCatKhung", 'id="khungCat"', "tuDongBoCuc", "boCucNhieu", 'id="xoayTay"', "veHuongDan", "daoTiLe", 'id="chonCL"', "mucCL", 'id="riHM"', "hienKhungMat", "apCSNhieu", 'id="locSao"', "kiemTraMau", 'id="hopNguon"',
              "moMenuAnh", 'id="menuAnh"', "saoChep", "danVao", "danChonLoc", 'id="hopDan"', "hoiApMau", 'id="hopApMau"',
              "khoiGoiY", "srcMH", "apKieuTD", "VE_RIENG.td_mau", "apDangDT", "VE_RIENG.ty_le_mat", "chayTDAI", "moMenuMau", "apMauCho", "xoaMau",
              "doiTenMau", "/doi_ten_cs", "dungMucCu", "moCho", "soDaHien", "boAnhDs", "/du_an/bo_anh"):
        assert k in t, k



@kiem("Cài sẵn: học màu không ghi đè (trống -> Mẫu 1, Mẫu 2; trùng -> Tên (2)); đổi tên giữ bảng màu & nhãn phiên")
def _():
    cu = ca.THU_MUC_CONG_THUC
    tm = os.path.join(TAM, "cai_san_ten")
    os.makedirs(tm, exist_ok=True)
    ca.THU_MUC_CONG_THUC = tm
    try:
        assert lr.ten_hoc_moi("") == "Mẫu 1"
        for f in ("Mẫu 1.json", "Mẫu 1.cube", "Cưới.cube"):
            open(os.path.join(tm, f), "w").write("{}" if f.endswith("json") else "")
        assert lr.ten_hoc_moi("  ") == "Mẫu 2"
        assert lr.ten_hoc_moi("Cưới") == "Cưới (2)"                      # chỉ còn bảng màu cũng không ghi đè
        lr.ghi_json(os.path.join(tm, "A.json"), {"lut": "A.cube"})
        assert lr.doi_ten_cai_san("A", "Mẫu 1")["ok"] is False             # tên đã có
        r = lr.doi_ten_cai_san("A", "Sảnh trắng")
        assert r["ok"] and os.path.exists(os.path.join(tm, "Sảnh trắng.json")) and not os.path.exists(os.path.join(tm, "A.json"))
        assert lr.doc_json(os.path.join(tm, "Sảnh trắng.json"))["lut"] == "A.cube"
        assert lr.doi_ten_cai_san("Không có", "B")["ok"] is False
    finally:
        ca.THU_MUC_CONG_THUC = cu


@kiem("Cây tinh chỉnh gọn: không còn mục trùng ở Da, môi / mi về Trang điểm, mục kiểu cũ ẩn được")
def _():
    the = {t["tab"]: t for t in ca.GIAO_DIEN}
    da_ = [s["title"] for s in the["Da"]["sections"]]
    assert "AI theo đối tượng" not in da_ and "Tạo khối (kiểu cũ)" not in da_ and da_.count("Kiểu cũ") == 1
    assert next(s for s in the["Da"]["sections"] if s["title"] == "Kiểu cũ").get("cu")
    ks = lambda t: [it.get("k") for s in the[t]["sections"] for it in s["items"] if it.get("k")]
    assert {"mau_moi", "moi_do", "vien_moi", "mi_dam"} <= set(ks("Trang điểm")) and "mau_moi" not in ks("Mắt & Răng")
    tat_ca = [k for t in ca.GIAO_DIEN for k in ks(t["tab"]) if t["tab"] != "Màu sắc" or k]
    assert len([k for k in tat_ca if k in ("sang_da", "sang_mat", "khoi_sang", "dong_bo_da")]) == 4   # mỗi thanh 1 chỗ
    assert [s["title"] for s in the["Chi tiết"]["sections"]][:2] == ["Làm nét", "Khử nhiễu"]



@kiem("Dải ảnh: bỏ ảnh khỏi dự án (file giữ nguyên, phiên còn), chuyển vào Thùng rác (lỗi thì giữ trong dự án), đổi chỉ số")
def _():
    tm = os.path.join(TAM, "bo_khoi")
    anh_mau(tm, 4)
    d = lr.tao_du_an("Bỏ ảnh", tm)
    lr.mo_du_an(d["id"])
    f = list(lr.DA.tep)
    lr.luu_phien(f[1], {"phoi_sang": 0.2})
    lr.DA.dang_mo = 2
    r = lr.bo_anh_khoi_du_an([1])
    assert r["so_anh"] == 1 and lr.DA.tep == [f[0], f[2], f[3]] and os.path.exists(f[1])
    assert r["doi"] == {"0": 0, "1": -1, "2": 1, "3": 2} and lr.DA.dang_mo == 1
    assert lr.doc_json(lr.tep_du_an(d["id"]))["anh"] == [f[0], f[2], f[3]]
    assert lr.doc_phien(f[1])["ts"]["phoi_sang"] == 0.2
    goc = lr._vao_thung_rac
    lr._vao_thung_rac = lambda ds: [x for x in ds if x != f[3]]          # giả lập: f[3] Finder không chuyển được
    try:
        r = lr.bo_anh_khoi_du_an([0, 2], thung_rac=True)
    finally:
        lr._vao_thung_rac = goc
    assert r["so_anh"] == 1 and r["loi"] == 1 and lr.DA.tep == [f[2], f[3]]
    lr.xoa_du_an(d["id"])


shutil.rmtree(TAM, ignore_errors=True)
for ten, kq, ct in KQ:
    print(f"[{kq}] {ten}" + (f"\n{ct}" if ct else ""))
dat = sum(k == "ĐẠT" for _, k, _ in KQ)
print(f"\nKết quả: {dat}/{len(KQ)} đạt")
sys.exit(0 if dat == len(KQ) else 1)
