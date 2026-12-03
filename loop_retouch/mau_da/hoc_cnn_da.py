"""HUẤN LUYỆN MÔ HÌNH DA NHỎ (của riêng Loop Retouch) từ các cặp (màu Loop chưa làm da -> Evoto xuất).
Mô hình chỉ học phần VÂN / MỤN / NẾP NHĂN (chi tiết dưới cỡ ~fw/10); tông da (sáng, đều màu) do quy luật da_moi_hoc.json.
  - Mặt chuẩn hoá về bề rộng FW = 512 điểm ảnh (mặt to nhỏ học chung một thang).
  - Vào: L*a*b* của màu Loop (chuẩn hoá) + mặt nạ da.   Ra: phần sai khác chi tiết Evoto − Loop (L, a, b) đã bỏ tầng thấp.
  - Mất mát L1 chỉ trong da (bỏ chỗ Evoto bóp hình). 10 ảnh kiểm tra không dùng.
Ra: loop_retouch/da_moi_mh.pt (trọng số) – chạy bằng torch (đã có trong máy cho phần nhận người)."""
import json, os, glob, pickle, sys, time, random
import cv2, numpy as np, torch, torch.nn as nn

GOC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(GOC))
import da_moi_mh as MH                       # kiến trúc mô hình (dùng chung lúc chạy)

KT = {os.path.splitext(r["ten"])[0] for r in json.load(open(GOC + "/chon_50.json")) if r["kiem_tra"]}
FW, P = MH.FW, 160                           # bề rộng mặt chuẩn, cỡ mảnh học


def du_lieu(chi_kt=False):
    """Danh sách (x: 4×H×W float32, y: 3×H×W, m: H×W) theo từng khuôn mặt đã chuẩn hoá."""
    out = []
    for p in sorted(glob.glob(GOC + "/cap2/*.npz")):
        ten = os.path.basename(p)[:-4]
        if (ten in KT) != chi_kt:
            continue
        z = np.load(p); mats = pickle.loads(z["mats"].tobytes()); lech = z["lech"] / 10
        A0, B0 = cv2.imread(f"{GOC}/cap2/{ten}.mau.jpg"), cv2.imread(f"{GOC}/cap2/{ten}.ev.jpg")
        for f in mats:
            fw = f["box"][2]
            if fw < 150 or f.get("fp") is None:
                continue
            x0, y0, x1, y1, n = f["fp"]
            n = cv2.resize(n, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
            k = FW / fw
            sz = (max(8, int((x1 - x0) * k)), max(8, int((y1 - y0) * k)))
            A = cv2.resize(A0[y0:y1, x0:x1], sz, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
            B = cv2.resize(B0[y0:y1, x0:x1], sz, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
            da = cv2.resize((np.isin(n, (1, 10)) & (lech[y0:y1, x0:x1] < 1.5)).astype(np.uint8), sz, interpolation=cv2.INTER_NEAREST)
            dam = cv2.resize(np.isin(n, (1, 10)).astype(np.uint8), sz, interpolation=cv2.INTER_NEAREST)
            if da.sum() < P * P:
                continue
            x, la = MH.vao(A, dam)
            lb = cv2.cvtColor(B.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
            y = MH.cao_tan(lb - la)                  # chỉ phần chi tiết (bỏ tầng thấp: tông do quy luật lo)
            out.append((x, y.transpose(2, 0, 1).astype(np.float32), da.astype(np.float32), ten, round(fw)))
    return out


def manh(ds, so):
    X, Y, M = [], [], []
    while len(X) < so:
        x, y, m, *_ = random.choice(ds)
        H, W = m.shape
        if H < P or W < P:
            continue
        for _ in range(20):
            i, j = random.randrange(H - P + 1), random.randrange(W - P + 1)
            if m[i:i + P, j:j + P].mean() > 0.35:
                break
        else:
            continue
        xs, ys, ms = x[:, i:i + P, j:j + P], y[:, i:i + P, j:j + P], m[i:i + P, j:j + P]
        if random.random() < 0.5:
            xs, ys, ms = xs[:, :, ::-1], ys[:, :, ::-1], ms[:, ::-1]
        X.append(xs.copy()); Y.append(ys.copy()); M.append(ms.copy())
    return torch.tensor(np.stack(X)), torch.tensor(np.stack(Y)), torch.tensor(np.stack(M))[:, None]


def main():
    random.seed(0); torch.manual_seed(0)
    t0 = time.time()
    hoc, kt = du_lieu(False), du_lieu(True)
    print("mặt học", len(hoc), "mặt kiểm tra", len(kt), round(time.time() - t0), "s", flush=True)
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    mh = MH.MoHinh().to(dev)
    opt = torch.optim.AdamW(mh.parameters(), 2e-3, weight_decay=1e-4)
    BUOC = int(os.environ.get("BUOC", 3000))
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=BUOC)
    Xk, Yk, Mk = manh(kt, 96)
    Xk, Yk, Mk = Xk.to(dev), Yk.to(dev), Mk.to(dev)

    def mat(pred, y, m):
        return ((pred - y).abs() * m).sum() / (m.sum() * 3 + 1)
    for b in range(BUOC):
        X, Y, M = [t.to(dev) for t in manh(hoc, 16)]
        loss = mat(mh(X), Y, M)
        opt.zero_grad(); loss.backward(); opt.step(); sch.step()
        if b % 250 == 0 or b == BUOC - 1:
            with torch.no_grad():
                lk = mat(mh(Xk), Yk, Mk).item(); l0 = mat(torch.zeros_like(Yk), Yk, Mk).item()
            print(f"bước {b} học {loss.item():.4f} kiểm tra {lk:.4f} (không làm gì: {l0:.4f}) {time.time() - t0:.0f}s", flush=True)
    torch.save(mh.state_dict(), os.path.join(os.path.dirname(GOC), "da_moi_mh.pt"))
    print("đã lưu")


if __name__ == "__main__":
    main()
