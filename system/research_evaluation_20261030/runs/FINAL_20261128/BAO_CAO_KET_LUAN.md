# Báo cáo kết luận sau rà soát thực nghiệm (28/11/2026, cập nhật E7 đủ 232 câu 29/11/2026)

Tổng hợp số liệu: `final_verified_results.xlsx` (sheet Conclusions + từng bảng nguồn; mỗi sheet ghi file gốc). Bản CSV: `final_conclusions.csv`.
Không có số liệu nào được chỉnh để khớp với paper; các kết quả âm và không có ý nghĩa thống kê được giữ nguyên.

## 1. Dữ liệu đã xác minh

**Cách trình bày (chốt 29/11):** kết quả chính dùng nhãn của AI grader (Gemini, chấm mù). Nhãn người dùng để kiểm chứng AI grader và để báo Human Strict Accuracy theo yêu cầu của cô. Lý do: AI chấm được trên bộ đầy đủ (E6: 50 câu × 5 cấu hình) và khớp với người ở mức κ = 0.846 trên 232 câu. Trong E7, độ chính xác theo AI và theo người khác nhau tối đa 0.06 ở mọi cấu hình có n ≥ 13, và không làm đổi kết luận nào.
- AI grader, E3 Qwen F so với B (50 cặp): 0.460 so với 0.400; 10 câu chỉ F đúng, 7 câu chỉ B đúng; p = 0.63. Theo người: 0.460 so với 0.340, p = 0.26.
- AI grader, E6 (50 câu): G4 0.50, các cấu hình khác 0.40–0.48, p ≥ 0.22.

**E7 – chấm độc lập bởi người, đủ 232 câu** (`runs/E7/final232/E7_final_report.md`, nhãn từng câu: `E7_resolved_labels.csv`)
- 232 câu trả lời gom từ E3 (Qwen F/B 50+50, Gemini 13+13), E6 (G2/G3/G4, mỗi loại 18) và E5 (52). Người chấm không thấy cấu hình, generator hay nhãn AI.
- Đợt 1 (`E7/sample60/`): 60 câu, An và reviewer2 chấm độc lập, 11 câu bất đồng do hai người phân xử. κ = 0.725 (4 nhãn), 0.794 (correct / không).
- Đợt 2 (`E7/rest132/`): 132 câu còn lại của E3/E6, An và reviewer2 chấm độc lập. κ = 0.633 / 0.756 (n = 131). **31 câu bất đồng do Claude (AI) phân xử và chưa có người xác nhận** (`E7_rest132_adjudication.csv`, cột `adjudicator`). E7_120: reviewer2 để trống nhãn (lỗi trang chấm, đã sửa) và không liên lạc được, nên câu này dùng nhãn phân xử.
- Gộp cả 232 câu (n = 231, bỏ E7_120): κ = 0.649 (4 nhãn), 0.739 (correct / không). Ba file bàn giao: `E7_annotator_1_An_232.csv`, `E7_annotator_2_reviewer2_232.csv`, `E7_adjudication_232.csv`. 54 câu bất đồng: 11 do An và reviewer2 cùng phân xử, 12 (E5) do tác giả chốt, 31 do AI.
- 40 câu E5 còn lại lấy nhãn người từ đợt chấm E5. 12 câu E5 trùng với đợt 1 có nhãn khớp 12/12.
- Người so với LLM grader: κ = 0.846 (4 nhãn), 0.905 (correct / không), n = 232.
- E3 Qwen, đủ 50 cặp câu: F 0.460, B 0.340. 13 câu chỉ F đúng, 7 câu chỉ B đúng, McNemar p = 0.263. ALR F 0.14 so với B 0.34; CF F 0.62 so với B 0.38. Nếu thay nhãn AI phân xử bằng nhãn của An hoặc của reviewer2, p = 0.33 / 0.38, cùng chiều.
- E6 (18 cặp): G4 0.444, G3 0.389, G2 0.333. G4 so với G2 p = 0.75, so với G3 p = 1.0.
- Hạn chế:
  - ALR và CF dùng số đếm của người chấm 1.
  - Phần E5 không có CF, vì đợt chấm E5 chỉ đếm leaked.
  - Lúc phân xử đợt 1, nhãn bị trộn thêm yếu tố trích dẫn (E7_092, E7_229).
  - Trang chấm đợt 2 có lỗi phím mũi tên (đã sửa giữa chừng). Lỗi này có thể đã đổi nhãn câu kế tiếp, và không phát hiện được từ CSV.

