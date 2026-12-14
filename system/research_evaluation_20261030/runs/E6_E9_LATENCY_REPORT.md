# E6/E9: kiểm tra cách đo độ trễ và khả năng tái lập (2026-11-28)

Báo cáo này gom lại các số đo của đợt audit 27–28/11 (FINDINGS_2026-11-27 §63 và addendum 1–3). Không chạy lại.
- Số liệu gốc E6: `E6_latency_audit_20261127/{cached,live}/E6_latency_raw.jsonl`, `E6_latency_summary.csv`.
- Số liệu gốc E9: `E9_latency_audit_20261127/E9_cold_runs_summary.csv`, `E9_latency_summary.csv` và các file `cold_runs*/`.

## 1. Hai con số bị hỏi và nguyên nhân

| Số đã báo cáo | Thực chất là gì | Kết luận |
|---|---|---|
| E6: G4 ≈ 3116 ms, G2 ≈ 180 ms | Chạy một lần. Thời gian của G4 gồm cả lời gọi HTTP tới reranker (chạy trên một service khác) và lần nạp model lạnh mất 25.7–37 s ở câu đầu tiên. G2 không gọi reranker. | Không so sánh được trực tiếp. Đo lại theo từng thành phần, 5 lần (mục 2). |
| E9: 188 confirmation call, ≈ 0.2 ms mỗi call | 188 là số **cặp** được kiểm tra, tính cả các cặp lấy từ cache, không phải số request HTTP. 0.2 ms là thời gian tra dictionary khi cache đã có sẵn. Ngoài ra có lỗi: 63/188 kết quả trong cache thực ra là lỗi API, bị ghi thành "no". | Đã sửa: không cache lỗi; đếm riêng `confirm_errors`; ghi lại số request HTTP, số cache hit, thời gian API và token. Đã đo lại 5 lần chạy lạnh (mục 3). |

Đơn vị: mọi cột `*_ms` là mili-giây, đo bằng `time.perf_counter()` bao quanh đúng bước được nêu tên, cho mỗi câu hỏi (E6) hoặc mỗi tài liệu (E9).

## 2. E6: thời gian expansion theo thành phần (50 câu × 5 lần, ms trên mỗi câu)

| Config | Reranker | total_expansion (mean / median / p95) | graph_traversal | serialization (trong expansion) | final_serialization | reranking | llm_confirmation |
|---|---|---|---|---|---|---|---|
| G2 | live | 126.4 / 74.2 / 465.4 | 6.3 | 120.1 | 6.1 | 0 | 0 |
| G4 | live | 2744.2 / 2331.7 / 5342.1 | 2.3 | 34.2 | 4.0 | 2707.8 | 0 |
| G2 | cached logits | 264.3 / 168.5 / 932.6 | 12.3 | – | – | 0 | 0 |
| G4 | cached logits | 76.7 / 46.0 / 223.8 | 4.4 | – | – | 0 | 0 |

- Gần như toàn bộ thời gian của G4 là do reranker: 2708/2744 ms. Duyệt đồ thị chỉ mất 2.3 ms.
- Khi đọc reranker logits từ cache, G4 (77 ms) còn nhanh hơn G2 (264 ms), vì G2 serialize nhiều nguồn hơn.
- `llm_confirmation_ms = 0` vì E6 không truyền confirmer. G4 trong E6 không bao giờ nhận các cạnh `REFERENCES_UNCERTAIN`; bước xác nhận bằng LLM chỉ được đo ở E9.
- Tái lập: các lựa chọn nguồn trùng với lần chạy gốc ở 50/50 câu, cả hai chế độ. Reranker live không làm thay đổi lựa chọn nào.
- Lỗi tìm thấy: khi thiếu `tokenizers`, hàm đếm token lặng lẽ chuyển sang ước lượng ký tự/4, làm lựa chọn của G2 khác ở 17/50 câu. Nay hàm in cảnh báo; các lần chạy chính xác dùng Python 3.10 với tokenizers 0.23.1.
- End-to-end có cả bước sinh câu trả lời (`E6_latency_e2e_20261128/`, 3 lần × 50 câu × 2 config, reranker live, Qwen2.5-VL-7B-AWQ trên vLLM ở Kaggle qua ngrok, gọi lần lượt, 0 lần sinh lỗi):

