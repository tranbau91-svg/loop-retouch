# Loop AI Retouch – Báo cáo audit (Nhiệm vụ A)

Ngày audit: 2026-10-29. Chỉ đọc và kiểm tra, **chưa sửa code**. Mọi kết luận lấy từ mã nguồn và lệnh chạy thật trên máy.

## 1. Dự án hiện có

| Mục | Thực tế |
|---|---|
| Thư mục | `/Volumes/SAMSUNG DO/PHAN MEM/Claude/AI Style Learning` (ổ exFAT ngoài, không phải git repo) |
| Ứng dụng | **Loop AI Style Learning**, khoảng 3.200 dòng Python, 39 test (đều đạt) |
| Framework UI | **PySide6 6.12.0**, xác định qua `loop_style/ui/*.py` (QMainWindow, QThreadPool, QRunnable) |
| Python | 3.12.15, venv `~/.venvs/loop-ai-culling` (**dùng chung với Loop AI Culling / Loop Film**) |
| Entry point | `main.py` → không có tham số: `loop_style.ui.app.run_app()` → `StyleLearningWindow`; có tham số: CLI (`create/add/analyze/show/apply/backup/restore`) |
| Launcher | `run.sh`, `setup_env.sh` (dùng uv, không cài lại môi trường) |
| Cấu hình / dữ liệu | `loop_style/config.py`; dữ liệu tại `~/Library/Application Support/LoopStyleLearning/` (SQLite `styles.db`, `thumbs/`, `logs/`); đổi bằng `LOOP_STYLE_HOME` |
| Dự án bên cạnh | `Loop Film/`, `LoopAICulling/`: phần mềm chọn lọc ảnh/video, **không phải** trình chỉnh ảnh, không là nơi tích hợp |

Chưa có trình chỉnh ảnh tổng quát. Bề mặt chỉnh sửa duy nhất là **tab ③ “Áp dụng phong cách”** trong
`loop_style/ui/style_window.py`. Theo quy tắc “không tạo app thứ hai”, retouch sẽ được tích hợp vào chính cửa sổ này.

### Cấu trúc module

```
main.py                     entry point (GUI + CLI)
loop_style/config.py        đường dẫn, định dạng, phiên bản
loop_style/image_io.py      load_image / save_image / resize_max / make_thumbnail
loop_style/regions.py       YuNet + Haar, mặt nạ da/lá/trời/trắng, Lab, zone weights
loop_style/analyzer.py      StyleAnalyzer
loop_style/profile.py       StyleProfile, tổng hợp robust
loop_style/storage.py       SQLite
loop_style/library.py       nghiệp vụ hồ sơ
loop_style/engine.py        StyleTransferEngine, TraditionalBackend, tone_lut, preserve_gamut, render theo dải
loop_style/describe.py      diễn giải tiếng Việt
loop_style/ui/app.py        QApplication + palette tối
loop_style/ui/widgets.py    run_task (QThreadPool), to_qimage, CompareView
loop_style/ui/style_window.py  cửa sổ chính 3 tab
tests/                      pytest, ảnh tổng hợp
```

## 2. Pipeline ảnh hiện tại

