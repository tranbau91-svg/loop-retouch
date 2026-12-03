# Phương án: Da mới cho Loop Retouch, học theo thẻ Chân dung (da) của Evoto

Lập ngày 02/12/2026. Gộp 3 yêu cầu:
1. Học thẻ Chân dung → Da của Evoto.
2. Dùng mô-đun AI cho máy tự chạy.
3. Da hiện tại của Loop lỗi nhiều: tận dụng gì, làm mới gì.

## Nguyên tắc

- **Không lấy mô-đun của Evoto.** Cấu hình và mô hình của Evoto đã mã hoá (gói `pixcook` khoảng 1,5 GB), là tài sản của Evoto. Chỉ dùng **mô hình mã nguồn mở có giấy phép dùng thương mại**.
- **Evoto là "thầy"**: Loop học **mức độ và hướng chỉnh** từ ảnh kết quả của Evoto, rồi tự làm ở độ phân giải đầy đủ.
- **Một đường da duy nhất, chia lớp.** Mỗi lớp có một thanh riêng, không giẫm lên phần học màu.
- Bản da cũ **giữ nguyên để so sánh** cho đến khi anh duyệt bản mới bằng mắt.
- Không đụng Loop hay Evoto khi lượt học màu đang chạy.

## Giai đoạn 0. Chuẩn bị (làm ngay, không ảnh hưởng máy đang chạy)

| Việc | Ai làm |
|---|---|
| Gửi 5–10 ảnh lỗi da điển hình của Loop hiện tại (loang, bệt, mất vân, lệch màu, viền, cổ/hàm…) | Anh |
| Ghi các thanh Da trong Evoto anh hay bật và mức thường dùng (chụp màn hình thẻ Da là đủ) | Anh |
| Chọn khoảng 10 ảnh thử đa dạng: nữ / nam, cận / xa, nhiều người, da mụn, nắng gắt / trong nhà | Anh chọn, hoặc tôi đề xuất từ bộ đang làm |
| Tìm mô hình mở cho từng việc và **kiểm tra giấy phép** (chỉ tìm hiểu, chưa tải) | Tôi |

## Giai đoạn 1. Sau khi lượt học màu chạy xong

1. Mở lại Loop để nạp các bản sửa (chống sập, lỗi cổ/hàm, lỗi NaN), làm lại ảnh lỗi P1410208.
2. Tải và chạy thử các mô hình đã chọn (máy 16 GB, khi đó RAM đã rảnh).

## Giai đoạn 2. Bản đồ tác dụng các thanh Da của Evoto

- Trên 5–10 ảnh: lần lượt bật **từng thanh** (0 → mức anh hay dùng) rồi chụp trước/sau.
- Đo xem thanh đó đổi gì: màu da, độ sáng, mảng loang, mụn, vân da, bóng dầu, và vùng nào trên mặt.
- **Kết quả:** bảng "thanh Evoto → lớp tương ứng của Loop", kèm ảnh minh hoạ để anh xem.

## Giai đoạn 3. Dựng đường da mới (tệp mới `da_moi.py`)

| Lớp | Làm gì | Nguồn |
|---|---|---|
| 1. Mặt nạ da | Da mặt, cổ, thân từ **phân vùng mặt 19 lớp** + mặt nạ từng người; trừ mắt, mày, môi, tóc; mép chuyển mượt; chỉ áp cho mặt nhận chắc chắn | Có sẵn (`mat_na_ai.py`) |
| 2. Đều màu da | Chỉ sửa tầng tần số thấp (loang, đỏ, thâm). **Không** đổi màu da chung (việc của học màu) | Viết mới |
| 3. Mụn / đốm | Tìm vết, vá; bảo vệ nốt ruồi, mép mắt môi | Linh kiện cũ + mô hình vá ảnh mở (ví dụ LaMa, nếu giấy phép phù hợp) |
| 4. Mịn da, giữ vân | Tách tần số: mịn tầng giữa, giữ tầng vân | Linh kiện cũ, viết gọn lại |
| 5. Bóng dầu | Nén điểm quá sáng trên da | Viết mới |

