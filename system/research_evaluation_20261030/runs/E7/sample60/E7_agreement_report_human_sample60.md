# E7: báo cáo agreement của người chấm (mẫu 60 câu), 2026-11-28

- **Mẫu:** 60/232 câu trả lời đã che danh, chia tầng theo arm × stratum, seed 20261128 (`SAMPLE_MANIFEST.json`, `paper_journal/probes/e7_sample60.py`). Người chấm không thấy nhãn AI, không biết câu trả lời thuộc arm nào và không xem phiếu của người kia.
- **Người chấm:** Đỗ Đăng An (`returned/E7_annotator_1_An.csv`) và reviewer2 (`returned/E7_annotator_2_reviewer2_as_received.csv`). Hai người chấm riêng, không có ghi chú nào trùng nhau.
- **Phân xử:** hai người bàn với nhau sau khi đã chấm xong (`returned/E7_sample60_adjudication.csv`, 11 câu).
- **Chuẩn hoá:** chỉ áp lên các cột đếm, nhãn giữ nguyên (`returned/*_normalization_log.json`). Các câu có unsupported > cited bị loại khỏi Citation Faithfulness.

## Agreement (nhãn gốc, trước khi phân xử)
| | Giá trị |
|---|---|
| Tỉ lệ khớp | 49/60 = 0.817 |
| Cohen κ (4 nhãn) | 0.725 |
| Cohen κ (correct vs còn lại) | 0.794 |
| Người (final) vs LLM grader (Gemini Neon) | khớp 0.850, κ 0.775 |

## Chỉ số (nhãn final; số đếm theo người chấm 1)
| Nhóm | n | Human accuracy [95% CI] | ALR | Citation faithfulness (số câu tính) |
|---|---|---|---|---|
| Tất cả | 60 | 0.417 [0.300, 0.533] | 0.200 | 0.796 (50) |
| F (Pods) | 16 | 0.563 [0.313, 0.813] | 0.125 | 0.871 (13) |
| B (flat) | 17 | 0.353 [0.118, 0.588] | 0.176 | 0.714 (14) |

Các arm còn lại (G2–G4, E5-A..D) chỉ có 1–5 câu mỗi arm; xem notebook `E7_sample60_analysis.ipynb`.

## Hạn chế
- Đây là mẫu 60 câu, không phải toàn bộ 232. Nhãn cho đủ 232 câu vẫn do LLM chấm, độ tin cậy được kiểm chứng trên mẫu này (κ người–LLM = 0.775).
- F và B chỉ có khoảng 16 câu mỗi arm, khoảng tin cậy chồng lên nhau, nên chỉ ghi nhận là xu hướng.
- Lúc phân xử, E7_092 và E7_229 bị hạ xuống partial vì lỗi trích dẫn. Như vậy nhãn đã trộn thêm yếu tố trích dẫn.
- ALR và CF chỉ dùng số đếm của người chấm 1. Số đếm của người chấm 2 chưa được đưa vào phân xử.
