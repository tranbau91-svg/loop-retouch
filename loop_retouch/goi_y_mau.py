#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
goi_y_mau.py – GỢI Ý ẢNH MẪU GẦN GIỐNG ảnh đang mở (thẻ "Gần giống" của Thư viện phong cách).

Mỗi ảnh mẫu của một hồ sơ phong cách đã học (vd "HayDay Media", 1.260 ảnh thành phẩm) được mã hoá một lần bằng
OpenCLIP ViT-B/32 (cùng mô hình với nhan_nguoi.py) thành 2 véc-tơ:
  - cả khung ảnh: decor, bối cảnh, trong nhà / ngoài trời, ánh sáng;
  - riêng phần người (tách bằng Apple Vision, nền thay bằng xám): trang phục và màu áo (áo dài đỏ, váy cưới trắng…).
Ảnh đang mở mã hoá cùng cách; điểm giống = trung bình cosin hai véc-tơ (ảnh không có người: chỉ cả khung).
Nhãn chữ (zero-shot, chỉ để hiển thị): áo đọc trên phần người, decor đọc trên phần nền.

Áp tone: không áp một ảnh lẻ (1 ảnh không đủ để học), mà áp "tập con" = ảnh mẫu được bấm + các ảnh mẫu giống nó
nhất trong cùng hồ sơ. Khoá phong cách lưu trong thông số ảnh: "gan:<id hồ sơ>:<id1>,<id2>,…" -> ho_so() dựng
StyleProfile tạm từ đúng các ảnh mẫu đó (đặc trưng màu đã phân tích sẵn, không đo lại) và lưu đệm.