**Giữ lại từ Loop cũ:** nhận mặt và điểm mốc (có khoá chống sập), phân vùng 19 lớp, các hàm tách tần số / tìm mụn / vá, bộ đo trong `hoc_da_anh.py` (dùng để chấm điểm), toàn bộ phần học màu.

**Bỏ dần:** ba bản làm mịn chồng nhau (`lam_dep`, `lam_dep_evoto`, `lam_dep_evoto2`), đường kéo màu da theo nhóm người trong `da_ai.py`, cách dò lưới thanh trong `hoc_da_anh.py`. Chỉ bỏ sau khi bản mới được duyệt.

## Giai đoạn 4. Học da theo từng ảnh từ Evoto

- Khung "chỉ màu" của mỗi ảnh **đã có sẵn** từ lượt học màu (`CAI SAN/_hoc_anh/ev_<khoá>.evoto.jpg`).
- Anh bật Chân dung (Da) trong Evoto, Loop chạy **một lượt chụp thứ hai** (cùng cách chờ dấu hiệu ⓘ 2048). Không phải bật tắt Chân dung trên từng ảnh.
- Lấy hiệu giữa khung có da và khung chỉ màu, Loop học **thông số từng lớp** cho ảnh đó, lưu cạnh màu đã học, rồi áp ngay.
- Gắn vào nút **⚡ Trọn gói** thành giai đoạn 3: làm mới phong cách AI → học màu → học da. Có lưu tiến độ và chạy tiếp được như hiện tại.
- **Đã làm (03/12), khác kế hoạch trên:** gộp thành một nút **▶ Học từ Evoto** và chỉ chụp MỘT lượt, Evoto bật đủ (màu + chân dung): làm mới phong cách AI → chụp → Loop gỡ bóp hình khỏi khung rồi học màu + Da mới → học chân dung → quay lại ảnh chưa xong, còn hỏng thì mượn màu ảnh kế bên. Không cần lượt chụp thứ hai: thử 7 ảnh, màu học từ khung đủ hiệu ứng (đã gỡ bóp hình) gần bằng màu học từ khung chỉ màu.
- **Thêm cách chờ thứ hai (03/12): "Theo dải ảnh Evoto – học song song".** Thẻ Học từ Evoto có ô chọn "Cách biết Evoto đã làm xong một ảnh"; cách cũ giữ nguyên và vẫn là mặc định. Cách mới không bấm vòng 🔄 ở thẻ phong cách (vd. Trung Tính). Anh tự áp / Đồng bộ phong cách cho các ảnh trong Evoto. Evoto làm nền, ảnh chưa xong có ô tối + vòng ở giữa trên dải ảnh. Loop chụp ảnh nào ô đã sáng **và** dòng trạng thái là ⓘ 2048 vàng (ô sáng ở 2 lần chụp liền nhau, khung không đổi). Ô còn tối thì: phía sau có ô đã sáng (Evoto làm không theo thứ tự) → làm ảnh sau trước, quay lại sau; không có → chờ ngay tại ảnh đó, Loop bám sát sau Evoto. Cả dải ảnh đứng yên 3 phút → bỏ qua ảnh đó; 3 ảnh liền như vậy → tạm dừng, lưu tiến độ. Không đọc được dải ảnh thì ảnh đó theo cách cũ (chỉ 2048). Mã: `lay_mau_evoto.cho_san_sang_dai`, `o_dai_anh` (vị trí ô qua Trợ năng: AXList ở đáy cửa sổ, ô ~120×116 điểm), `o_dang_cho`, `o_dang_chon` (ô có viền vàng). Nhận ô chờ = ảnh nhỏ bị phủ tối (p98 < 165) + vòng xám mảnh bán kính ~6 điểm có viền tối hai bên (điểm vòng ≥ 0,7). Thử 03/12: 12/12 ô chờ thật đều nhận ra (điểm vòng 0,81–1,00, p98 89–113), cả ô chờ trong ảnh anh gửi; 500 ảnh nhỏ thật + 12 ô sáng thật không nhầm ô nào (điểm vòng cao nhất 0,75). Mô phỏng một lượt 24 ảnh với Evoto giả (2 s/ảnh, 2 ảnh xong sẵn, 1 ảnh kẹt): 23 ảnh chụp, không ảnh nào chụp trước khi Evoto xong, chụp sau Evoto 1–3 s; ảnh kẹt bị bỏ qua, ghi lỗi.
- **Sửa lỗi (03/12): đốm loang trên da sau khi học chân dung.** Nguyên nhân: bản đồ sáng tối học từ Evoto có lỗ (= 0) ở chỗ bỏ dữ liệu lúc học (logo, dòng quang học kém), có ở 702/709 ảnh. Lỗ nằm giữa vùng được làm sáng mạnh nên hiện thành đốm sẫm, đường nứt mảnh, vòng nâu trên tóc. Đã thêm bước vá (`chan_dung_hoc.va_lo`): lấp lỗ theo ô cùng màu ảnh, rồi làm mềm mép giả quanh lỗ. Bước vá chạy **lúc áp**, nên dữ liệu đã học không phải học lại; học mới thì vá trước khi lưu. Tờ so sánh: `loop_retouch/mau_da/va_lo_truoc_sau.jpg`.
- **Sửa lỗi (03/12): khung chữ nhật mép sắc ở đáy ảnh.** Lúc học, Loop bỏ dải dòng trạng thái góc dưới trái bản xem trước Evoto (3,5 % đáy × 60 % trái), nên bản đồ sáng tối ở đó bằng 0. Dải này chạm mép ảnh nên bước vá lỗ coi là nền và bỏ qua. 660/709 bản đồ có người chạm dải, nên váy / áo ở đáy ảnh hiện một khung chữ nhật màu khác (rõ nhất ở áo dài đỏ). Đã sửa (`chan_dung_hoc._dai_duoi` + bước lấp dải trong `va_lo`): các ô 0 trong dải được lấp dần từ phần có dữ liệu phía trên / bên phải, theo ô cùng màu ảnh. Nền vẫn giữ 0. Cũng chạy lúc áp, không phải học lại.
- **Tự bỏ bản đồ hỏng nặng (03/12).** Có ảnh mà bản đồ sáng tối học được thành các mảng rời mép sắc, thường ở vùng trơn: váy trắng nắng gắt, vest đen, áo dài xanh đậm, tóc đen. Ví dụ: mảng nâu trên vest đen (P1442030), đốm đen giữa vest (P1442028), đốm xanh giữa áo dài (P1422040). Vá không cứu được. Độ chắp vá (`chan_dung_hoc.diem_chap_va`) = tổng chiều dài các mép sáng tối sắc (bậc ≥ 3 L) cắt qua chỗ ảnh trơn, chỉ tính mép dài ≥ 2 % cạnh. Từ ngưỡng `CHAP_VA_BO` = 2,0 thì bỏ lớp sáng tối của ảnh đó, giữ bóp hình; ô "✓" ở thanh trạng thái ghi rõ lý do. Ngưỡng chọn bằng cách soi tận mắt 24 ảnh (có / tắt bản đồ): ảnh lành ≤ 1,7, ảnh loang rõ ≥ 2,08. Điểm được **chấm sẵn** cho từng bản đồ: học mới thì chấm lúc học (khoá `chap_va` trong tệp .npz); 709 bản đồ học trước đó có chỉ mục `CAI SAN/_hoc_anh/_chap_va.json` (khớp đúng bản đồ qua mã băm). Nhờ vậy Loop biết trước khi dựng: ảnh bị bỏ lớp sáng tối thì Da mới vẫn lo tông da (khi có lớp sáng tối, Da mới tắt phần tông da), nên ảnh ra giống hệt khi kéo thanh về 0, và quyết định không đổi theo cỡ dựng. 10 ảnh bị bỏ: `docs/DS_BO_SANG_TOI_CHAN_DUNG.md`. So sánh trước / sau: `loop_retouch/mau_da/dai_day_va_bo_sang_toi.jpg`.

