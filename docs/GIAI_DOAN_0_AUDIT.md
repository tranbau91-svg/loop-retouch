# Loop AI Retouch – Giai đoạn 0: Audit

Ngày: 2026-10-29, 21:4x (+07). Không sửa code, không cài mô hình hay thư viện. Các kiểm tra chạy trên **bản sao** dữ liệu
người dùng (`LOOP_STYLE_HOME` trỏ vào thư mục tạm); thư mục dữ liệu thật được băm trước/sau: **không thay đổi**.

Ký hiệu: **[XM]** đã xác minh từ code / lệnh chạy thật · **[CXM]** chưa xác minh · **[GĐ]** giả định kỹ thuật.

---

## 1. Framework, entry point, Python, dependencies, pipeline ảnh

| Mục | Kết quả | |
|---|---|---|
| Framework UI | PySide6 6.12.0 (`QMainWindow`, `QThreadPool`/`QRunnable`, `QPainter`) – `loop_style/ui/*.py` | [XM] |
| Entry point | `main.py`: không tham số → `loop_style.ui.app.run_app()` → `StyleLearningWindow` (3 tab); có tham số → CLI `create/add/analyze/show/apply/backup/restore`; `--check` | [XM] |
| Launcher | `run.sh` → `~/.venvs/loop-ai-culling/bin/python main.py` | [XM] |
| Python | 3.12.15 arm64 (uv), venv `~/.venvs/loop-ai-culling` **dùng chung** với Loop AI Culling / Loop Film | [XM] |
| Dependencies khai báo | `requirements.txt`: PySide6≥6.6, numpy≥1.26, Pillow≥10, opencv-contrib-python≥4.8, rawpy≥0.19, pytest≥8 | [XM] |
| Đã cài thực tế | numpy 2.5.4, OpenCV 5.0.0 (contrib), Pillow 13.0.0, PySide6 6.12.0, rawpy 0.27.1, scipy 1.18.1, mediapipe 1.1.1, torch 2.14.1, torchvision 0.29.1, open_clip 3.3.0, pillow-heif 1.8.1 | [XM] |
| Chưa cài | onnxruntime, coremltools, scikit-image, basicsr/gfpgan/facexlib | [XM] |
| Mã nguồn | 15 file Python, 3.192 dòng trong `loop_style/` + `main.py`; 6 file test | [XM] |
| Thay đổi từ lần audit trước | Không (mtime/sha256 khớp lần sửa cuối 21:33) | [XM] |

**Pipeline ảnh [XM]**

```
load_image (image_io.py)
  JPEG/PNG/TIFF 8-bit: Pillow → exif_transpose → ICC ≠ sRGB thì chuyển sRGB → float32 RGB [0,1]
  PNG/TIFF 16-bit: đọc bit depth từ header → OpenCV IMREAD_UNCHANGED → BGR→RGB → xoay theo EXIF
  RAW: rawpy.postprocess (camera WB, 16-bit, sRGB); khi phân tích dùng half_size
  lỗi → ImageLoadError
→ StyleTransferEngine.prepare: resize 1600 → YuNet + mặt nạ vùng → đặc trưng (1024px)
→ plan(): AdjustmentPlan (thông số số học, có giới hạn)
→ render(): Lab; ảnh > 6 MP chạy theo dải có lề chồng; preserve_gamut; trộn theo cường độ (0% = mảng gốc)
→ save_image: từ chối ghi đè nguồn / file đã có; JPEG q95 4:4:4 + EXIF (orientation = 1) + ICC sRGB;
  TIFF/PNG 16-bit qua OpenCV
UI: preview 1800px ở luồng nền ("mới nhất thắng"); export full-res ở luồng nền; undo/redo = snapshot thanh trượt
```

## 2. Git, backup, khả năng khôi phục

| Mục | Kết quả | |
|---|---|---|
| Git của dự án này | **Không có** (`fatal: not a git repository`). `.gitignore` đã có sẵn. | [XM] |
| Git các dự án bên cạnh | `Loop Film/` có git (commit gần nhất `f12c3b6`); `LoopAICulling/` không có | [XM] |
| Time Machine | `tmutil: No destinations configured`; ổ `/Volumes/SAMSUNG DO` nằm trong danh sách **Excluded** | [XM] |
| Ổ chứa mã nguồn | exFAT, USB, còn trống 998 GB. exFAT không có symlink và tạo file `._*` | [XM] |
| Dữ liệu người dùng | `~/Library/Application Support/LoopStyleLearning/`: `styles.db` (53 KB), thumbs, log; thư mục `backups/` **trống** | [XM] |
| Hồ sơ hiện có | 1 hồ sơ “Ao dai mau do”: 2 ảnh mẫu (ảnh chụp màn hình PNG), trạng thái ready, độ tin cậy “rất thấp”, 2/2 ảnh phát hiện được khuôn mặt | [XM] |
| Cơ chế khôi phục trong app | Sao lưu/khôi phục hồ sơ `.loopstyle` (đã có test) | [XM] |

