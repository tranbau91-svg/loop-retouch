# Da mới (mô hình da) + làm đẹp da cũ
- neo: `loop_retouch/da_moi.py:ap`
- neo: `loop_retouch/da_moi_mh.py:du_doan`
- neo: `loop_retouch/lam_dep_da.py`
- neo: `loop_retouch/da_ai.py`
- neo: `loop_retouch/loop_retouch.py:_bo_da_cu,da_va_mau_mat_da_moi`
- lịch sử trước 30/11/2026: `git log` + docs/*.md (không chép lại)

## DAM-05 · 04/12/2026 14:27 · Đợt 1 kế hoạch: mô hình da học thẳng A->B (bộ EVOTO 24 ảnh, 132 mặt) – KHÔNG ĐẠT, không đưa vào Loop
- Vì sao: Loop không xoá mụn/sẹo như Evoto
- Ở đâu: scratchpad da2/: tao_du_lieu.py, da_evoto_mh.py, hoc.py, danh_gia.py (chưa vào loop_retouch)
- Đã thử: U-Net 4 tầng 1,5 triệu tham số, 5000 bước 52 phút GPU: lỗi kiểm 1,918 so với để nguyên A 2,008 (chỉ tốt hơn 4%). 4 ảnh kiểm (5 mặt): ΔE tông da so B: A 4,47 · Loop hiện tại 2,59 · mô hình mới 4,14 -> THẤT BẠI. Nghi: B lệch hình học với A (Evoto bóp mặt/da) nên đích B−A nhiễu, L1 học ra ~0; 132 mặt quá ít
- Chưa xong: chưa xong: kiểm độ khớp A/B từng mặt (bỏ cặp lệch), tách học tông (thấp tần) và xoá mụn (vá) riêng, cần thêm bộ A/B

## DAM-04 · 03/12/2026 15:49 · Cài gói 03/12, đo trước / sau
- Vì sao: yêu cầu người dùng
- Ở đâu: nang_cap_2026-12-03
- Đã thử: xem 1800px 4 ảnh: kéo thanh 2.8-5.5 s -> 0.7-1.5 s, xuất 6-19 s -> 4-9 s; 52/52
- Chưa xong: bộ nhớ chạy dài

## DAM-03 · 03/12/2026 · Mô hình da chạy GPU + bộ đệm; thanh da cũ sống lại sau khi học Evoto
- Vì sao: 1–7 s mỗi mặt; ~50 thanh chết
- Ở đâu: da_moi_mh._chay; loop_retouch._moc_evoto
- Đã thử / lưu ý: GPU lệch CPU 1e-5; ảnh chưa chỉnh chênh ≤ 2/255; 3 phiên cũ có thể đổi nhẹ

## DAM-02 · 01/12/2026 · Hết lỗi làm tròn Lab 8-bit, vai sáng mềm
- Vì sao: 48 % điểm ảnh đổi, cháy sáng
- Ở đâu: loi_chinh_anh._lab8, _vai_sang
- Đã thử / lưu ý: quét 972 phép thử

## DAM-01 · 30/11/2026 · Dựng lại mịn / mụn / nhăn bằng tách tầng tần số
- Vì sao: yếu hơn Evoto
- Ở đâu: lam_dep_da.py
- Đã thử / lưu ý: KHÔNG thử lại: ép phẳng D2 (da nhựa), NLM, giảm đều D1
