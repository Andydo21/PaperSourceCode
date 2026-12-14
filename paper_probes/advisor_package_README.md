# Rà soát và sửa kết quả thực nghiệm E5, E6, E7, E9 (ngày 28/11/2026)

Gói này trả lời checklist "RÀ SOÁT VÀ FIX KẾT QUẢ THỰC NGHIỆM" của cô.

Việc rà soát log, đo lại và kiểm tra tự động do trợ lý AI (Claude) thực hiện; tác giả thứ nhất đã đọc và chấp nhận. Đây **không** phải là nhãn của người chấm. Trong quá trình rà soát, không trường `agreed` hay `human_verified` nào được tự động điền.

Các số liệu không được chỉnh để khớp với kết luận của paper. Kết quả âm và kết quả không có ý nghĩa thống kê vẫn được giữ nguyên.

## Tình trạng theo từng mục bàn giao

| # | Mục bàn giao | Tình trạng | File |
|---|---|---|---|
| 1 | Dữ liệu E7 đã xác minh | **Chưa có nhãn người.** Hai sheet người chấm vẫn trống. File "đã đồng thuận" trước đây thực chất là điểm do LLM chấm, với cột `agreed` bị tự điền; file này đã được đổi tên là `*NOT_HUMAN*`. Đã sửa lỗi lộ nhánh thí nghiệm qua mã evidence (nay che thành S1…Sn). | `reports/E7_PROVENANCE.md`, `E7_annotator_1.xlsx`, `E7_annotator_2.xlsx` |
| 1 | Dữ liệu E5 đã xác minh | **Mới kiểm tra tự động.** Không có giá trị nào sai. `condition` và `source_region` khớp 60/60 câu. Các cờ `human_verified` đã được đặt lại thành false vì không có bằng chứng người đã kiểm tra. | `reports/E5_AUDIT_REPORT.md`, `E5_annotator_1.xlsx`, `E5_annotator_2.xlsx` |
| 2 | Báo cáo vì sao Full Pods không vượt baseline (E5) | Xong. Xem các nguyên nhân bên dưới. | `reports/E5_AUDIT_REPORT.md`, sheet `E5_per_question` |
| 3 | Log và bảng latency E6/E9 | Xong. Mỗi cấu hình chạy 5 lượt, báo cáo mean/median/P95, tách riêng thời gian xử lý nội bộ, thời gian API và thời gian end-to-end. | `logs/E6_latency_audit_20261127/`, `logs/E9_latency_audit_20261127/` |
| 4 | File tổng hợp | `final_verified_results.xlsx`: mỗi số có kèm file nguồn và trạng thái. | `final_verified_results.xlsx`, `reports/final_verified_results.csv` |
| 5 | Báo cáo kết luận được hỗ trợ / chưa đủ bằng chứng | Xong. | `reports/CONCLUSIONS_supported_vs_not.md` |

## Kết quả chính

**E5: Full Pods (D) không vượt A, B, C trên 40 câu test.** Tất cả các so sánh đều có p ≥ 0,5; mỗi so sánh có tối đa 4 câu cho kết quả khác nhau. Trên nhóm bảng có ô gộp (merged) và tiêu đề nhiều tầng, với gold evidence, D thua B 0–2. Có bốn nguyên nhân:
1. **Hiệu ứng trần:** 33–36 trên 40 câu được trả lời giống nhau ở mọi định dạng.
2. **Không có cấu trúc để khai thác:** 22 trên 40 câu nằm trên những bảng mà lưới OCR khôi phục được không có thông tin tiêu đề hay ô gộp.
3. **Lưới OCR sai làm D đọc nhầm cột:** ở datasheet FANUC SR-6iA, lưới bị lệch nên D lấy giá trị ở cột kế bên.
4. **Nhóm `footnotes` gần như không kiểm tra chú thích:** chỉ tối đa 2 trên 10 câu thật sự cần đọc chú thích.

Ngoài ra, D tốn gấp 1,4 lần số token của A khi dùng gold evidence và gấp 2,1 lần khi dùng retrieved evidence. Không có chỉnh sửa nào được tinh chỉnh dựa trên tập test.

**E6: con số 3116 ms so với 180 ms trước đây không phải phép so sánh công bằng.** Con số đó chỉ đến từ một lượt chạy, và thời gian của G4 có cả HTTP gọi reranker lẫn thời gian nạp model.

Đã chạy lại 5 lượt, kết quả chọn evidence trùng hoàn toàn với bản gốc (50/50 câu). Thời gian trung bình mỗi câu:

| | G2 | G4 |
|---|---|---|
| Duyệt đồ thị | 2–12 ms | 2–12 ms |
| Xử lý nội bộ | 126 ms | 36 ms |
| API reranker (dịch vụ trên máy) | 0 ms | 2708 ms |

Lần gọi reranker đầu tiên mất 37 s vì phải nạp model.

**E9:**
- **"188 confirmation calls"** là số cặp được kiểm tra, không phải số request HTTP.
- **"0,2 ms"** là thời gian tra cache, không phải thời gian xác nhận bằng LLM.
- **Lỗi đã sửa:** trong lượt chạy cũ, 63 trên 188 lần xác nhận là lỗi API nhưng bị tính thành "loại bỏ".
- **Kết quả chạy lại:** 5 lượt cold, mỗi lượt 189 request, không có lỗi.
  - R3 giữ lại 41–45 trên 188 cặp, trung bình 42,8, tức loại bỏ **77,2%**. Con số cũ là 87,2%.
  - Trên 4 tài liệu có gold, R3 loại bỏ đúng 10/10 cặp sai ở cả 5 lượt.
  - Thời gian mỗi request: mean 1,24 s, median 1,17 s, P95 1,66 s.
- **Phân tách thời gian mỗi lượt** (8 tài liệu):

  | Thành phần | Thời gian |
  |---|---|
  | Xử lý nội bộ | 0,24 s |
  | API embedding | 21,9 s |
  | API Gemini | 232 s |
  | Chờ do giới hạn quota miễn phí | 609,6 s |
  | End-to-end | 864,4 s (254,8 s nếu bỏ thời gian chờ quota) |

## Việc còn lại: chấm bởi hai người
1. Mỗi người mở file của mình (`*_annotator_1.xlsx` hoặc `*_annotator_2.xlsx`) và điền vào các cột tô vàng. Hai người làm độc lập, không xem file của nhau.
2. **E7** có 232 câu trả lời đã được làm mù: không có nhãn của AI, không có mã evidence lộ nhánh thí nghiệm. Mỗi câu chọn `label` là một trong `correct`, `partial`, `wrong`, `no_answer`, rồi điền các cột leak và citation.
3. **E5** có 60 câu hỏi. Mỗi người đối chiếu với file PDF gốc (cột `page`, `region_bbox`), điền yes/no cho từng trường và ghi chỗ cần sửa vào cột `correction`.
4. Sau khi cả hai nộp lại file, chạy `e7_human_eval adjudicate` và `score` để có Human Accuracy, ALR, Citation Faithfulness và Cohen's κ. Riêng E5, hai người phân xử những câu bất đồng.
5. Gold của E9 (110 mention) cũng cần hai người xác minh.

`paper_main_after_audit.pdf` là bản paper đã sửa theo kết quả rà soát. Các claim về đánh giá của người đã được gỡ, và mọi số liệu đã được thay bằng số đo lại.