**Kết luận:** hiện **không thể khôi phục mã nguồn** nếu sửa hỏng. Trước Giai đoạn 1 cần (với sự đồng ý của bạn):
`git init` + commit đầu tiên ghi lại trạng thái đã kiểm thử, cộng một bản zip của thư mục dự án và một bản `.loopstyle`
của hồ sơ, đặt ở ổ khác.

## 3. Kiểm tra không thay đổi dữ liệu (chạy thật)

| Kiểm tra | Kết quả | |
|---|---|---|
| `main.py --check` | Đủ thư viện; YuNet tìm thấy tại thư mục mô hình của LoopAICulling | [XM] |
| `main.py list` (trên bản sao) | Đọc đúng hồ sơ “Ao dai mau do” | [XM] |
| `pytest` | **39 passed** / 22,8 s | [XM] |
| Mở UI offscreen trên bản sao | Mở trong 0,71 s, 3 tab, 1 hồ sơ, 2 thumbnail, 9 nhóm đặc trưng, không có hộp thoại lỗi | [XM] |
| Pipeline trên ảnh thật của bạn (1506×2182, 3,3 MP, PNG) | load 0,12 s · prepare 0,50 s · plan 0,06 s · preview 0,30 s · render full 0,45 s · save 0,05 s · RAM đỉnh 1,34 GB; YuNet: 2 mặt; file nguồn không đổi (SHA-256) | [XM] |
| Thư mục dữ liệu thật trước/sau | Băm toàn bộ file: không đổi | [XM] |

**Phát hiện mới [XM]:** `library.add_samples` ghi `width/height` của bản thu nhỏ dùng làm thumbnail (353×512), không
phải kích thước gốc (1506×2182). Chỉ ảnh hưởng thông tin hiển thị, không ảnh hưởng phân tích. Đề xuất sửa ở Giai đoạn 1.

## 4. Module tái sử dụng được và phần còn thiếu (so với nhóm chức năng kiểu Evoto)

### Tái sử dụng được [XM]
| Module | Dùng cho |
|---|---|
| `image_io` (load/save, orientation, ICC, 16-bit, RAW, chống ghi đè, thumbnail) | Mọi module retouch |
| `ui/widgets.run_task`, `CompareView` | Xử lý nền, Before/After |
| `engine.preserve_gamut`, `tone_lut` (PCHIP đơn điệu), render theo dải | Color/Light, chống cháy |
| `regions` (YuNet, mô hình da Mahalanobis, mặt nạ lá/trời/trắng, Lab) | Mặt nạ da, màu theo vùng |
| `StyleTransferEngine` + hồ sơ phong cách | Bước "AI color" trong pipeline |
| `library`/`storage` SQLite + `.loopstyle` | Mẫu lưu preset retouch |
| Mô hình có sẵn trên máy: `face_landmarker.task` (478 điểm), `face_recognition_sface` | Face retouch; kiểm tra giữ nhận dạng |

### Thiếu
| Nhóm Evoto | Tính năng | Hiện trạng | Cần |
|---|---|---|---|
| Nền tảng | Lịch sử thao tác, lưu phiên chỉnh (sidecar), đồng bộ thiết lập cho cả bộ, hủy render | Chỉ có snapshot thanh trượt | EditSession (GĐ1) |
| Màu & sáng | Exposure, contrast, highlights/shadows/whites/blacks, WB, HSL, LUT, auto WB | Chỉ có style learning | Color ops (GĐ1) |
| Da | Làm mịn giữ texture, xoá mụn/đốm, đều màu da, quầng mắt, bóng dầu, nếp nhăn | Chưa có | FaceLandmarker (đã có), guided filter (đã có) |
| Mặt & ngũ quan | Sáng mắt, trắng răng, son môi/makeup, liquify mặt | Chưa có | Landmark (đã có); liquify là thao tác hình học |
| Cơ thể | Thon người, kéo chân, eo, tay, cổ | Chưa có | Pose + segmenter (**chưa có mô hình**) |
| Tóc | Tóc con/tóc bay, làm dày tóc | Chưa có | Segmenter tóc + inpainting (**chưa có mô hình**) |
| Nền & trang phục | Xoá nếp nhăn phông/váy, mở rộng nền, xoá người thừa | Chưa có | Inpainting (LaMa…) – nặng, cần đánh giá |
| Nâng cấp AI | Phục hồi mặt mờ, upscale | Chưa có | Plugin GFPGAN (venv riêng), Real-ESRGAN |
| Khác | Xoá loá kính, hai cằm | Chưa có | Cần mô hình chuyên dụng – để sau |