Chỉ mục: <DU_LIEU>/goi_y_mau/<id hồ sơ>.npz (ids, véc-tơ float16, nhãn, độ đậm màu). Ảnh mẫu mới / đổi được mã hoá
thêm, ảnh cũ dùng lại. Ảnh đen trắng (độ đậm màu thấp) không được gợi ý cho áp màu.
"""
import json
import os
import threading
from collections import OrderedDict

import cv2
import numpy as np

import nhan_nguoi as nn

TIEN_TO = "gan:"
SO_KEM = 5                  # số ảnh mẫu giống nhất đi kèm ảnh được bấm khi áp
CHROMA_TOI_THIEU = 6.0      # dưới mức này coi là ảnh đen trắng
_DONG = threading.Lock()
_TT = {}                    # id hồ sơ -> {"dang": "12/1260" | "", "loi": ""}
_CHI_MUC = {}               # id hồ sơ -> dict đã nạp
_HO_SO = OrderedDict()      # khoá gan: -> StyleProfile tạm
_ANH_NAY = OrderedDict()    # khoá ảnh đang mở -> véc-tơ

NHAN = {
    "ao": [("Áo dài đỏ", ["a bride wearing a red ao dai", "a couple in red vietnamese ao dai"]),
           ("Áo dài hồng", ["a bride wearing a pink ao dai", "people in pastel pink ao dai"]),
           ("Áo dài vàng", ["a bride wearing a yellow golden ao dai"]),
           ("Áo dài trắng", ["a bride wearing a white ao dai", "a woman in a cream white vietnamese ao dai"]),
           ("Áo dài xanh", ["a bride wearing a blue or green ao dai"]),
           ("Váy cưới trắng", ["a bride in a white western wedding gown with a veil", "a white ball gown wedding dress"]),
           ("Vest", ["a groom in a dark suit", "men wearing suits"]),
           ("Không người", ["a close-up detail photo of wedding decoration with no people", "wedding rings and jewelry still life"])],
    "decor": [("Decor đỏ", ["red wedding decorations with red flowers and red backdrop"]),
              ("Decor hồng", ["pink flower wedding decorations"]),
              ("Decor trắng – kem", ["white flowers and cream wedding decorations", "minimalist white interior"]),
              ("Decor pastel", ["purple and pastel colorful flower decorations"]),
              ("Cây xanh", ["green plants, trees and garden foliage"]),
              ("Tông tối – sân khấu", ["a dark wedding party at night with stage lights"])],
    "noi": [("Trong nhà", ["a photo taken indoors"]), ("Ngoài trời", ["a photo taken outdoors with sky and trees"])],
}
_CHU = {}


def thu_muc(du_lieu):
    return os.path.join(du_lieu, "goi_y_mau")


def co_mo_hinh():
    return nn.co_mo_hinh()


def _chu():
    """Véc-tơ chữ của các nhãn (tính một lần)."""
    if _CHU:
        return _CHU
    import open_clip
    import torch
    mh = nn._nap()
    tok = open_clip.get_tokenizer("ViT-B-32")
    with torch.no_grad():
        for k, ds in NHAN.items():
            vs = []
            for _, cau in ds:
                e = mh["m"].encode_text(tok(cau).to(mh["dev"])).float()
                e = e / e.norm(dim=-1, keepdim=True)
                v = e.mean(0)
                vs.append(v / v.norm())
            _CHU[k] = torch.stack(vs)
    return _CHU


def _chroma(bgr):
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    return float(np.percentile(np.hypot(lab[..., 1] - 128, lab[..., 2] - 128), 95))


def _mat_na_nguoi(bgr):
    """Mặt nạ người 0..1 hoặc None nếu không có Apple Vision. Tách người (mức cân bằng) chỉ tốt khi người lớn trong
    khung; ảnh toàn cảnh người nhỏ -> dùng mặt nạ tiền cảnh (người + vật nổi bật) như mat_na_ai."""
    try:
        import Quartz  # noqa: F401
        import Vision
        from Foundation import NSData
    except Exception:
        return None
    ok, b = cv2.imencode(".jpg", bgr)
    h = Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(b.tobytes(), len(b)), None)
    r = Vision.VNGeneratePersonSegmentationRequest.alloc().initWithCompletionHandler_(None)
    r.setQualityLevel_(1)
    ok, _ = h.performRequests_error_([r], None)
    m = _doc_pb(r.results()[0].pixelBuffer(), bgr) if ok and r.results() else None
    if m is not None and (m > 0.5).mean() >= 0.03:
        return m
    r = Vision.VNGenerateForegroundInstanceMaskRequest.alloc().initWithCompletionHandler_(None)
    ok, _ = h.performRequests_error_([r], None)
    if not ok or not r.results():
        return np.zeros(bgr.shape[:2], np.float32)
    o = r.results()[0]
    pb, _ = o.generateScaledMaskForImageForInstances_fromRequestHandler_error_(o.allInstances(), h, None)
    return _doc_pb(pb, bgr) if pb is not None else np.zeros(bgr.shape[:2], np.float32)


def _doc_pb(pb, bgr):
    """CVPixelBuffer mặt nạ (8 bit hoặc float32) -> mảng 0..1 cỡ ảnh bgr."""
    import Quartz
    Quartz.CVPixelBufferLockBaseAddress(pb, 1)
    try:
        w, hh = Quartz.CVPixelBufferGetWidth(pb), Quartz.CVPixelBufferGetHeight(pb)
        bpr = Quartz.CVPixelBufferGetBytesPerRow(pb)
        a = np.frombuffer(Quartz.CVPixelBufferGetBaseAddress(pb).as_buffer(bpr * hh), np.uint8).reshape(hh, bpr).copy()
        f32 = Quartz.CVPixelBufferGetPixelFormatType(pb) == 1278226534
    finally:
        Quartz.CVPixelBufferUnlockBaseAddress(pb, 1)
    m = a.view(np.float32)[:, :w] if f32 else a[:, :w].astype(np.float32) / 255.0
    return cv2.resize(np.clip(m, 0, 1).astype(np.float32), (bgr.shape[1], bgr.shape[0]))


def _ma_hoa(anh):
    """[ảnh BGR] -> (véc-tơ cả khung [n,512], véc-tơ phần người [n,512] (0 nếu không có người), nhãn [n])."""
    import torch
    nguoi, nen, co = [], [], []
    for im in anh:
        mk = _mat_na_nguoi(im)
        if mk is None or (mk > 0.5).mean() < 0.03:
            co.append(False)
            nguoi.append(im)
            nen.append(im)
            continue
        ys, xs = np.where(mk > 0.5)
        c = im[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()
        c[mk[ys.min():ys.max() + 1, xs.min():xs.max() + 1] < 0.5] = 128
        g = im.copy()
        g[mk > 0.3] = 128
        co.append(True)
        nguoi.append(c)
        nen.append(g)
    with nn._KHOA:
        chu = _chu()
        ef, en, eb = nn._vecto(anh), nn._vecto(nguoi), nn._vecto(nen)
        pa = torch.softmax(100 * en @ chu["ao"].T, -1).cpu().numpy()
        pd = torch.softmax(100 * eb @ chu["decor"].T, -1).cpu().numpy()
        pn = torch.softmax(100 * ef @ chu["noi"].T, -1).cpu().numpy()
    ef, en = ef.cpu().numpy(), en.cpu().numpy()
    nhan = []
    for j in range(len(anh)):
        if co[j]:
            ao = NHAN["ao"][int(pa[j, :-1].argmax())][0]       # có người -> không chọn nhãn "Không người"
        else:
            en[j] = 0
            ao = "Không người"
        nhan.append([ao, NHAN["decor"][int(pd[j].argmax())][0], NHAN["noi"][int(pn[j].argmax())][0]])
    return ef, en, nhan


def _diem(cm, v, vn):
    """Điểm giống (cosin) của mọi ảnh mẫu với (v cả khung, vn phần người)."""
    sim = cm["emb"] @ v
    if np.any(vn):
        sn = cm["emb_nguoi"] @ vn
        co = np.any(cm["emb_nguoi"], axis=1)
        sim = np.where(co, 0.5 * (sim + sn), sim - 0.08)     # mẫu không người kém phù hợp với ảnh có người
    return sim


def _doc_anh(duong):
    """Ảnh mẫu thu nhỏ (cạnh dài 448) hoặc None."""
    im = cv2.imread(duong, cv2.IMREAD_REDUCED_COLOR_4)
    if im is None:
        im = cv2.imread(duong)
    if im is None:
        return None
    s = 448 / max(im.shape[:2])
    return cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im


def nap_chi_muc(du_lieu, pid):
    if pid in _CHI_MUC:
        return _CHI_MUC[pid]
    f = os.path.join(thu_muc(du_lieu), pid + ".npz")
    if not os.path.isfile(f):
        return None
    z = np.load(f, allow_pickle=False)
    if "emb_nguoi" not in z.files:          # chỉ mục bản cũ -> lập lại
        return None
    cm = {"ids": [str(x) for x in z["ids"]], "van_tay": [str(x) for x in z["van_tay"]],
          "emb": z["emb"].astype(np.float32), "emb_nguoi": z["emb_nguoi"].astype(np.float32),
          "chroma": z["chroma"].astype(np.float32),
          "nhan": json.loads(str(z["nhan"]))}
    _CHI_MUC[pid] = cm
    return cm


def _ghi(du_lieu, pid, cm):
    os.makedirs(thu_muc(du_lieu), exist_ok=True)
    f = os.path.join(thu_muc(du_lieu), pid + ".npz")
    tam = f + ".tmp.npz"
    np.savez(tam, ids=np.array(cm["ids"]), van_tay=np.array(cm["van_tay"]), emb=cm["emb"].astype(np.float16),
             emb_nguoi=cm["emb_nguoi"].astype(np.float16), chroma=cm["chroma"], nhan=json.dumps(cm["nhan"], ensure_ascii=False))
    os.replace(tam, f)
    _CHI_MUC[pid] = cm


def can_lap(du_lieu, prof):
    """True nếu chỉ mục chưa có hoặc thiếu / lệch so với ảnh mẫu của hồ sơ."""
    cm = nap_chi_muc(du_lieu, prof.id)
    if cm is None:
        return True
    cu = dict(zip(cm["ids"], cm["van_tay"]))
    return any(cu.get(s.id) != s.fingerprint for s in prof.usable_samples())


def lap_chi_muc(du_lieu, prof):
    """Mã hoá các ảnh mẫu còn thiếu (chạy nền). Tiến độ ở trang_thai(pid)."""
    pid = prof.id
    tt = _TT.setdefault(pid, {"dang": "", "loi": ""})
    with _DONG:
        try:
            cm = nap_chi_muc(du_lieu, pid) or {"ids": [], "van_tay": [], "emb": np.zeros((0, 512), np.float32),
                                                "emb_nguoi": np.zeros((0, 512), np.float32),
                                                "chroma": np.zeros(0, np.float32), "nhan": []}
            cu = {i: k for k, i in enumerate(cm["ids"])}
            mau = prof.usable_samples()
            ids, vt, emb, embn, chroma, nhan = [], [], [], [], [], []
            moi = []
            for s in mau:
                k = cu.get(s.id)
                if k is not None and cm["van_tay"][k] == s.fingerprint:
                    ids.append(s.id); vt.append(s.fingerprint); emb.append(cm["emb"][k]); embn.append(cm["emb_nguoi"][k])
                    chroma.append(cm["chroma"][k]); nhan.append(cm["nhan"][k])
                else:
                    moi.append(s)
            for a in range(0, len(moi), 16):
                tt["dang"] = f"{a}/{len(moi)}"
                lo, anh = [], []
                for s in moi[a:a + 16]:
                    im = _doc_anh(s.path)
                    if im is not None:
                        lo.append(s)
                        anh.append(im)
                if not anh:
                    continue
                e, en, nh = _ma_hoa(anh)
                for j, s in enumerate(lo):
                    ids.append(s.id); vt.append(s.fingerprint); emb.append(e[j]); embn.append(en[j])
                    chroma.append(_chroma(anh[j])); nhan.append(nh[j])
            _ghi(du_lieu, pid, {"ids": ids, "van_tay": vt, "emb": np.array(emb, np.float32).reshape(-1, 512),
                                "emb_nguoi": np.array(embn, np.float32).reshape(-1, 512),
                                "chroma": np.array(chroma, np.float32), "nhan": nhan})
            tt["loi"] = ""
        except Exception as e:  # lỗi mã hoá không được làm hỏng phần mềm
            tt["loi"] = str(e)
        finally:
            tt["dang"] = ""


def trang_thai(pid):
    return _TT.get(pid, {"dang": "", "loi": ""})


def _vecto_anh(bgr, khoa):
    if khoa in _ANH_NAY:
        return _ANH_NAY[khoa]
    s = 448 / max(bgr.shape[:2])
    im = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else bgr
    e, en, nh = _ma_hoa([im])
    v = (e[0], en[0], nh[0])
    _ANH_NAY[khoa] = v
    while len(_ANH_NAY) > 50:
        _ANH_NAY.popitem(last=False)
    return v


def goi_y(du_lieu, pid, bgr, khoa, n=24):
    """Các ảnh mẫu giống ảnh đang mở nhất: (nhãn ảnh này, [{sid, diem 0..100, nhan}])."""
    cm = nap_chi_muc(du_lieu, pid)
    if cm is None or not cm["ids"]:
        return [], []
    v, vn, nh = _vecto_anh(bgr, khoa)
    sim = _diem(cm, v, vn)
    sim[cm["chroma"] < CHROMA_TOI_THIEU] = -1           # ảnh đen trắng không dùng để áp màu
    thu_tu = np.argsort(-sim)[:n]
    return nh, [{"sid": cm["ids"][k], "diem": int(round(100 * max(0.0, float(sim[k])))), "nhan": cm["nhan"][k]}
                for k in thu_tu if sim[k] > -1]


def goi_y_dam(du_lieu, pid, bgr, khoa, dam_cua, n=12):
    """Gợi ý theo BỘ ẢNH (đám): mỗi đám là một phong cách trọn vẹn người chỉnh giữ đều qua mọi kiểu ảnh (toàn cảnh,
    cận, chi tiết) – đo trên HayDay: độ phân tán trong 1 đám ~1,74 so với ~2,19 của 10 ảnh ngẫu nhiên.
    dam_cua: {id ảnh mẫu: tên đám (thư mục)}. Điểm đám = trung bình 3 ảnh giống nhất của đám.
    Trả [{dam, diem, so_anh, sids (xếp theo độ giống)}]."""
    cm = nap_chi_muc(du_lieu, pid)
    if cm is None or not cm["ids"]:
        return []
    v, vn, _ = _vecto_anh(bgr, khoa)
    sim = _diem(cm, v, vn)
    nhom = {}
    for k, sid in enumerate(cm["ids"]):
        if cm["chroma"][k] >= CHROMA_TOI_THIEU and sid in dam_cua:
            nhom.setdefault(dam_cua[sid], []).append((float(sim[k]), sid))
    kq = []
    for dam, ds in nhom.items():
        ds.sort(reverse=True)
        diem = float(np.mean([x for x, _ in ds[:3]]))
        kq.append({"dam": dam, "diem": int(round(100 * max(0.0, diem))), "so_anh": len(ds), "sids": [s for _, s in ds]})
    kq.sort(key=lambda x: -x["diem"])
    return kq[:n]


def khoa_tap_con(du_lieu, pid, sid, so_kem=SO_KEM):
    """Khoá phong cách 'gan:' = ảnh mẫu sid + so_kem ảnh mẫu giống nó nhất (bỏ ảnh đen trắng)."""
    cm = nap_chi_muc(du_lieu, pid)
    if cm is None or sid not in cm["ids"]:
        raise ValueError("Ảnh mẫu không có trong chỉ mục gợi ý")
    k = cm["ids"].index(sid)
    sim = _diem(cm, cm["emb"][k], cm["emb_nguoi"][k])
    sim[cm["chroma"] < CHROMA_TOI_THIEU] = -1
    sim[k] = 2.0
    chon = [cm["ids"][j] for j in np.argsort(-sim)[:so_kem + 1] if sim[j] > -1]
    return f"{TIEN_TO}{pid}:{','.join(chon)}"


def la_tap_con(khoa):
    return isinstance(khoa, str) and khoa.startswith(TIEN_TO)


def ho_so(lib, khoa):
    """Hồ sơ theo khoá: id thường -> lib.get; 'gan:…' -> hồ sơ tạm chỉ gồm các ảnh mẫu đó (lưu đệm)."""
    if not la_tap_con(khoa):
        return lib.get(khoa)
    if khoa in _HO_SO:
        _HO_SO.move_to_end(khoa)
        return _HO_SO[khoa]
    from loop_style.profile import StyleProfile, build_profile
    _, pid, ds = khoa.split(":", 2)
    goc = lib.get(pid)
    can = set(ds.split(","))
    p = StyleProfile(name=f"{goc.name} · gần giống", id=khoa, settings=goc.settings)
    p.samples = [s for s in goc.samples if s.id in can]
    if not p.usable_samples():
        raise ValueError("Các ảnh mẫu gần giống không còn trong hồ sơ – hãy chọn lại ở thẻ Gần giống")
    build_profile(p)
    _HO_SO[khoa] = p
    while len(_HO_SO) > 40:
        _HO_SO.popitem(last=False)
    return p


def mau_cua(lib, khoa):
    """(id hồ sơ gốc, [id ảnh mẫu]) của khoá 'gan:' – để giao diện đánh dấu ảnh đang áp."""
    if not la_tap_con(khoa):
        return "", []
    _, pid, ds = khoa.split(":", 2)
    return pid, ds.split(",")