**E5 – bộ dữ liệu và chấm điểm**
- Gold: An và reviewer2 (hai người cùng thiết kế pipeline) cùng duyệt 60 câu gold, gồm đáp án và đủ 6 trường tuple. Hai phiếu giống nhau từng ô vì hai người cùng thiết kế pipeline, nên lần duyệt 28/11 **không độc lập và không có κ**. Phiếu thứ hai mang tên reviewer2-misnamed là do ghi nhầm; reviewer2 đã thay reviewer2-misnamed (đính chính: `human_review_20261128/REVIEWER_CORRECTION_20261129.md`; đính chính tiếp ngày 27/12/2026: `human_review_20261128/REVIEWER_CORRECTION_20261227.md`). Đã sửa 20 đáp án (chủ yếu thêm đơn vị). Duyệt lại riêng (29/11): reviewer2 duyệt lại 60 câu trên bản nháp gốc, cùng tiêu chí trên trang duyệt (`reviewer2_rereview_20261129/returned/E5_gold_review_reviewer2_v6.csv`; so sánh: `E5_gold_An_vs_reviewer2.md`; các bản v1–v5 trước đó giữ lại làm lưu vết; v5 là gửi nhầm). Nhãn đáp án (correct / không): An 20 câu không correct, reviewer2 27, trùng 20, khớp 53/60, **κ = 0.76**. 7 câu lệch (E5_042–049) đều do reviewer2 chấm partial vì thiếu đơn vị ở những câu mà câu hỏi đã nêu đơn vị (ví dụ "reach (mm)", "in kg"), An chấm correct. Lỗi ở mức trường (theo câu): An 4 câu, reviewer2 7 câu, trùng 3, **κ = 0.50**; lệch ở E5_024 (An đánh sai unit `kg (73.9 lbs)`, reviewer2 để đúng); reviewer2 bắt thêm LaTeX thô `\pm` (E5_018, E5_047), `\leq` (E5_057) và đơn vị lặp ở E5_001. Nhãn cấu trúc (needs_*): reviewer2 để "không cần" cho cả 60 câu, An đánh 12 câu, nên không so được. Hạn chế: reviewer2 đã xem bản thống nhất hôm 28/11. Ở mức trường có 6 cờ sai trên 4 câu (E5_015, E5_023, E5_024, E5_030), đã ghi trong cột `notes`. Các cờ này không làm đổi điểm, vì điểm chấm (của người và của LLM) chỉ so với `reference_answer`.
- Chấm test: 97 câu trả lời khác nhau (bao toàn bộ 320 lượt). An và reviewer2 chấm mù độc lập: κ = 0.665 (4 nhãn), 0.860 (correct / không). Phân xử 14 câu. **Nhãn cuối của 14 câu này trùng với đề xuất viết sẵn của Claude** (`E5_test_adjudication_draft_CLAUDE_SUGGESTION.csv`); người phân xử đã xem đề xuất trước khi chốt.
- Nhãn người so với Gemini: κ = 0.900 (4 nhãn), 0.935 (correct / không).

## 2. Vì sao Full Pods chưa vượt baseline (E5)
- Kết quả có người chấm: evidence gold D 0.850, A/B/C 0.825; evidence retrieved D 0.900, A 0.875, B 0.825, C 0.900. D so với Markdown+breadcrumb (C): 1 thắng, 0 thua, 79 hòa; mọi so sánh có p ≥ 0.25.
- Nhóm nhiều tầng tiêu đề (n = 8, gold): header-path (B) 0.75 là tốt nhất, D 0.50 với ALR 0.50. Nhóm footnote: tất cả 1.00. Với retrieved, các cấu hình bằng nhau ở mọi nhóm.
- Nguyên nhân:
  1. Câu hỏi E5 là tra một ô, và breadcrumb đã chứa tên tài liệu cùng model, nên C có gần đủ thông tin như Pods.
  2. E5 render Pods không có graph, nên không có liên kết.
  3. Extractor không tạo cạnh "see page N".
  4. Ô gộp hiếm gặp, còn footnote nằm ở block riêng, không gắn vào bảng.
