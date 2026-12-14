# Duyệt bộ câu hỏi E5-T2 (103 câu)

Mỗi người dùng **một file riêng** và làm **độc lập**, không xem file của người kia:
- người 1: `E5T2_review_annotator_1.xlsx`
- người 2: `E5T2_review_annotator_2.xlsx`

Với mỗi dòng, mở PDF trong thư mục `pdf/`. Cột `file` cho biết tên file, cột `page` là số trang của PDF gốc. Sau đó điền các cột tô vàng.

| Cột | Điền gì |
|---|---|
| `answer_correct` | **yes** nếu `answer` khớp đúng với giá trị in trên trang, kể cả đơn vị và dấu ± |
| `depends_on_structure` | **yes** nếu phải dùng đến cấu trúc ghi ở `structure_needed` mới trả lời đúng: nhãn nhóm dòng (ô gộp), tiêu đề cha, hoặc chú thích. **no** nếu chỉ đọc một dòng là đủ |
| `unambiguous` | **yes** nếu câu hỏi chỉ có một đáp án đúng |
| `stratum_correct` | **yes** nếu nhóm đúng: MC = ô gộp, MLH = tiêu đề nhiều tầng, FN = chú thích |
| `corrected_answer` | đáp án đúng, nếu đáp án đang sai |
| `corrected_stratum` | nhóm đúng, nếu nhóm đang sai |
| `note` | ghi chú tùy ý |

Một câu chỉ được giữ khi cả hai người đều trả lời yes cho cả 4 câu hỏi. Câu nào hai người bất đồng thì sẽ được phân xử, có ghi lý do.

Lưu ý:
- Câu hỏi do Gemini soạn từ ảnh trang, sau đó trợ lý AI đã sàng lọc và sửa lời ở một số câu. Hãy coi mọi câu là bản nháp cần kiểm tra.
- File không có nhận xét nào của AI. Đừng tìm hay dùng nhận xét của AI.
- Nhóm `heading_scope` (2 câu) không thuộc MC/MLH/FN. Nếu bạn thấy câu đó hợp với một nhóm nào thì ghi vào `corrected_stratum`.

## Cách dễ hơn: trang duyệt (khuyến nghị)
Mở `E5T2_review_page_annotator_1.html` (người 1) hoặc `_2.html` (người 2) bằng Chrome hoặc Edge, không cần internet.
- Mỗi câu hiện sẵn trang PDF, vùng bảng liên quan được **khoanh đỏ**. Bạn không cần tự tìm trong PDF.
- Bấm Đúng/Sai, Có/Không cho 4 câu hỏi. Dùng phím ← → để chuyển câu. Kết quả tự lưu trong trình duyệt.
- Câu nào phân vân, hãy ghi lý do vào ô Ghi chú.
- Làm xong, bấm **Xuất CSV** rồi gửi file CSV đó. File ghi lại thời điểm và số giây bạn dành cho từng câu.
- Không cần hiểu kỹ thuật robot hay cảm biến. Chỉ cần so chữ và số trên trang, và thử che tiêu đề hoặc chú thích xem có dễ đọc nhầm không.
