# E7 Dual-Grader Blind Review Report (**AI DRAFT — PENDING 2-HUMAN REVIEW & SIGN-OFF**)

> **IMPORTANT PROVENANCE NOTICE:** Grades below were produced independently by two blind AI graders (`Grader 1 = gemini-3.5-flash-lite`, `Grader 2 = Qwen2.5-VL-7B-Instruct-AWQ`, both blind to config/generator/each other) to accelerate review by two human technical reviewers. Do **not** report these as final human evaluation until the two human reviewers verify/override `E7_annotator_1_ai_draft.csv`, `E7_annotator_2_ai_draft.csv`, and `E7_adjudication_ai_draft.csv`.

- **Total blind items graded (E3 + E5 + E6):** `232`
- **Draft 1 vs Draft 2 disagreements flagged for human adjudication:** `100`
- **Inter-grader exact agreement (4-class):** `0.5776` | **Cohen's kappa (4-class):** `0.2844` | **Cohen's kappa (Correct vs Not):** `0.3478`

## Provisional Per-Configuration Metrics (Using Strict Provisional Adjudication)

| Config | n | Provisional Strict Acc (95% CI) | Provisional ALR (q-share) | Citation Faithfulness |
|---|---:|---:|---:|---:|
| E3_gemini35:B | 13 | 0.9231 [0.7692, 1.0000] | 0.0000 | 0.8519 (23/27) |
| E3_gemini35:F | 13 | 0.8462 [0.6154, 1.0000] | 0.0000 | 1.0000 (30/30) |
| E3_qwen7b:B | 50 | 0.3200 [0.2000, 0.4600] | 0.0800 | 0.5075 (34/67) |
| E3_qwen7b:F | 50 | 0.4000 [0.2600, 0.5400] | 0.0400 | 0.6477 (57/88) |
| E5_gold:E5-A | 8 | 0.3750 [0.0000, 0.7500] | 0.0000 | 0.6667 (4/6) |
| E5_gold:E5-B | 8 | 0.2500 [0.0000, 0.6250] | 0.1250 | 0.4286 (3/7) |
| E5_gold:E5-C | 8 | 0.2500 [0.0000, 0.6250] | 0.1250 | 0.3750 (3/8) |
| E5_gold:E5-D | 8 | 0.5000 [0.1250, 0.8750] | 0.0000 | 0.5000 (4/8) |
| E5_retrieved:E5-A | 5 | 0.6000 [0.2000, 1.0000] | 0.0000 | 1.0000 (4/4) |
| E5_retrieved:E5-B | 5 | 0.2000 [0.0000, 0.6000] | 0.0000 | 0.4000 (2/5) |
| E5_retrieved:E5-C | 5 | 0.6000 [0.2000, 1.0000] | 0.0000 | 0.5000 (3/6) |
| E5_retrieved:E5-D | 5 | 0.8000 [0.4000, 1.0000] | 0.0000 | 0.8333 (5/6) |
| G2 | 18 | 0.4444 [0.2222, 0.6667] | 0.0556 | 0.7895 (45/57) |
| G3 | 18 | 0.4444 [0.2222, 0.6667] | 0.0556 | 0.9429 (33/35) |
| G4 | 18 | 0.5556 [0.3333, 0.7778] | 0.0556 | 0.7179 (28/39) |

## Provisional Paired McNemar Tests (E3 F vs B)

- **E3_gemini35** (n=13 paired): F-only=1, B-only=2, exact McNemar **p = 1.0000**
- **E3_qwen7b** (n=50 paired): F-only=11, B-only=7, exact McNemar **p = 0.4807**