## 5. Rủi ro tương thích trên Apple Silicon

| Rủi ro | Mức | |
|---|---|---|
| Venv dùng chung: cài thư viện AI mới có thể đổi numpy/torch/opencv và làm hỏng Loop AI Culling | Cao | [XM] venv chung; [GĐ] mức hậu quả |
| MediaPipe Python trên macOS chỉ chạy CPU (XNNPACK); FaceLandmarker khởi tạo 0,22 s | Trung bình (tốc độ) | [XM] chạy CPU; [CXM] thời gian trên ảnh nhiều mặt |
| torch MPS: đã xác minh khả dụng; nhiều mô hình (GFPGAN, LaMa) dùng op MPS chưa hỗ trợ → cần `PYTORCH_ENABLE_MPS_FALLBACK=1`, có thể chậm/sai float16 | Trung bình | [XM] MPS chạy; [CXM] từng mô hình |
| GFPGAN/basicsr gọi `torchvision.transforms.functional_tensor`, module này đã bị xoá ở torchvision 0.29 | Cao cho plugin | [XM] |
| CodeFormer: giấy phép S-Lab cấm dùng thương mại | Pháp lý | [GĐ] theo hiểu biết về license; cần đọc lại bản gốc |
| onnxruntime/CoreML chưa cài – phương án chạy mô hình ONNX nhanh trên ANE/GPU | Thấp (chưa cần) | [XM] chưa cài |
| OpenCV 5.0: DNN engine mới in cảnh báo `setPreferableTarget` (đã tắt bằng `OPENCV_LOG_LEVEL`), YuNet vẫn đúng | Thấp | [XM] |
| RAM hợp nhất 16 GB dùng chung CPU/GPU: ảnh 24 MP float32 = 288 MB/bản; lần đo trước export 24 MP lên 3,5–4,2 GB | Trung bình | [XM] số đo; [GĐ] cộng thêm warp/mô hình sẽ vượt 6 GB nếu không xử lý theo dải |
| exFAT: không symlink (venv phải ở home), file `._*` (đã lọc), không có quyền Unix đầy đủ | Thấp | [XM] |
| Qt trên macOS in `getApplicationProperty…` / IMK khi gõ tiếng Việt – vô hại | Thấp | [XM] log; [GĐ] vô hại |

**Chưa xác minh [CXM]:** RAW thật (chưa có file RAW để thử); ảnh 16-bit TIFF có ICC khác sRGB; ảnh nhiều người /
toàn thân / váy rộng; tốc độ trên ảnh 45–60 MP; giao diện thật (chỉ thử offscreen và qua lần chạy `./run.sh` của bạn).

## 6. Đề xuất Giai đoạn 1 – Nền tảng chỉnh sửa + Màu & Sáng (không cần mô hình mới)

### Tạo mới
| File | Nội dung |
|---|---|
| `loop_style/edit/__init__.py` | Xuất API |
| `loop_style/edit/session.py` | `EditSession`: ảnh gốc bất biến, proxy preview ≤ 2048 px (float32), danh sách thao tác có thứ tự, cache kết quả từng bước, `render_preview()`, `render_full()` theo dải, `close()` giải phóng bộ nhớ |
| `loop_style/edit/history.py` | `History`: undo/redo theo snapshot tham số, giới hạn 100 bước, gộp các thay đổi liên tiếp của cùng một thanh trượt |
| `loop_style/edit/ops/base.py` | `Operation` (`params`, `validate`, `analyze`, `apply`, `is_identity`, `geometric`), registry |
| `loop_style/edit/ops/light_color.py` | Exposure (EV, tuyến tính), contrast, highlights, shadows, whites, blacks (đường cong đơn điệu), nhiệt độ/tint, saturation/vibrance, HSL 8 dải màu |
| `loop_style/edit/ops/lut.py` | Đọc `.cube` 3D, áp trilinear, cường độ 0–100% |
| `loop_style/edit/ops/style.py` | Bọc `StyleTransferEngine` hiện có thành một Operation |
| `loop_style/edit/sidecar.py` | Lưu/mở phiên chỉnh `<ảnh>.loopedit.json` cạnh thư mục xuất (chỉ tham số, không chứa ảnh) |
| `loop_style/ui/retouch_panel.py` | Tab ④ “Chỉnh sửa / Retouch”: danh sách thao tác, thanh trượt, Undo/Redo/Về gốc, Before/After (`CompareView`), xuất ảnh / xuất cả bộ với cùng thiết lập |
| `tests/test_edit_session.py`, `tests/test_light_color.py`, `tests/test_lut.py`, `tests/test_retouch_ui.py` | Unit test + UI offscreen |

