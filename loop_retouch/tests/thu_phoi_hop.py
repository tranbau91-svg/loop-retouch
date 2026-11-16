"""Thử PHỐI HỢP nhiều chức năng cùng lúc: dựng ảnh với N tổ hợp thông số ngẫu nhiên (màu, mẫu màu, mặt nạ, xoá, da cũ
+ mới, mặt, mắt, dáng cũ + mới, chi tiết, xoay / cắt / lật, nhóm người…) trên ảnh cưới thật, bắt mọi lỗi, cảnh báo số
học (NaN) và sai kích thước.   python loop_retouch/tests/thu_phoi_hop.py [số tổ hợp]
Cần ảnh 'ANH CHINH THU/P1064540_074030_KHACH.jpg' (không có thì bỏ qua)."""
import os,sys,time,tempfile,json,traceback,random
os.environ.setdefault("GLOG_minloglevel","2"); os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL","3"); os.environ.setdefault("OPENCV_LOG_LEVEL","ERROR")
GOC=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(GOC); os.environ["LOOP_RETOUCH_DU_LIEU"]=tempfile.mkdtemp(); sys.path.insert(0,GOC)
if not os.path.exists("ANH CHINH THU/P1064540_074030_KHACH.jpg"):
    print("Bỏ qua: không có ảnh thử"); sys.exit(0)
import numpy as np,cv2
import loop_retouch as lr, dang_nguoi_ai as da, da_ai as dai
ca=lr.ca; N=int(sys.argv[1]) if len(sys.argv)>1 else 60; R=random.Random(7)
goc=lr.doc_anh("ANH CHINH THU/P1064540_074030_KHACH.jpg"); xem=ca.thu_nho(goc,1800)
m0,ng=lr.phan_tich(goc); mats=ca.doi_ty_le(m0,1800/max(goc.shape[:2]))
SL={}
for t in ca.GIAO_DIEN:
    for s in t["sections"]:
        for it in s["items"]:
            if it.get("t")=="slider": SL[it["k"]]=(it["min"],it["max"])
            if it.get("t")=="cap_lr": SL[it["k1"]]=SL[it["k2"]]=(it["min"],it["max"])
NHOM={"mau":["nhiet_do_k","sac_thai","phoi_sang","tuong_phan","do_choi","vung_sang","vung_toi","mau_trang","mau_den","do_tuoi","bao_hoa","khu_suong","do_ro","ket_cau","dc_sang","dc_toi","cg_tron","cal_do_h","cal_la_s"],
 "da_cu":["xoa_mun","min_da","van_da","dong_bo_da","sang_mat","sang_da","hong_da","bong_dau","quang_tham","bong_mat","khoi_sang","khoi_toi","da_than","toc_muot","toc_dam","che_hoi"],
 "da_moi":["do_bong","ket_cau_van","do_net_da","da_mem","dong_bo_nhieu","deu_mat","da_than_theo_mat","deu_than","da_am","da_tint"],
 "mat":["thon_mat","v_line","dai_cam","mat_to","thon_mui","co_mieng","mat_sang","trang_mat","net_mat","trang_rang","mi_dam","trong_den","mau_moi","moi_do","vien_moi"],
 "dang":[k for k,*_ in da.THANH if k not in ("ai_kieu",)]+["keo_chan","thon_nguoi","xoa_nhan"],
 "chi_tiet":["do_sac_net","khu_nhieu_hat","giam_nhieu_mau","kn_canh","nhieu_hat","lam_sang_goc"]}
def ngau(k):
    a,b=SL.get(k,(0,100)); return round(R.uniform(a,b)*R.choice([0.3,0.6,1.0]),2)
