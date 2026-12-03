"""Chọn 50 ảnh mẫu học da: chia theo nhóm đối tượng (quota), trong mỗi nhóm chọn ảnh mặt to & khác nhau nhất
(da sần/mịn, loang, đỏ, sáng tối, ấm lạnh, trong nhà/ngoài trời), không lấy ảnh chụp liên tiếp gần giống."""
import json, sys, numpy as np
S = sys.argv[1]
D = [json.loads(l) for l in open(S + "/dac_diem.jsonl")]
D = [d for d in D if "loi" not in d]
for d in D:
    d["g"] = [m for m in d["mats"] if m["da"] and m["lm"]]
    d["chinh"] = max(d["g"], key=lambda m: m["w"]) if d["g"] else None
    d["vt"] = np.asarray(d["vt"], np.float32)

def dv(d):          # vectơ đặc điểm để đo "khác nhau"
    m = d["chinh"]; a = m["da"]
    return np.array([a["san"] / 3, a["loang"] / 2, a["do_std"] / 2, a["L"] / 10, a["b"] / 5, a["a"] / 5,
                     d["L"] / 10, d["b"] / 5, d["ngoai"] * 4, m["w"] * 20, len(d["g"]) / 3, float(d["doc"])])

def co(d, gioi=None, tuoi=None, vai=None, wmin=0.0, nhom=None):
    ms = [m for m in d["g"] if m["w"] >= wmin and (gioi is None or m["gioi"] == gioi)
          and (tuoi is None or m["tuoi"] == tuoi) and (vai is None or (m["vai"] or "") == vai)]
    if nhom: return len([m for m in d["g"] if m["w"] >= wmin]) >= nhom
    return bool(ms)

QUOTA = [  # (tên, số ảnh, điều kiện)
    ("Cô dâu cận mặt", 10, lambda d: co(d, vai="co_dau", wmin=0.085)),
    ("Chú rể / nam cận mặt", 7, lambda d: co(d, gioi="nam", tuoi="lon", wmin=0.075)),
    ("Nữ lớn tuổi", 6, lambda d: co(d, gioi="nu", tuoi="gia", wmin=0.055)),
    ("Nam lớn tuổi", 6, lambda d: co(d, gioi="nam", tuoi="gia", wmin=0.055)),
    ("Trẻ em", 4, lambda d: co(d, tuoi="tre", wmin=0.045)),
    ("Nữ (khách, phù dâu)", 6, lambda d: co(d, gioi="nu", tuoi="lon", vai="", wmin=0.06)),
    ("Nhóm đông", 6, lambda d: co(d, wmin=0.045, nhom=4)),
    ("Cô dâu – chú rể vừa / xa", 5, lambda d: co(d, vai="co_dau", wmin=0.05) and not co(d, vai="co_dau", wmin=0.085)),
]
chon, nhom_cua = [], {}

def trung(d):
    for c in chon:
        if abs(c["i"] - d["i"]) <= 2: return True
        if abs(c["i"] - d["i"]) <= 12 and np.abs(c["vt"] - d["vt"]).mean() < 6: return True
    return False

for ten, n, dk in QUOTA:
    ung = [d for d in D if d["chinh"] and dk(d) and d not in chon]
    if not ung: print("không có ảnh cho", ten); continue
    X = np.array([dv(d) for d in ung])
    # điểm giá trị học: mặt to + nhiều mặt đủ lớn
    gt = np.array([d["chinh"]["w"] * 10 + 0.3 * min(len(d["g"]), 6) for d in ung])
    lay = []
    while len(lay) < n:
        if not lay and not chon:
            j = int(np.argmax(gt))
        else:
            ref = [dv(c) for c in chon] + [X[k] for k in lay]
            dmin = np.min(np.linalg.norm(X[:, None] - np.array(ref)[None], axis=2), axis=1)
            diem = dmin + 0.6 * gt
            diem[[k for k in range(len(ung)) if k in lay or trung(ung[k])]] = -1
            j = int(np.argmax(diem))
            if diem[j] < 0: break
        if trung(ung[j]) and lay: continue
        lay.append(j); chon.append(ung[j]); nhom_cua[ung[j]["ten"]] = ten
    print(f"{ten}: {len(lay)}/{n} (ứng viên {len(ung)})")
# bổ sung cho đủ 50 bằng ảnh khác biệt nhất còn lại
while len(chon) < 50:
    ung = [d for d in D if d["chinh"] and d not in chon and not trung(d) and d["chinh"]["w"] > 0.05]
    X = np.array([dv(d) for d in ung]); ref = np.array([dv(c) for c in chon])
    j = int(np.argmax(np.min(np.linalg.norm(X[:, None] - ref[None], axis=2), axis=1)))
    chon.append(ung[j]); nhom_cua[ung[j]["ten"]] = "Bổ sung đa dạng"
chon.sort(key=lambda d: d["i"])
# 10 ảnh kiểm tra (không cho học): rải đều các nhóm
kt = set()
for ten, *_ in QUOTA + [("Bổ sung đa dạng",)]:
    ds = [d for d in chon if nhom_cua[d["ten"]] == ten]
    if ds and len(kt) < 10: kt.add(ds[len(ds) // 2]["ten"])
for d in chon:
    if len(kt) >= 10: break
    kt.add(d["ten"])
ra = [{"i": d["i"], "ten": d["ten"], "nhom": nhom_cua[d["ten"]], "kiem_tra": d["ten"] in kt, "so_mat": len(d["g"]),
       "mat_to": d["chinh"]["w"], "ngoai": d["ngoai"], "da": d["chinh"]["da"]} for d in chon]
json.dump(ra, open(S + "/chon_50.json", "w"), ensure_ascii=False, indent=1)
print(len(ra), "ảnh;", sum(r["ngoai"] > 0.15 for r in ra), "ngoài trời;", sum(r["kiem_tra"] for r in ra), "kiểm tra")