## Giai đoạn 5. Duyệt và áp cả dự án

1. Tờ so sánh 10 ảnh thử: **Loop da cũ | Loop da mới | Evoto**, kèm phóng to vùng da 100%.
2. Anh duyệt bằng mắt, tôi chỉnh theo nhận xét (có thể vài vòng).
3. Đạt thì chạy cả dự án, rồi gỡ mã da cũ.

## Giới hạn và rủi ro

- Bản xem trước của Evoto chỉ 2048 px, nên **vân da chi tiết không chép y từng điểm được**. Màu và độ đều da sẽ sát Evoto, còn độ mịn và vân da chỉ gần giống, cần duyệt mắt.
- Lượt chụp da thêm khoảng 3–4 giây mỗi ảnh. Phần học da dự kiến nhanh hơn học màu.
- Hai lượt chụp có thể lệch khung hoặc zoom; đã có bước căn khớp (`video_mau.can_khop`), sẽ kiểm tra lại.
- Máy 16 GB: các mô hình chạy **lần lượt** (có khoá), không chạy song song.
- Nếu Evoto đổi giao diện thì phải chỉnh lại phần tự lướt.

## Các điểm anh cần quyết định

1. Đồng ý hướng làm lại da theo phương án này.
2. Danh sách thanh Da Evoto cần học (Giai đoạn 0).
3. Duyệt bộ 10 ảnh thử và tờ so sánh (Giai đoạn 5).

