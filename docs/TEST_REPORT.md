# Báo cáo kiểm thử – Loop AI Style Learning

- Thời điểm chạy: 2026-10-29 21:25 (+07:00), máy `Loops-MacBook-Pro.local` (Apple M1 Pro, 16 GB RAM, macOS 27)
- Môi trường: Python 3.12.15 (`~/.venvs/loop-ai-culling`), numpy 2.5.4, OpenCV 5.0.0, Pillow 13.0.0, PySide6 6.12.0, rawpy 0.27.1, pytest 9.1.1
- Lệnh: `QT_QPA_PLATFORM=offscreen ~/.venvs/loop-ai-culling/bin/python -m pytest -v`
- **Kết quả thực tế: 39 passed, 0 failed, 0 skipped, 0 error – 24.4 s**

Dữ liệu test là ảnh tổng hợp sinh trong lúc chạy (trời, cỏ, mảng màu da, váy trắng, vest đen, nhiễu), ảnh mẫu được
“chỉnh” bằng một phép biến đổi Lab đã biết – nhờ vậy kiểm chứng được engine học đúng hướng. Không dùng ảnh khách hàng.
Mỗi test dùng thư mục dữ liệu tạm (`LOOP_STYLE_HOME`), không đụng hồ sơ thật.

## Đối chiếu yêu cầu ↔ test

| Yêu cầu | Test | Kết quả |
|---|---|---|
| Import nhiều ảnh (JPG/PNG/TIFF, thư mục, ảnh trùng, ảnh lỗi, file không hỗ trợ, file `._` exFAT) | `test_library::test_import_many_with_duplicates_errors_unsupported` | PASSED |
| Tạo, lưu, tải lại hồ sơ; chạy lại ứng dụng vẫn dùng được hồ sơ cũ | `test_library::test_persistence_across_restart`, `test_create_profile_validation` | PASSED |
| Phân tích ảnh mẫu – đặc trưng đo từ pixel thật, không hằng số | `test_library::test_analyze_extracts_real_features`, `test_regions::test_features_are_measured_not_constant` | PASSED |
| Bổ sung mẫu, cập nhật hồ sơ (chỉ phân tích ảnh mới) | `test_library::test_add_more_samples_and_reanalyze_incrementally` | PASSED |
| Loại / xoá mẫu sai; phát hiện ảnh lệch phong cách | `test_library::test_exclude_and_remove_samples` | PASSED |
| Độ tin cậy thấp khi ít mẫu; cảnh báo trộn điều kiện ánh sáng | `test_low_confidence_with_few_samples`, `test_mixed_conditions_detected` | PASSED |
| Hồ sơ trống, ảnh mẫu hỏng, ảnh mẫu bị di chuyển + tìm lại | `test_empty_profile_and_engine_refuses`, `test_corrupt_sample_does_not_break_profile`, `test_missing_samples_and_relink` | PASSED |
| Sao lưu & khôi phục | `test_library::test_backup_and_restore` | PASSED |
| Áp dụng phong cách vào ảnh mới – thay đổi theo đúng hướng ảnh mẫu (ấm/lạnh/tối) | `test_engine::test_learned_style_moves_toward_references`, `test_tone_learns_brightness` | PASSED |
| Cường độ 0% không thay đổi ảnh (so sánh mảng tuyệt đối) | `test_engine::test_strength_zero_is_identity`, `test_all_groups_off_is_identity` | PASSED |
| Cường độ 100% không sinh pixel bất hợp lệ (NaN/Inf/ngoài [0,1]) | `test_engine::test_strength_full_valid_pixels`, `test_image_io::test_invalid_pixels_rejected` | PASSED |
| Cường độ tăng dần → thay đổi tăng dần | `test_engine::test_strength_is_monotonic` | PASSED |
| Không cháy váy trắng, không dìm vùng tối, da tự nhiên | `test_white_dress_and_shadows_protected`, `test_skin_stays_natural`, `test_tone_lut_monotonic_and_safe` | PASSED |
| Bảo toàn độ phân giải & orientation (EXIF 6 và 8), 16-bit | `test_image_io::test_exif_orientation_applied_and_preserved_on_export`, `test_engine::test_resolution_orientation_and_no_overwrite`, `test_16bit_output_kept`, `test_image_io::test_16bit_tiff_roundtrip` | PASSED |
| Không ghi đè ảnh gốc (băm SHA-256 trước/sau) | `test_image_io::test_never_overwrite_source`, `test_engine::test_resolution_orientation_and_no_overwrite`, `test_library::test_exclude_and_remove_samples` | PASSED |
| Nhất quán trong một bộ ảnh; ưu tiên mẫu cùng điều kiện chụp | `test_set_consistency_improves`, `test_condition_matching_prefers_similar_samples` | PASSED |
| Render theo dải (ảnh lớn) khớp render một lần | `test_strip_render_matches_full_render` | PASSED |
| Vùng da/lá/trời/trắng; mô hình da học từ khuôn mặt | `test_regions::test_masks_locate_regions`, `test_skin_model_from_detected_face` | PASSED |
| Giao diện: danh sách hồ sơ, đặc trưng, áp dụng, hoàn tác/làm lại, về ảnh gốc, xuất ảnh | `test_ui::test_window_lists_profiles_and_features`, `test_apply_undo_reset_export` | PASSED |