### Sửa (tối thiểu)
| File | Thay đổi |
|---|---|
| `loop_style/ui/style_window.py` | Thêm tab ④ (3 tab cũ giữ nguyên) |
| `loop_style/ui/widgets.py` | `LatestOnlyRunner`: chỉ một render preview chạy tại một thời điểm, yêu cầu mới thay yêu cầu đang chờ |
| `loop_style/image_io.py` | Tuỳ chọn `strip_gps` khi xuất (mặc định giữ hành vi cũ) |
| `loop_style/library.py` | Sửa lỗi lưu kích thước gốc của ảnh mẫu |
| `README.md`, `docs/TEST_REPORT.md` | Cập nhật |

Không động tới: `analyzer.py`, `profile.py`, `storage.py`, `engine.py` (chỉ bọc lại), các dự án Loop khác, venv.

## 7. Tiêu chí nghiệm thu Giai đoạn 1

1. 39 test hiện có vẫn đạt; 3 tab cũ hoạt động như trước.
2. Mọi thao tác ở giá trị mặc định → ảnh ra **bằng đúng** ảnh gốc (so sánh mảng).
3. Undo/Redo khôi phục chính xác tham số và ảnh preview (so sánh mảng); “Về ảnh gốc” trả về ảnh gốc.
4. Preview và export khớp nhau: chênh ≤ 2/255 sau khi thu nhỏ export về kích thước preview.
5. Export giữ độ phân giải, orientation, độ sâu bit (16-bit vào thì 16-bit ra), không ghi đè ảnh gốc (SHA-256 không đổi).
6. Từng tham số đơn điệu đúng chiều (tăng exposure thì sáng hơn…); không có NaN/Inf; vùng chưa cháy thì không bị cháy.
7. LUT `.cube` identity cho ra ảnh gốc (±1/255); LUT mẫu khớp kết quả tham chiếu.
8. Kéo thanh trượt liên tục không chạy chồng render (tối đa 1 đang chạy + 1 đang chờ); preview 1800 px ≤ 0,3 s.
9. Ảnh 24 MP: export ≤ 10 s, RAM đỉnh ≤ 3 GB, giải phóng về mức nền sau khi đóng ảnh.
10. Phiên chỉnh lưu/mở lại được từ sidecar và cho ra cùng kết quả.
11. Báo cáo test chỉ ghi PASS cho test đã thực sự chạy.

## 8. Lộ trình các giai đoạn sau (đề xuất, sẽ chốt từng giai đoạn)

| GĐ | Nội dung | Mô hình mới |
|---|---|---|
| 2 | Da: làm mịn giữ texture, xoá mụn/đốm, đều màu, quầng mắt, bóng dầu | Không (FaceLandmarker có sẵn) |
| 3 | Mắt/răng/môi (chỉ màu), liquify khuôn mặt (tắt mặc định) | Không |
| 4 | Cơ thể: thon người, eo, tay, kéo chân | Pose Landmarker, selfie multiclass segmenter (~46 MB) |
| 5 | Tóc bay, nếp nhăn phông/váy, xoá chi tiết thừa | Inpainting (LaMa ONNX) – cần đánh giá RAM |
| 6 | Phục hồi mặt AI (GFPGAN, venv riêng), upscale | GFPGAN (~350 MB) |

## 9. Việc cần bạn quyết định trước Giai đoạn 1

1. Cho phép `git init` + commit đầu tiên trong thư mục dự án, và tạo bản zip dự phòng (đặt ở đâu?).
2. Có tạo bản `.loopstyle` của hồ sơ “Ao dai mau do” trước khi sửa không?
3. Chốt phạm vi Giai đoạn 1 như mục 6 (nền tảng + màu/sáng + LUT), hay thay đổi.
