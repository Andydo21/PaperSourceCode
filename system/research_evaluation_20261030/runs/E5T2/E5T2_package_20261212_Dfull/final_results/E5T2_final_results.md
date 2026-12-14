# E5-T2: kết quả cuối cùng (12/12/2026)

75 câu hỏi phụ thuộc cấu trúc bảng, 4 format: A = Flat Text, B = Flat Header-path, C = Markdown + Breadcrumb, D = Hierarchical Evidence Pods.
Generator: Qwen2.5-VL-7B-Instruct-AWQ (chính), gemini-3.5-flash-lite và gemini-3.5-flash.

**Nguồn của D (cột `D_source` trong `E5T2_final_accuracy_tokens.csv`)**
**Cả 6 hàng, D đều là Full Pods** (`answer_source_pods` + graph context, có graph links).
- **Retrieved:** D có mở rộng 1 bước trong graph và graph links (`corrected_qwen`, `fullpods_gemini-*`). A/B/C chỉ nhận các seed (`corrected_qwen`, `seedbase_gemini-*`).
- **Gold:** D lấy từ lần chạy Full Pods riêng cho gold (`fullpods_gold_<model>`), cùng vùng gold với A/B/C. Graph chỉ có link trên vùng gold ở 2/75 câu (E5T2_088, E5T2_090), nên phần bằng chứng gần như trùng với D cũ (73/75 câu giống hệt prompt).

**Nhãn.** Gốc là nhãn máy chấm (gemini-3.5-flash-lite). Bộ nào đã được Claude chấm thì thay bằng nhãn Claude. Câu trả lời nào đã được người chấm (An và reviewer2, đã phân xử) thì thay bằng nhãn người chấm.
Câu trả lời D mới của lần chạy Full Pods gold (31 câu Gemini chưa có nhãn người, Qwen 0 câu vì 74/75 câu trả lời giống hệt câu cũ) được An và reviewer2 chấm mù (`fullpods_gold_grading_20261212`), khớp 26/31 (κ = .387); 5 câu lệch chốt theo An như các đợt trước. Nếu chốt theo reviewer2 thì D giảm 2 câu (lite) và 1 câu (flash), kết luận không đổi. Accuracy là strict accuracy: chỉ nhãn `correct` được tính là đúng.

## 1. Accuracy và token cost

| Bộ | A | B | C | D | Tokens A / B / C / D |
|---|---|---|---|---|---|
| Qwen Gold | .373 | .360 | .427 | **.480** | 662 / 845 / 775 / 844 |
| Qwen Retrieved | .253 | .240 | .307 | **.320** | 2251 / 3331 / 2674 / 4230 |
| Gemini Lite Gold | .693 | .653 | **.773** | .760 | 668 / 846 / 790 / 865 |
| Gemini Lite Retrieved | .440 | .427 | .573 | **.680** | 2313 / 3368 / 2769 / 4462 |
| Gemini Flash Gold | .773 | **.800** | **.800** | .773 | 668 / 846 / 790 / 865 |
| Gemini Flash Retrieved | .520 | .413 | .600 | **.693** | 2313 / 3368 / 2769 / 4462 |

Khoảng tin cậy 95% (Wilson) có trong CSV. Token là số token prompt trung bình.

## 2. Paired tests (McNemar chính xác)

Mỗi ô ghi: số câu D đúng riêng / số câu format kia đúng riêng, p. Holm hiệu chỉnh trên 2 kiểm định D vs C và D vs B. Kiểm định chính theo PROTOCOL là Qwen, gold.

| Bộ | D vs C | D vs B (Holm) | D vs A |
|---|---|---|---|
| **Qwen Gold (chính)** | 4/0, p = .125 | 10/1, **Holm .023** | 8/0, p = .008 |
| Qwen Retrieved | 3/2, p = 1.0 | 10/4, Holm .359 | 6/1, p = .125 |
| Gemini Lite Gold | 0/1, p = 1.0 | 8/0, **Holm .016** | 6/1, p = .125 |
| **Gemini Lite Retrieved** | **9/1, p = .022** | 21/2, **Holm < .001** | 19/1, p < .001 |
| Gemini Flash Gold | 0/2, p = .5 | 0/2, Holm 1.0 | 3/3, p = 1.0 |
| **Gemini Flash Retrieved** | **7/0, p = .016** | 21/0, **Holm < .001** | 15/2, p = .002 |

