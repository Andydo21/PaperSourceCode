# Đính chính người duyệt gold E5 (29/11/2026)

Theo xác nhận của tác giả (Đỗ Đăng An) ngày 29/11/2026:

- Người duyệt thứ hai của 60 câu gold E5 là **reviewer2**, không phải reviewer2-misnamed. reviewer2-misnamed đã được reviewer2 thay thế.
- File `E5_review_annotator_2_reviewer2-misnamed.csv` được giữ nguyên tên và nội dung để không sửa bản ghi gốc. Thực tế đây là phiếu của reviewer2.
- An và reviewer2 là hai người **cùng thiết kế pipeline**, và cùng duyệt. Vì vậy hai phiếu trùng nhau từng ô, kể cả ghi chú.
- Hệ quả: bước duyệt gold **không độc lập**, không có κ, và không có người duyệt ngoài nhóm thiết kế pipeline.
- Điểm chấm câu trả lời E5 (An và reviewer2 chấm mù độc lập, κ 0.665 / 0.860) không bị ảnh hưởng. Bước chấm này là việc riêng, tách khỏi bước duyệt gold.

`E5_questions.csv`: chỉ thêm đoạn đính chính vào cột `notes`, các cột khác giữ nguyên. Bản trước khi sửa: `E5_questions_before_reviewer_correction_20261129.csv`.
SHA-256: trước `028945033e00…`, sau `04fd03a3a52b…` (sửa lời văn lần 2 cùng ngày: "thiết kế pipeline").

> Đính chính 27/12/2026: xem `REVIEWER_CORRECTION_20261227.md`.