| Khâu | Cách làm hiện tại (file:hàm) |
|---|---|
| Tải ảnh | `image_io.load_image`: JPEG/PNG/TIFF dùng Pillow, `exif_transpose` theo orientation, chuyển ICC không phải sRGB sang sRGB. PNG/TIFF 16-bit đọc bằng OpenCV `IMREAD_UNCHANGED` rồi tự xoay theo EXIF. RAW dùng `rawpy.postprocess` (camera WB, 16-bit, sRGB). Kết quả là **float32 RGB [0,1] H×W×3**. Ảnh lỗi ném `ImageLoadError`. |
| RGB/BGR | Bên trong **luôn là RGB**. BGR chỉ xuất hiện ở biên OpenCV (`_load_16bit_cv`, `cv2.imwrite` 16-bit, YuNet) và đều được chuyển đổi tường minh. MediaPipe cần SRGB uint8 RGB, nên khớp sẵn. |
| Preview | `style_window._on_target_selected` giữ ảnh full-res + bản xem trước `resize_max(…, 1800)` + `PreparedInput` (phân tích 1024px). `_rerender` render trên bản 1800px ở luồng nền, kết quả cũ bị bỏ bằng token “mới nhất thắng”. |
| Export | `export_current` / `export_batch` render độ phân giải gốc ở luồng nền. Ảnh > 6 MP render theo dải có lề chồng (`TraditionalBackend.render`). `save_image` từ chối ghi đè ảnh nguồn và file đã có; JPEG 95 4:4:4 + EXIF (orientation = 1) + ICC sRGB; TIFF/PNG 16-bit dùng OpenCV. |
| Undo/Redo | **Chỉ ở tầng UI**: `self.history` / `self.redo_stack` lưu snapshot các control (cường độ, nhóm, offsets, đã áp dụng hay chưa). Không có mô hình thao tác (operation stack) trong engine. Danh sách không giới hạn. |
| Xử lý nền | `ui/widgets.run_task` → `QThreadPool.globalInstance()`, có giữ tham chiếu signal. **Không có hủy tác vụ**; kéo thanh trượt nhanh có thể chạy nhiều render song song. |
| Bộ nhớ | Ảnh 24 MP giữ ở float32 = 288 MB/bản. Đo thực tế lúc export 24 MP: đỉnh RSS khoảng 3,5–4,2 GB. Khi đổi ảnh, `self.work` bị ghi đè nhưng không giải phóng chủ động. |

## 3. Môi trường & phần cứng (đo trên máy)

| Thành phần | Kết quả |
|---|---|
| Máy | Apple **M1 Pro**, 16 GB, macOS 27.0.1, arm64 |
| torch / torchvision | 2.14.1 / 0.29.1 – **MPS built & available**, đã chạy thử phép nhân ma trận trên MPS: OK |
| mediapipe | 1.1.1 – có `FaceLandmarker`, `PoseLandmarker`, `ImageSegmenter`; FaceLandmarker khởi tạo 0,22 s (CPU, XNNPACK). MediaPipe Python trên macOS chạy **CPU**, không có GPU delegate. |
| OpenCV | 5.0.0 contrib: có `ximgproc.guidedFilter`, `createLineSegmentDetector`, `inpaint`, `remap` |
| Khác | numpy 2.5.4, Pillow 13.0.0, scipy 1.18.1, rawpy 0.27.1, pillow-heif 1.8.1, open_clip 3.3.0 |
| Chưa cài | onnxruntime, coremltools, scikit-image, basicsr, gfpgan, facexlib, realesrgan |
| Mô hình có sẵn (của Loop AI Culling, chỉ đọc) | `face_detection_yunet_2023mar.onnx`, `face_landmarker.task` (478 điểm + blendshapes), `face_recognition_sface_2021dec.onnx`, CLIP |
| Mô hình còn thiếu | `pose_landmarker_full/heavy.task` (khớp cơ thể), `selfie_multiclass_256x256.tflite` (tóc / da mặt / da người / quần áo / nền) |

## 4. Rủi ro tương thích