- Như vậy, ở phần render, Pods chỉ thêm metadata mà không thêm thông tin cần để trả lời.
- Câu hỏi không được chọn lại sau khi xem kết quả test.

## 3. Latency E6/E9 đã kiểm tra (`runs/E6_E9_LATENCY_REPORT.md`)
- E6, G4 ≈ 3116 ms: gần như toàn bộ là reranker (2708 / 2744 ms). Duyệt graph chỉ mất 2.3 ms. Tính end-to-end có sinh câu trả lời, G4 14,981 ms **nhanh hơn** G2 21,164 ms, vì prompt ngắn hơn 32%.
- E9: 188 là số **cặp** cần xác nhận. Mỗi lần chạy lạnh có 189 request HTTP, thời gian API 232 s. Con số 0.2 ms là thời gian tra cache. Đã sửa lỗi cache các lỗi API thành "no". Đã đo 5 lần chạy lạnh; log gốc được giữ nguyên.

## 4. Kết luận nào có bằng chứng

| Kết luận | Trạng thái |
|---|---|
| Graph expansion (G4) lấy đủ evidence tốt hơn retrieval thuần (G0): 9 thắng, 0 thua, p = 0.0039; cả 9 đều là câu nhiều nguồn | **Có bằng chứng** |
| G4 so với các cấu hình mở rộng khác (G1–G3) về evidence | Không có ý nghĩa thống kê |
| G4 cho câu trả lời đúng nhiều hơn (0.50 so với 0.40) | **Chưa đủ bằng chứng** (p ≥ 0.22) |
| Render Pods tốt hơn flat / header-path / Markdown+breadcrumb trên bảng mới (E5) | **Không có bằng chứng** (kết quả âm, giữ nguyên) |
| Pods giúp ở bảng nhiều tầng tiêu đề / ô gộp | Không có bằng chứng; xu hướng còn ngược lại |
| Pods (F) hơn flat (B) ở mức câu trả lời (E3, 50 cặp) | **Không có ý nghĩa thống kê**: theo AI 0.460 so với 0.400, p = 0.63; theo người 0.460 so với 0.340, p = 0.26. Xu hướng nghiêng về F, ALR của F thấp hơn (0.14 so với 0.34, theo người chấm) |
| G4 trả lời đúng hơn G2/G3 (E6, người chấm 18 cặp) | Không có bằng chứng (p ≥ 0.75) |
| LLM grader đủ tin cậy để thay người chấm | Có bằng chứng: κ 0.846 (E7, 232 câu), 0.900 (E5, 320 lượt) |
| G4 chậm vì duyệt graph | Sai, đã sửa: chậm vì reranker |

**Đề xuất cách viết trong paper:** đóng góp chính là Pods và graph **gom evidence nhiều nguồn tốt hơn** (có kiểm định). Riêng phần render, Pods ngang Markdown+breadcrumb. Lợi ích ở mức câu trả lời mới chỉ là xu hướng.

## 5. Sửa nhãn nguồn gốc (provenance) bị ghi sai
Một số file kết quả ghi là nhãn LLM hoặc gold đã được hai người kiểm chứng, nhưng không có bản ghi nào cho việc đó. Ngày 28/11 đã đổi các nhãn này (bản gốc lưu ở `runs/_label_fix_backup_20261128/`, log ở `label_fix_log.csv`, script `paper_journal/probes/fix_verified_labels.py`):

| Nhãn cũ | Nhãn mới | File |
|---|---|---|
| `blind_gemini_neon_verified_by_2_human_reviewers` | `blind_gemini_neon_llm_only_not_human_verified` | E5 dev/test, E6 (câu trả lời và summary) |
| `ai_drafted_source_audited_2human_verified` | `ai_drafted_source_audited_pre_human_review` | E5 test raw (gold tại thời điểm chạy) |
| `gemini_neon_audited_2human_verified` | `gemini_neon_audited_human_review_not_recorded` | E9 reference gold |

- Chỉ chuỗi nhãn được đổi; không có số liệu hay nhãn chấm nào thay đổi.
- Hệ quả: điểm câu trả lời E6 và kết quả E9 dựa trên nhãn và gold do LLM tạo. Độ tin cậy của LLM grader được kiểm chứng gián tiếp qua mẫu người chấm ở E7 và E5. Gold của E9 chưa có bản ghi người duyệt.