loi=[]; tg=[]
for n in range(N):
    ts={}
    for g,ks in NHOM.items():
        if R.random()<0.6:
            for k in R.sample(ks,min(len(ks),R.randint(1,6))): ts[k]=ngau(k)
    if R.random()<0.3: ts["che_do"]=1
    if R.random()<0.3: ts.update(lut="MAU.cube",hoc_muc=R.randint(30,150))
    if R.random()<0.4: ts["ai_kieu"]=R.randint(0,4)
    if R.random()<0.3: ts["da_kieu"]=R.randint(0,3)
    if R.random()<0.4: ts.update(da_tong=R.randint(20,100),da_tong_L=R.choice([77,60,45]),da_tong_a=10,da_tong_b=15)
    if R.random()<0.2: ts["ram_nang"]=1
    if R.random()<0.4: ts["mat_na"]=[{"id":f"m{j}","loai":R.choice(["nguoi","mot","nen","co"]),"mat":R.randint(0,16),"pham_vi":R.choice(["ca","da","toc","ao"]),
        "dao":R.randint(0,1),"co":[{"d":[[R.random(),R.random()],[R.random(),R.random()]],"r":0.03,"xoa":R.randint(0,1)}],"ts":{"phoi_sang":R.uniform(-1,1),"nhiet_do_k":R.randint(3000,8000)}} for j in range(R.randint(1,3))]
    if R.random()<0.3: ts["xoa"]=[{"d":[[R.random(),R.random()]],"r":0.01}]
    if R.random()<0.3: ts["tat_nhom"]=R.sample(list(lr.lc.khoa_nhom()),3)
    if R.random()<0.4: ts.update(xoay=R.uniform(-30,30),phong=R.randint(100,150),dich_ngang=R.randint(-100,100))
    if R.random()<0.4: ts.update(xoay90=R.randint(0,3),lat_ngang=R.randint(0,1),lat_doc=R.randint(0,1))
    if R.random()<0.5:
        w,h=R.uniform(0.2,1),R.uniform(0.2,1); ts.update(cat_tl=1,cat_x=R.uniform(0,1-w),cat_y=R.uniform(0,1-h),cat_w=w,cat_h=h)
    if R.random()<0.3: ts["nhom"]={"co_dau":{"tong":R.randint(30,150),"rieng":{"min_da":50,"eo_t":60,"da_tong":80,"da_tong_L":77}}}
    if R.random()<0.15: ts["xem_goc_hinh"]=1
    if R.random()<0.15: ts["cat_bo_qua"]=1
    if R.random()<0.4: ts["mat_na_chi_tiet"]=1
    if R.random()<0.3: ts.update(nen_sach=R.choice([0,50,100]),nen_thay=R.choice([0,60,100]),nen_mau=R.choice([0,0x3D7CC9,0x141414]),nen_bong=R.randint(0,100))
    m=[dict(f) for f in mats]
    if R.random()<0.5: m[0]["vai"]="co_dau"
    p=ca.doc_tham_so(ts)
    t=time.time()
    import warnings; warnings.simplefilter("error", RuntimeWarning)
    try:
        lr.lc.dat_mats(m,xem)
        out=ca.chinh(xem.copy(),m,p,ng)
        dt=time.time()-t; tg.append(dt)
        bad=[]
        if out is None or out.ndim!=3 or out.dtype!=np.uint8: bad.append("kiểu ảnh sai")
        else:
            H,W=xem.shape[:2]
            if int(p.get("xoay90",0))%2: H,W=W,H
            if p.get("xem_goc_hinh"): H,W=xem.shape[:2]
            if p.get("cat_w",0)>0 and not p.get("cat_bo_qua") and not p.get("xem_goc_hinh"):
                eh,ew=round(p["cat_h"]*H),round(p["cat_w"]*W)
                if abs(out.shape[0]-eh)>2 or abs(out.shape[1]-ew)>2: bad.append(f"cỡ {out.shape[:2]} khác {eh,ew}")
            elif out.shape[:2]!=(H,W): bad.append(f"cỡ {out.shape[:2]} khác {(H,W)}")
            if out.std()<1: bad.append("ảnh phẳng/đen")
        if bad: loi.append((n,bad,sorted(ts)))
    except Exception as e:
        loi.append((n,[f"{type(e).__name__}: {e}"],traceback.format_exc(limit=4)))
print(f"{N} tổ hợp · lỗi {len(loi)} · thời gian tb {np.mean(tg):.2f}s, chậm nhất {max(tg):.2f}s")
for l in loi[:8]: print("LỖI",l[0],l[1]); print(l[2] if isinstance(l[2],str) else ", ".join(l[2])[:300])
sys.stdout.flush()
os._exit(1 if loi else 0)      # thoát ngay: bỏ qua lời báo dọn dẹp vô hại của MediaPipe khi Python tắt
