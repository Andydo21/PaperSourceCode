# E5-T2: kết quả cuối cùng (13/12/2026, bản đóng băng đã sửa)

75 câu hỏi phụ thuộc cấu trúc bảng, 4 format: A = Flat Text, B = Flat Header-path, C = Markdown + Breadcrumb, D = Hierarchical Evidence Pods (Full Pods).
Generator: Qwen2.5-VL-7B-Instruct-AWQ (chính), gemini-3.5-flash-lite và gemini-3.5-flash.

**Thay đổi so với bản 12/12**
- **Sửa OCR (đóng băng lại `frozen_20261213`).** Với bảng không dựng được lưới ô, bước trích xuất cũ để chữ của bảng rỗng (chữ OCR trang chỉ còn ở bản sao lưu). Vì vậy 9 bảng, là vùng gold của 10 câu, không thể tìm thấy hay đọc được. Nay bảng giữ chữ OCR trang và vẫn đánh dấu là chưa có lưới. Thêm link chú thích dạng `1)` / `(1)`.
- Bằng chứng gold đổi ở 10 câu, retrieved đổi ở 39 câu. Đã chạy lại 49 cặp (câu, chế độ) × 4 format × 3 model. D cũ (canonical) không chạy lại; D luôn là Full Pods.
- **Nhãn người.** An và reviewer2 chấm mù 257 câu trả lời mới (O001–O257): khớp 234/257, κ = .852. 23 câu lệch lấy nhãn của An, như các đợt trước.
- **Gold có link.** 10/75 câu có link giữa hai vùng gold (11 link). Bản 12/12 chỉ có 2 câu.

**Nhãn cuối (H):** nhãn máy chấm flash-lite → nhãn Claude (ở bộ đã chấm Claude) → nhãn người đã phân xử. Câu trả lời chạy lại có chữ giống hệt câu cũ thì giữ nhãn cũ.
**L:** chỉ dùng nhãn máy chấm flash-lite, là grader ghi trong protocol. Hàng L lấy từ `E5T2_ocrfix_auto_only.csv` (`paper_journal/probes/e5t2_ocrfix_auto_only.py`).

## 1. Accuracy (H) và token

| Bộ | A | B | C | D | Tokens A / B / C / D |
|---|---|---|---|---|---|
| Qwen Gold (chính) | .427 | .413 | .453 | **.547** | 695 / 879 / 816 / 899 |
| Qwen Retrieved | .320 | .307 | .360 | **.373** | 2283 / 3351 / 2702 / 4603 |
| Gemini Lite Gold | .760 | .733 | **.853** | .813 | 703 / 881 / 832 / 924 |
| Gemini Lite Retrieved | .520 | .507 | .640 | **.760** | 2345 / 3389 / 2797 / 4874 |
| Gemini Flash Gold | .893 | **.907** | **.907** | **.907** | 703 / 881 / 832 / 924 |
| Gemini Flash Retrieved | .627 | .560 | .733 | **.840** | 2345 / 3389 / 2797 / 4874 |

Trước khi sửa OCR, Qwen Gold là .373 / .360 / .427 / .480. Bảng cũ để ở `before_ocrfix_human/`.

## 2. Paired tests (McNemar chính xác; D đúng riêng / format kia đúng riêng)

| Bộ | D vs C, H | D vs B, H | D vs C, L | D vs B, L |
|---|---|---|---|---|
| **Qwen Gold (chính)** | 7/0, p = .016 (Holm .016) | 11/1, Holm **.013** | 7/1, p = .070 (Holm .070) | 12/2, Holm **.026** |
| Qwen Retrieved | 4/3, p = 1.0 | 10/5, p = .30 | 4/4, p = 1.0 | 10/5, p = .30 |
| Gemini Lite Gold | 0/3, p = .25 | 8/2, p = .11 | 0/4, p = .13 | 12/3, p = .035 |
| **Gemini Lite Retrieved** | **10/1, p = .012** | 22/3, p < .001 | 10/2, p = .039 | 21/4, p < .001 |
| Gemini Flash Gold | 2/2, p = 1.0 | 2/2, p = 1.0 | 8/2, p = .11 | 12/2, p = .013 |
| **Gemini Flash Retrieved** | **9/1, p = .021** | 21/0, p < .001 | 7/3, p = .34 | 19/1, p < .001 |