1. **Venv dùng chung**: cài GFPGAN/basicsr vào `~/.venvs/loop-ai-culling` có thể kéo theo đổi phiên bản torch/numpy/opencv và làm hỏng Loop AI Culling. → Không cài vào venv chung; plugin AI nặng chạy ở **venv riêng** (gọi qua subprocess) hoặc qua ONNX.
2. **GFPGAN không chạy được nguyên trạng**: `basicsr` import `torchvision.transforms.functional_tensor`, module này đã bị xoá. Đã kiểm tra: torchvision 0.29 không còn module đó. Cần shim hoặc bản ONNX.
3. **Giấy phép CodeFormer**: S-Lab License 1.0, **cấm dùng thương mại**. Loop Production là studio thương mại → loại khỏi kế hoạch, trừ khi có giấy phép riêng. GFPGAN là Apache-2.0, dùng được, nhưng cần kiểm tra license của từng file trọng số.
4. **Thứ tự pipeline**: Style Learning phân tích ảnh để lập kế hoạch màu. Nếu biến dạng hình học chạy sau, mặt nạ sẽ lệch. → Thứ tự bắt buộc: **hình học (body/legs) → retouch da → màu (manual/style) → enhancement**, và mỗi bước phân tích trên kết quả của bước trước.
5. **Preview ≠ export cho phép warp**: trường dịch chuyển phải tính ở độ phân giải preview rồi **nhân tỉ lệ và upsample** cho export, nếu không kết quả sẽ khác preview. Mặt nạ cũng vậy.
6. **Bộ nhớ**: thêm các thao tác ở float32 full-res (remap cần map_x/map_y float32 = 2×96 MB với ảnh 24 MP) sẽ vượt 4 GB nếu không xử lý theo tile/dải và giải phóng sớm.
7. **Ràng buộc hiện có**: README/engine cam kết Style Learning “không thay đổi hình dáng”. Body Reshape / Leg Lengthening phải là **thao tác riêng, tắt mặc định, ghi rõ trong lịch sử**, không gộp vào style.
8. **EXIF khi xuất**: `save_image` chép toàn bộ EXIF gốc, **kể cả GPS** nếu có. Nên thêm tuỳ chọn xoá GPS khi xuất giao khách.
9. **Biến dạng trên ảnh thật**: ảnh nhiều người (warp lan sang người bên cạnh), váy cưới rộng (segmentation coi váy là thân người), nền có đường thẳng (cửa, cột, gạch). Cần giới hạn biên độ, mặt nạ theo từng người và phát hiện đường thẳng (LSD) để cảnh báo/giảm warp.

## 5. Vị trí tích hợp đề xuất

Thêm lớp **EditSession** (non-destructive) dưới UI và **tab ④ “Retouch”** trong `StyleLearningWindow`. Không tạo cửa sổ hay app mới.

```
LoadedImage (bất biến, không bao giờ ghi)
   └─ EditSession: proxy preview (≤2048px) + danh sách Operation có thứ tự + lịch sử undo/redo (snapshot tham số)
        ops theo thứ tự: body_reshape → leg_lengthen → face_retouch → color → style(StyleTransferEngine) → face_enhance(plugin)
        render_preview(): cache kết quả từng op trên proxy; đổi tham số op k chỉ render lại từ k trở đi
        render_full(): theo dải/tile, dùng lại trường warp & mặt nạ đã nhân tỉ lệ, giải phóng sau từng op
```

API chung cho mọi module (`Operation`):
- `Params`: dataclass, có `validate()` (kẹp biên, kiểm kiểu)
- `analyze(proxy) -> State`: landmark, mặt nạ, trường warp; có cache
- `apply(img, state, scale) -> img`: thuần hàm, không sửa đầu vào
- `is_identity(params)`: tham số mặc định → bỏ qua, trả nguyên mảng
- `geometric: bool`

## 6. File dự kiến tạo / sửa

**Tạo mới**
| File | Nội dung |
|---|---|
| `loop_style/edit/__init__.py`, `session.py` | EditSession, History (giới hạn bước), cache, render preview/full, giải phóng bộ nhớ |
| `loop_style/edit/ops/base.py` | `Operation`, `Params`, đăng ký op |
| `loop_style/edit/ops/color.py` | Exposure (tuyến tính), contrast, highlights/shadows/whites/blacks (đường cong đơn điệu), WB temp/tint, saturation/vibrance, LUT `.cube` 3D (trilinear) |
| `loop_style/edit/ops/style.py` | Adapter bọc `StyleTransferEngine` hiện có |
| `loop_style/edit/ops/face_retouch.py` | FaceLandmarker → mặt nạ da trừ mắt/mày/môi/lỗ mũi; tách tần số (guided filter) giữ texture; xoá đốm nhỏ có giới hạn (inpaint) |
| `loop_style/edit/ops/body_reshape.py` | Pose + segmentation theo từng người → trường dịch chuyển mượt, `cv2.remap`; giới hạn biên độ; giảm warp gần đường thẳng (LSD) |
| `loop_style/edit/ops/leg_lengthen.py` | Pose hông/gối/cổ chân → remap dọc đơn điệu trong một dải, giới hạn ≤ 8% |
| `loop_style/edit/ops/face_enhance.py` | Plugin tuỳ chọn GFPGAN (venv riêng / ONNX), tắt mặc định, trộn theo cường độ, kiểm tra nhận dạng bằng SFace trước/sau |
| `loop_style/vision/landmarks.py`, `segmentation.py`, `warp.py`, `models.py` | Wrapper MediaPipe (thread-local), trường warp (tính ở proxy → nhân tỉ lệ), quản lý tải mô hình **có hỏi người dùng** |
| `loop_style/ui/retouch_panel.py` | Tab ④: thanh trượt từng module, chọn người, bật/tắt, Before/After dùng lại `CompareView` |
| `tests/test_edit_session.py`, `test_color_ops.py`, `test_face_retouch.py`, `test_warp.py`, `test_leg_lengthen.py`, `test_face_enhance_plugin.py` | unit test từng module + kiểm tra ảnh gốc bất biến |

