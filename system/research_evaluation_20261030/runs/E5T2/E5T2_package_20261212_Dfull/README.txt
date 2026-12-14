E5-T2: kết quả cuối cùng, mọi format D đều là Full Pods (12/12/2026, bản thay thế gói gửi trước)

Thay đổi so với gói trước
    Gói trước: ở chế độ gold, D lấy từ lần chạy cũ (không truyền graph cho bộ dựng Pods).
    Gói này: D ở cả 6 bộ (Qwen, Gemini flash-lite, Gemini flash x gold, retrieved) đều là Full Pods
    có graph context và graph links. Ba lần chạy gold mới: fullpods_gold_<model>.
    Ở gold, graph chỉ có link giữa các vùng gold ở 2/75 câu (E5T2_088, E5T2_090), nên Pods gold gần như
    trùng D cũ. Qwen: 74/75 câu trả lời giống hệt. Gemini có thay đổi do sinh không tất định ở temperature 0.
    Kiểm định chính (Qwen, gold) không đổi: D vs B 11/2, Holm .045 (nhãn grader); 10/1, Holm .023 (nhãn người).

final_results/  (BẢNG CUỐI CÙNG)
    E5T2_final_results.md: accuracy, paired tests, human agreement, token cost, subgroup.
    E5T2_final_accuracy_tokens.csv  (thay cho E5_summary.csv; cột D_source ghi file D Full Pods)
    E5T2_final_paired_tests.csv     (thay cho E5T2_tests.csv; McNemar chính xác, Holm trên D vs C và D vs B)
    E5T2_final_human_agreement.csv, E5T2_final_subgroups.csv, E5T2_final_results.json
    build_final_results.py tạo lại toàn bộ từ dữ liệu gốc.
    Nhãn: máy chấm (gemini-3.5-flash-lite) -> nhãn Claude (bộ đã chấm Claude) -> nhãn người chấm đã phân xử.

predictions/
    qwen_gold, qwen_retrieved, gemini_lite_gold, gemini_lite_retrieved, gemini_flash_gold, gemini_flash_retrieved
    Mỗi file 300 dòng = 75 câu x 4 format, đúng các câu trả lời dùng trong bảng final.
    Cột final_label = nhãn cuối cùng dùng để tính accuracy (tính lại từ file này ra đúng bảng final).
    Trường chính: question_id, config_id (E5-A..D), evidence_mode, model_id, question, gold_answer,
    final_answer, raw_answer, evidence_ids, citations, prompt_tokens, final_label.
    D_source_<bộ>.jsonl: file gốc của lần chạy Full Pods (chưa sửa), để đối chiếu.

blind_id_mapping.csv
    Mỗi dòng = một blind_id ứng với một (generator, format, câu hỏi) trong một đợt chấm mù.
    Cột: blind_id, grading_set, grader_group (human = người chấm, claude = AI chấm), question_id, format,
    format_config, format_name, generator, evidence_mode, used_in_final_table, answer.
    used_in_final_table = no: câu trả lời đã được chấm nhưng không nằm trong bảng final
    (câu trả lời D cũ trước khi chạy lại Full Pods). Một blind_id có nhiều dòng khi nhiều format cho
    cùng một câu trả lời.
    Đợt chấm: qwen_gold (Q..), qwen_retrieved, gemini_gold (G..), independent_grading (Gemini retrieved, C và D),
    fullpods_gold_grading (F01-F31: câu trả lời D Full Pods gold mới của Gemini).

fullpods_gold_grading/
    31 câu trả lời D Full Pods gold mới của Gemini chưa có nhãn người. An và reviewer2 chấm mù:
    khớp 26/31 (κ = .387), 5 câu lệch chốt theo An như các đợt trước.
    Chốt theo reviewer2 thì D giảm 2 câu (lite) và 1 câu (flash), kết luận không đổi.

bai_bao/
    HEP-RAG_main_2026-12-12_Dfull.pdf và HEP-RAG_overleaf_2026-12-12_Dfull.zip: bài báo đã cập nhật
    (đoạn renderer: gold cũng truyền graph; số Gemini gold; mô tả đợt chấm 31 câu, κ = .387). Số E5T2 khớp final_results.
