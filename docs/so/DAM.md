# Da mới (mô hình da) + làm đẹp da cũ
- neo: `loop_retouch/da_moi.py:ap`
- neo: `loop_retouch/da_moi_mh.py:du_doan`
- neo: `loop_retouch/lam_dep_da.py`
- neo: `loop_retouch/da_ai.py`
- neo: `loop_retouch/loop_retouch.py:_bo_da_cu,da_va_mau_mat_da_moi`
- lịch sử trước 30/11/2026: `git log` + docs/*.md (không chép lại)

## DAM-03 · 03/12/2026 · [GÓI, CHƯA CÀI] Mô hình da chạy GPU + bộ đệm; thanh da cũ sống lại sau khi học Evoto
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