## Lỗi do test phát hiện và đã sửa trong quá trình làm

1. Khôi phục sao lưu vào cùng máy bị lỗi `UNIQUE constraint failed: samples.id` → cấp ID mẫu mới khi khôi phục.
2. Giới hạn chống cháy sáng của đường cong tông bị bước “đơn điệu hoá” đẩy ngược lên → dùng trần đơn điệu tăng.
3. Váy trắng bị cháy thêm khi dịch màu cân bằng trắng (vượt gamut) → thêm bước bảo vệ gamut theo từng pixel.
4. Giao diện: kết quả tác vụ nền bị mất do đối tượng signal bị thu gom rác → giữ tham chiếu tới khi xong.

## Đo hiệu năng (script riêng, không thuộc pytest)

| Việc | Kết quả |
|---|---|
| Phân tích 12 ảnh mẫu 6 MP | 1.3 s |
| Áp dụng + render ảnh 24 MP (6000×4000) độ phân giải gốc | 7.0 s (render theo dải) |
| Render xem trước 1800 px khi kéo thanh cường độ | 0.27 s |

## Chưa được kiểm chứng tự động

- Phát hiện khuôn mặt thật bằng YuNet trên ảnh chân dung (bộ test không có ảnh người; nhánh da-từ-khuôn-mặt được
  kiểm bằng bbox giả lập). Cần thử trên ảnh cưới thật của Loop.
- Đọc file RAW (không có file RAW mẫu trong bộ test; mã dùng rawpy giống Loop AI Culling).
- Chất lượng thẩm mỹ trên ảnh cưới thật – cần nhiếp ảnh gia đánh giá.


---

# Cập nhật: Loop AI Retouch GĐ1–4 – 2026-10-29 22:24 (+07)

- Lệnh: `LOOP_TEST_FACE=<chân dung> LOOP_TEST_BODY=<toàn thân> QT_QPA_PLATFORM=offscreen ~/.venvs/loop-ai-culling/bin/python -m pytest`
  (2 ảnh thật là ảnh áo dài của người dùng trên Desktop – chỉ đọc, không chép vào dự án)
- **Kết quả thực tế: 100/100 đạt, 0 lỗi, 0 bỏ qua – 31.0 s**
- Không đặt 2 biến môi trường trên thì 2 test ảnh thật được bỏ qua (SKIPPED), không bị tính là đạt.

| File test | Đạt | Lỗi | Bỏ qua |
|---|---|---|---|
| `tests/test_body.py` | 6 | 0 | 0 |
| `tests/test_edit_session.py` | 12 | 0 | 0 |
| `tests/test_engine.py` | 15 | 0 | 0 |
| `tests/test_face_ops.py` | 10 | 0 | 0 |
| `tests/test_image_io.py` | 7 | 0 | 0 |
| `tests/test_library.py` | 12 | 0 | 0 |
| `tests/test_light_color.py` | 22 | 0 | 0 |
| `tests/test_regions.py` | 3 | 0 | 0 |
| `tests/test_retouch_ui.py` | 2 | 0 | 0 |
| `tests/test_skin.py` | 9 | 0 | 0 |
| `tests/test_ui.py` | 2 | 0 | 0 |

Nội dung kiểm tra, số đo hiệu năng và danh sách lỗi đã sửa: xem `docs/RETOUCH_REPORT.md`.


---

# Cập nhật: Loop AI Retouch GĐ5 – 2026-10-29 22:53 (+07)

- Lệnh: `LOOP_TEST_LAMA=1 LOOP_TEST_FACE=<chân dung> LOOP_TEST_BODY=<toàn thân> QT_QPA_PLATFORM=offscreen ~/.venvs/loop-ai-culling/bin/python -m pytest`
  (LaMa thật chạy trên MPS; không đặt biến môi trường thì 3 test này được bỏ qua, không tính là đạt)
- **Kết quả thực tế: 110/110 đạt, 0 lỗi, 0 bỏ qua – 33.7 s**

| File test | Đạt | Lỗi | Bỏ qua |
|---|---|---|---|
| `tests/test_body.py` | 7 | 0 | 0 |
| `tests/test_cleanup.py` | 8 | 0 | 0 |
| `tests/test_edit_session.py` | 12 | 0 | 0 |
| `tests/test_engine.py` | 15 | 0 | 0 |
| `tests/test_face_ops.py` | 10 | 0 | 0 |
| `tests/test_image_io.py` | 7 | 0 | 0 |
| `tests/test_library.py` | 12 | 0 | 0 |
| `tests/test_light_color.py` | 22 | 0 | 0 |
| `tests/test_regions.py` | 3 | 0 | 0 |
| `tests/test_retouch_ui.py` | 3 | 0 | 0 |
| `tests/test_skin.py` | 9 | 0 | 0 |
| `tests/test_ui.py` | 2 | 0 | 0 |