**Đọc kết quả**
- **Retrieved:** Full Pods hơn C có ý nghĩa thống kê với cả hai mô hình Gemini (+10,7 và +9,3 điểm phần trăm). Với Qwen 7B thì hoà (3/2). Phần thắng đến từ phần mở rộng bằng chứng mà Pods mang vào: D tốn khoảng 1,6 lần token so với C.
- **Gold:** D hơn B có ý nghĩa với Qwen (kiểm định chính) và với flash-lite. D vs C không có ý nghĩa ở mọi mô hình; với Gemini, D thua C 1–2 câu, không câu nào D thắng C.
  - flash-lite thua 1 câu (E5T2_096): lỗi sinh văn bản, D chọn đúng ô nhưng đến ký tự μ thì sinh chuỗi mã unicode lặp cho đến hết giới hạn token.
  - flash thua 2 câu: E5T2_027 (kể thêm model E3Z-B66 không được hỏi) và E5T2_040 (bỏ sót chú thích *1).
  - Với gold, vùng bằng chứng đã đúng sẵn và graph gần như không có link (2/75), nên Pods không có gì thêm để mang vào: kết quả này đúng như kỳ vọng, không phải Pods hỏng.

## 3. Độ đồng thuận giữa người chấm

| Đợt chấm | Số mục | Tỉ lệ đồng ý | Cohen's κ | Tie-break |
|---|---|---|---|---|
| Qwen Gold | 41 | .951 | .918 | 0 |
| Qwen Retrieved | 56 | 1.000 | 1.000 | 0 |
| Gemini Gold (lite + flash) | 118 | .881 | .635 | 14 (theo An) |
| Gemini Gold, D Full Pods mới | 31 | .839 | .387 | 5 (theo An) |
| Gemini Retrieved (lite + flash, C và D) | 65 | .877 | .806 | 7 (theo An) |

- κ tính trên bản chấm của An **trước** khi An tự sửa các nhãn bấm nhầm. Nhãn cuối vẫn dùng bản đã sửa.
- Mỗi đợt chấm Gemini gồm câu trả lời của cả lite và flash, nên trong CSV hai hàng lite và flash của cùng một đợt có cùng κ.
- Gemini Retrieved: người chấm chỉ chấm C và D. A và B dùng nhãn máy chấm.

## 4. Phân tích theo nhóm câu hỏi (accuracy A / B / C / D)

| Nhóm (n) | Qwen Gold | Qwen Retr. | Lite Gold | Lite Retr. | Flash Gold | Flash Retr. |
|---|---|---|---|---|---|---|
| MLH (32) | .44/.38/.44/**.56** | .28/.31/.31/.34 | .66/.59/.72/.72 | .56/.50/.66/.69 | .72/.72/.72/.72 | .59/.44/.69/.69 |
| FN (24) | .17/.17/.17/.17 | .08/.04/.08/.08 | .71/.63/.79/.75 | .25/.25/.29/**.58** | .79/.88/.88/.83 | .42/.38/.38/**.67** |
| MC (14) | .50/.50/.71/.71 | .50/.36/.50/.43 | .79/.71/.79/.79 | .64/.71/.79/.71 | .79/.79/.79/.71 | .71/.57/.64/.64 |
| Heading scope (5) | .60/.80/.80/.80 | .20/.40/.80/1.0 | .60/1.0/1.0/1.0 | .00/.00/.80/1.0 | 1.0/1.0/1.0/1.0 | .00/.00/1.0/1.0 |

- Nhóm FN, chế độ retrieved: D hơn C 7/0 (p = .016) với **cả hai** mô hình Gemini. Đây là chỗ Pods tạo khác biệt rõ nhất, vì chú thích được kéo vào qua graph links.
- Nhóm MLH, Qwen Gold: D hơn C 4/0 (p = .125).
- p-value theo nhóm chỉ mang tính khám phá, không hiệu chỉnh. Chi tiết trong `E5T2_final_subgroups.csv`.

## File

`E5T2_final_accuracy_tokens.csv`, `E5T2_final_paired_tests.csv`, `E5T2_final_human_agreement.csv`, `E5T2_final_subgroups.csv`, `E5T2_final_results.json`. Script `build_final_results.py` tạo lại toàn bộ (`python -I build_final_results.py`).