Holm ở Qwen Gold tính trên 2 kiểm định đã đăng ký trước (D vs C và D vs B). Holm ở Gemini retrieved tính trên 2 kiểm định D vs C: .023 cho cả hai.

**Đọc kết quả**
- **Kiểm định chính** (Qwen, gold, grader của protocol): D hơn B có ý nghĩa (Holm .026), D hơn C không có ý nghĩa (p = .070). Với nhãn người, D hơn C có ý nghĩa (p = .016). Paper vẫn giữ kết luận theo grader đã đăng ký, và ghi rõ chỗ khác này.
- **Gemini, gold:** D không hơn C. Lite thua 3 câu, trong đó 2 câu là lệch cột trên bảng chỉ có chữ OCR, không có lưới (014, 070), và 1 câu là lỗi sinh ký tự μ (096). Flash đạt .907 ở cả B, C và D.
- **Retrieved:** D hơn C có ý nghĩa với cả hai model Gemini. Qwen thì hoà. Phần lợi chủ yếu đến từ việc mở rộng bằng chứng; D tốn khoảng 1,7 lần token so với C.

## 3. Nhóm đăng ký trước "extraction failed" (10 câu, H)

| Bộ | n | A | B | C | D | D vs C |
|---|---|---|---|---|---|---|
| Qwen Gold | 10 | 4 | 4 | 2 | 5 | 3/0 |
| Gemini Lite Gold | 10 | 3 | 4 | 4 | 2 | 0/2 |
| Gemini Flash Gold | 10 | 7 | 6 | 6 | 8 | 2/0 |
| Qwen Retrieved | 10 | 5 | 6 | 4 | 3 | 0/1 |
| Gemini Lite Retrieved | 10 | 6 | 7 | 6 | 5 | 0/1 |
| Gemini Flash Retrieved | 10 | 8 | 8 | 8 | 8 | 0/0 |

Bản cũ: cả 10 câu sai ở mọi format vì bảng không có chữ. Trên 65 câu còn lại, Qwen Gold D vs C = 4/0, giống bản trước. Nguồn: `paper_journal/probes/e5t2_ocrfix_extraction_subgroup.py`.

## 4. Độ đồng thuận giữa người chấm

| Đợt chấm | Số mục | Tỉ lệ đồng ý | Cohen's κ | Tie-break (theo An) |
|---|---|---|---|---|
| Qwen Gold | 41 | .951 | .918 | 0 |
| Qwen Retrieved | 56 | 1.000 | 1.000 | 0 |
| Gemini Gold (lite + flash) | 118 | .881 | .635 | 14 |
| Gemini Gold, D Full Pods mới | 31 | .839 | .387 | 5 |
| Gemini Retrieved (C và D) | 65 | .877 | .806 | 7 |
| Relink D (12/12) | 17 | 1.000 | (không độc lập) | 0 |
| **OCR-fix, mọi format (13/12)** | **257** | **.911** | **.852** | **23** |

## 5. Nhóm câu hỏi

Xem `E5T2_final_subgroups.csv` (A/B/C/D theo MLH, FN, MC, heading scope; p theo nhóm chỉ mang tính khám phá).
- Qwen Gold, nhóm MLH: D vs C = 7/0.
- Nhóm FN (Gemini, retrieved): D vs C = 9/0 với cả hai model.

## File

`E5T2_final_accuracy_tokens.csv`, `E5T2_final_paired_tests.csv`, `E5T2_final_human_agreement.csv`, `E5T2_final_subgroups.csv`, `E5T2_final_results.json`, `E5T2_ocrfix_auto_only.csv`.
Chạy `python -I build_final_results.py` để tạo lại toàn bộ.
