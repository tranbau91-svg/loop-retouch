#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
nhan_nguoi.py – TỰ NHẬN ĐỐI TƯỢNG từng khuôn mặt: nam / nữ, trẻ em / người lớn / lớn tuổi, cô dâu / chú rể.

Mô hình: OpenCLIP ViT-B/32 (LAION-2B, giấy phép MIT) chạy trên máy (GPU Apple qua torch MPS, không có thì CPU),
tệp loop_retouch/CLIP/open_clip_pytorch_model.bin. Cách làm "zero-shot": so ảnh với các câu mô tả
("ảnh một người đàn ông", "cô dâu mặc váy cưới trắng và khăn voan"…), không cần huấn luyện thêm.
  - giới tính, tuổi: vùng đầu (khuôn mặt nới rộng);
  - cô dâu / chú rể: vùng nửa thân trên (váy cưới, voan, vest, hoa cài áo); mỗi ảnh tối đa 1 cô dâu, 1 chú rể.
Kết quả gán vào nhóm sẵn có của phần mềm (Nữ, Nam, Trẻ em, Nữ lớn tuổi, Nam lớn tuổi, Cô dâu, Chú rể) – người dùng
vẫn gán tay / đăng ký khuôn mặt được và việc gán tay luôn được ưu tiên.
Không có mô hình / thư viện -> trả rỗng, phần mềm chạy như cũ.
"""
import os
import threading

import cv2
import numpy as np

THU_MUC = os.path.dirname(os.path.abspath(__file__))
TEP = os.path.join(THU_MUC, "CLIP", "open_clip_pytorch_model.bin")
_MH = {"m": None, "tien_xu_ly": None, "chu": None, "dev": None, "loi": ""}
_KHOA = threading.Lock()

CAU = {
    "gioi": [["a photo of a man", "a close-up photo of a man's face", "a photo of a boy"],
             ["a photo of a woman", "a close-up photo of a woman's face", "a photo of a girl"]],
    "tuoi": [["a photo of a young child", "a photo of a little kid", "a photo of a baby"],
             ["a photo of a young adult", "a photo of an adult person in their thirties", "a photo of a teenager"],
             ["a photo of an elderly person", "a photo of an old person with wrinkles and grey hair", "a photo of a senior citizen"]],
    # đám cưới Việt: cô dâu áo dài đỏ + khăn voan / váy trắng; chú rể áo dài khăn đóng / vest cài hoa (kiểm thử S52:
    # cô dâu áo dài đỏ chỉ được 0–2 % "cô dâu" khi chỉ có câu váy trắng)
    "vai": [["a bride wearing a white wedding dress and veil", "a bride in a wedding gown", "a bride with a bridal veil and bouquet",
             "a Vietnamese bride wearing a red ao dai and a red bridal veil", "a bride in a traditional red Vietnamese wedding dress with gold jewelry"],
            ["a groom in a wedding suit with a boutonniere", "a bridegroom in a white suit", "a groom wearing a tuxedo",
             "a Vietnamese groom wearing a red ao dai and a khan dong headband", "a groom in a dark suit with a red boutonniere"],
            ["a wedding guest", "a person at a wedding party", "a guest in ordinary clothes"]],
}


def co_mo_hinh():
    return os.path.isfile(TEP) and os.path.getsize(TEP) > 100_000_000


def _nap():
    if _MH["m"] is not None:
        return _MH
    import open_clip
    import torch
    m, _, tien = open_clip.create_model_and_transforms("ViT-B-32", pretrained=TEP)
    m.eval()
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    m = m.to(dev)
    tok = open_clip.get_tokenizer("ViT-B-32")
    chu = {}
    with torch.no_grad():
        for k, nhom in CAU.items():
            vs = []
            for cau in nhom:
                e = m.encode_text(tok(cau).to(dev)).float()
                e = e / e.norm(dim=-1, keepdim=True)
                v = e.mean(0)
                vs.append(v / v.norm())
            chu[k] = torch.stack(vs)
    _MH.update(m=m, tien_xu_ly=tien, chu=chu, dev=dev)
    return _MH


def _vecto(crops):
    import torch
    from PIL import Image
    mh = _nap()
    x = torch.stack([mh["tien_xu_ly"](Image.fromarray(cv2.cvtColor(c, cv2.COLOR_BGR2RGB))) for c in crops]).to(mh["dev"])
    with torch.no_grad():
        e = mh["m"].encode_image(x).float()
    return e / e.norm(dim=-1, keepdim=True)


def _cat(img, x0, y0, x1, y1):
    H, W = img.shape[:2]
    x0, y0, x1, y1 = int(max(0, x0)), int(max(0, y0)), int(min(W, x1)), int(min(H, y1))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    return img[y0:y1, x0:x1]


def nhan_dien(img, mats):
    """Danh sách theo từng khuôn mặt: {gioi: nam|nu, tuoi: tre|lon|gia, vai: co_dau|chu_re|'', diem…}."""
    if not mats or not co_mo_hinh():
        return [{} for _ in mats]
    try:
        import torch
        dau, than, chon = [], [], []
        for i, f in enumerate(mats):
            x, y, w, h = f["box"]
            a = _cat(img, x - 0.35 * w, y - 0.45 * h, x + 1.35 * w, y + 1.25 * h)
            b = _cat(img, x - 1.6 * w, y - 0.6 * h, x + 2.6 * w, y + 4.5 * h)
            if a is not None and b is not None:
                dau.append(a)
                than.append(b)
                chon.append(i)
        kq = [{} for _ in mats]
        if not chon:
            return kq
        with _KHOA:
            ed, et = _vecto(dau), _vecto(than)
            chu = _MH["chu"]
            pg = torch.softmax(100 * ed @ chu["gioi"].T, -1).cpu().numpy()
            pt = torch.softmax(100 * ed @ chu["tuoi"].T, -1).cpu().numpy()
            pv = torch.softmax(100 * et @ chu["vai"].T, -1).cpu().numpy()
        for j, i in enumerate(chon):
            gioi = "nu" if pg[j, 1] > 0.5 else "nam"
            tuoi = ["tre", "lon", "gia"][int(np.argmax(pt[j]))]
            if tuoi == "gia" and pt[j, 2] < 0.55:            # chưa chắc là người lớn tuổi -> người lớn
                tuoi = "lon"
            if tuoi == "tre" and pt[j, 0] < 0.8:             # cô dâu trang điểm đậm, mặt trẻ hay bị nhận nhầm trẻ em
                tuoi = "lon"                                  # (S52 P1410188: 0.64) -> chỉ nhận trẻ em khi thật chắc
            kq[i] = {"gioi": gioi, "tuoi": tuoi, "p_nu": round(float(pg[j, 1]), 3), "p_tuoi": [round(float(v), 3) for v in pt[j]],
                     "p_co_dau": round(float(pv[j, 0]), 3), "p_chu_re": round(float(pv[j, 1]), 3), "vai": ""}
        # mỗi ảnh tối đa 1 cô dâu (nữ, điểm váy cưới cao nhất) và 1 chú rể (nam). Chú rể: ưu tiên người nam ĐỨNG GẦN cô
        # dâu, mặt lớn (S52 P1453105: ông khách vest đen ở mép ảnh điểm "chú rể" 0.96 cao hơn chú rể thật đang rót rượu)
        cdj = [(pv[j, 0], j, i) for j, i in enumerate(chon) if kq[i]["gioi"] == "nu" and kq[i]["tuoi"] != "tre"]
        i_cd = None
        if cdj:
            d, j, i = max(cdj)
            if d > 0.5:
                kq[i]["vai"] = "co_dau"
                i_cd = i
        to_nhat = max(mats[i]["box"][2] for i in chon)
        nam = [(j, i) for j, i in enumerate(chon) if kq[i]["gioi"] == "nam" and kq[i]["tuoi"] != "tre"]
        gan = []
        if i_cd is not None:
            bx, by, bw, bh = mats[i_cd]["box"]
            for j, i in nam:
                x, y, w, h = mats[i]["box"]
                kc = np.hypot((x + w / 2) - (bx + bw / 2), (y + h / 2) - (by + bh / 2)) / max(bw, w)
                if kc <= 2.2 and w >= 0.6 * bw and x >= 0 and x + w <= img.shape[1]:
                    gan.append((float(pv[j, 1]) + 0.3 * w / to_nhat, i))
        if gan:                                        # người nam đứng sát cô dâu, mặt cỡ tương đương: chú rể
            kq[max(gan)[1]]["vai"] = "chu_re"
        elif nam:
            d, i = max((float(pv[j, 1]), i) for j, i in nam)
            if d > 0.5:
                kq[i]["vai"] = "chu_re"
        # đã có cô dâu mà chưa có chú rể: người nam điểm "chú rể" cao nhất đứng sát cô dâu (trong ~3 bề ngang mặt)
        cd = [i for i in chon if kq[i].get("vai") == "co_dau"]
        if cd and not any(kq[i].get("vai") == "chu_re" for i in chon):
            bx, _, bw, _ = mats[cd[0]]["box"]
            gan = [(kq[i]["p_chu_re"], i) for i in chon if kq[i]["gioi"] == "nam" and kq[i]["tuoi"] != "tre"
                   and abs(mats[i]["box"][0] - bx) < 3.2 * bw]
            if gan and max(gan)[0] > 0.2:
                kq[max(gan)[1]]["vai"] = "chu_re"
        return kq
    except Exception as e:
        _MH["loi"] = str(e)
        return [{} for _ in mats]


def nhom_tu_dong(d):
    """Kết quả nhận diện -> nhóm của phần mềm."""
    if not d:
        return ""
    if d.get("tuoi") == "tre":
        return "tre_em"
    if d.get("tuoi") == "gia":
        return "nu_lon" if d.get("gioi") == "nu" else "nam_lon"
    return d.get("gioi", "")