**Sửa (tối thiểu)**
| File | Thay đổi |
|---|---|
| `loop_style/ui/style_window.py` | Thêm tab ④; tab ③ giữ nguyên hành vi |
| `loop_style/ui/widgets.py` | Thêm hủy/gộp render (chỉ một render preview chạy tại một thời điểm) |
| `loop_style/image_io.py` | Tuỳ chọn xoá GPS khi xuất (mặc định giữ hành vi cũ) |
| `loop_style/config.py` | Đường dẫn mô hình pose/segmenter |
| `requirements.txt`, `README.md`, `docs/TEST_REPORT.md` | Cập nhật |

Không sửa: `analyzer.py`, `profile.py`, `storage.py`, `library.py`, `engine.py` (chỉ được bọc lại), và các dự án Loop khác.

## 7. Kế hoạch triển khai theo giai đoạn (mỗi giai đoạn chạy toàn bộ test trước khi sang giai đoạn sau)

| # | Giai đoạn | Điều kiện hoàn thành |
|---|---|---|
| B | EditSession + History + preview proxy + export theo dải + hủy render + giải phóng bộ nhớ; tab ④ khung trống có Undo/Redo/Về gốc | 39 test cũ đạt + test session (identity, undo/redo, preview khớp export ±1/255, ảnh gốc bất biến, RAM 24 MP < 3 GB) |
| C1 | Color Grading + LUT `.cube` + adapter Style | test từng tham số đơn điệu, 0 = identity, LUT identity = ảnh gốc |
| C2 | Face Retouch | test texture còn lại ≥ ngưỡng, mắt/môi không đổi (chênh pixel trong vùng mắt ≈ 0) |
| C3 | Body Reshape (cần tải pose + segmenter) | trường warp mượt, không gập (Jacobian > 0), pixel ngoài mặt nạ người + lề không đổi |
| C4 | Leg Lengthening | ánh xạ dọc đơn điệu, ngoài dải không đổi, giới hạn % |
| C5 | Face Enhancement plugin (venv riêng) | chỉ bật khi có môi trường; thiếu plugin thì báo rõ, không crash; nhận dạng SFace ≥ ngưỡng |
| D | Kiểm thử ảnh thật: chân dung, toàn thân, váy rộng, nhiều người, nền đường thẳng; đo preview/export, RAM, CPU vs MPS | báo cáo số đo thật + danh sách ca biến dạng sai |

## 8. Cần quyết định trước khi làm

1. **Ảnh thử có quyền sử dụng**: ảnh khách hàng Loop có đồng ý (chỉ ở máy, không đưa vào thư mục test) hay ảnh CC0/Unsplash/Pexels tải về?
2. **Tải mô hình** (chỉ một lần, sau đó offline): `pose_landmarker_heavy.task` khoảng 30 MB, `selfie_multiclass_256x256.tflite` khoảng 16 MB, và GFPGAN v1.4 khoảng 350 MB nếu làm C5.
3. **Venv riêng** cho plugin GFPGAN (khuyến nghị) thay vì cài vào venv dùng chung.