## Cập nhật 02/12/2026 – đã làm Giai đoạn 0

**Thẻ Chân dung của Evoto**: đã đọc qua Trợ năng (chỉ đọc), lưu ở `docs/evoto_the_da_02-12.json`. Các thanh da đang bật:
- Xoá tàn nhang và mụn 100 (tàn nhang 100, mụn 100); xoá quầng thâm 70
- Làm mịn da Dodge & Burn 18 (ngũ quan 65, đường nét 65); làm mịn da có kết cấu 61; da mịn ẩm 30 (mặt), 30 (thân)
- Kết cấu da: độ bóng 20, kết cấu vân 55, độ nét 5
- Màu da: đồng bộ nhiều người 20, đồng nhất màu da mặt 39, đồng nhất màu da thân 34, đều màu da thân 50, hồng hào 5
- Ngoài da: xoá nọng cằm 73 (cường độ 90, bóng 80), xoá nếp nhăn cổ 46, xoá đường rạn da 100

**Đường da hiện tại của Loop** chồng 5 tầng: `da_va_mau_mat` (lam_dep_evoto2 / lam_dep) → bọc `da_ai.ap_da` (kéo màu da) → bọc `giu_khoi` → `giu_chi_tiet` → `chan_dung_evoto.sang_loop` (đổi số Evoto sang thanh Loop) + bản đồ vùng. Đây là lý do lỗi giẫm nhau.

**Mô hình mở**:
- Vá ảnh LaMa (big-lama): mã và trọng số Apache-2.0; OpenCV có sẵn bản chạy bằng `cv2.dnn` (không thêm thư viện). Lưu ý: dữ liệu huấn luyện Places có điều khoản riêng, cần xem kỹ nếu bán phần mềm.
- ABPN (Alibaba, CVPR 2022): làm đẹp da toàn phần, có trên ModelScope, **chưa xác nhận được giấy phép**, chưa dùng.
- Tìm mụn: chưa có mô hình mở dùng thương mại tốt → dùng thuật toán (đã có `tim_mun`) và học ngưỡng từ Evoto.

**Cách học không đổi thanh Evoto**: mỗi mục trong Evoto có biểu tượng con mắt, nhấn giữ thì ẩn tạm điều chỉnh của mục đó. Chụp lúc giữ và lúc thả trên cùng ảnh sẽ ra tác dụng riêng từng mục (khuyết điểm, da mặt, kết cấu, màu da), không cần sửa số nào.