| Config | prompt tokens | output tokens | expansion (ms) | generation (ms, mean / median) | **end-to-end (ms, mean / median / p95)** | mean theo từng lần chạy (s) |
|---|---|---|---|---|---|---|
| G2 | 4271 | 299.7 | 169.6 | 20,987 / 22,424 | **21,164 / 22,709 / 35,585** | 21.2 / 21.1 / 21.2 |
| G4 | 2891 | 246.4 | 2,755.4 | 12,220 / 10,282 | **14,981 / 12,801 / 26,653** | 15.1 / 15.0 / 14.9 |

  - Bước sinh câu trả lời chiếm phần lớn thời gian. G4 chậm hơn G2 khoảng 2.6 s ở bước reranker, nhưng prompt ngắn hơn 32% nên tính end-to-end lại nhanh hơn khoảng 6.2 s mỗi câu.
  - Thời gian sinh đo trên GPU miễn phí của Kaggle qua ngrok (khoảng 16 s mỗi request ở phía server), không phải trên phần cứng dùng để triển khai. Chỉ nên so sánh tương đối giữa G2 và G4.

## 3. E9: bước nối reference (R2/R3), 5 lần chạy lạnh, tổng trên 8 tài liệu

| Thành phần | Mean (s) | SD (s) |
|---|---|---|
| linker nội bộ (R2) | 0.24 | 0.06 |
| embedding, runtime cục bộ (R2) | 21.9 | 5.3 |
| Gemini API, xác nhận LLM (R3) | 232.0 | 17.5 |
| chờ quota (giãn cách request + back-off 60 s khi bị 429) | 609.6 | – |
| **end-to-end R3** | **864.4** | 20.3 |
| end-to-end không tính chờ quota | 254.8 | – |

- Có 189 request HTTP mỗi lần chạy, cho 188 cặp không chắc chắn, 0 lỗi. Mỗi request: mean 1.24 s, median 1.17 s, P95 1.66 s, max 6.03 s (tổng 752 request).
- Mỗi lần chạy dùng 45,874 prompt token và khoảng 8.8K completion token.
- Kết quả: giữ lại 41 / 42 / 45 / 45 / 41 trên 188 cặp (mean 42.8, SD 1.8, tức loại 77.2%). Ở cả 5 lần, 10/10 cặp sai trên tài liệu gold đều bị loại. Dù đặt temperature 0, kết quả vẫn lệch 1–4 cặp giữa các lần chạy.
- Khi cache đã có sẵn (4 lần chạy ấm), toàn bộ bước xác nhận chỉ mất 0.3–0.4 ms. Đây chính là con số "0.2 ms" trước đây.

## 4. Những gì đã sửa trong code
- E9: không cache lỗi API; thêm `confirm_errors`, `api_requests`, `cache_hits`, `api_ms`, `throttle_ms`, token; đưa back-off 60 s vào `throttle_ms`.
- E6: thêm bộ đếm thời gian cho từng thành phần và tùy chọn `--latency-repeats`; cảnh báo khi đếm token phải dùng ước lượng thay thế.
- `main.tex`: các đoạn E6 và E9 đã ghi tách thời gian nội bộ / API / end-to-end.

## 5. Còn mở
- Yêu cầu E6/E9 của cô bị cắt khi dán, nên có thể còn mục chưa làm.
- E6 chưa có end-to-end gồm generation.
- E9 dùng câu hỏi lấy từ chính block chứa reference, nên phần đo tác động tới câu hỏi (+19.2 pp) mang tính vòng tròn. Kết quả này không đưa vào bài như một kết quả chính.
