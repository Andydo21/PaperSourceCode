# E9 Live Baseline Comparison & Query-Level Impact (8 Independent MMLongBench-Doc Documents)

- **Documents:** `MMLB-01, MMLB-05, MMLB-08, MMLB-09, MMLB-11, MMLB-12, MMLB-14, MMLB-16` (completely independent of DENSO)
- **Git commit:** `4c59c36` | **R3 confirmer:** `gemini-3.5-flash-lite` (temperature 0, `REFERENCES_UNCERTAIN` only)
- **Important:** Prediction counts & query-level retrieval impact below are exact live measurements. Full Mention Detection P/R and Target Linking Accuracy require completing human gold annotation in `E9_annotation_workbench.csv` -> `E9_reference_gold.jsonl` (including missed mentions & `no_target` labels).

## 1. Baseline Predictions Summary (Identical OCR Blocks)

| Config | Method | Mentions | Numbered Links | Uncertain Links | Total Links | R3 Confirm Calls | R3 Confirm Latency (ms) |
|---|---|---:|---:|---:|---:|---:|---:|
| R0 | Regex + Exact Matching | 261 | 171 | 0 | 171 | 0 | 0.0 |
| R1 | GLiNER2 + Exact Matching | 820 | 175 | 0 | 175 | 0 | 0.0 |
| R2 | Current Reference Linker (v7) | 935 | 200 | 188 | 388 | 0 | 0.0 |
| R3 | Current Linker + Query-time Confirmation | 935 | 200 | 24 | 224 | 188 | 0.2 |

## 2. Query-Level Retrieval Impact (With vs. Without Graph Reference Edges)

- **Queries evaluated:** `78` across 8 independent MMLongBench-Doc documents
- **Target recall WITH reference edges:** `0.7821` (61/78, 95% CI `[0.6923, 0.8718]`)
- **Target recall WITHOUT reference edges:** `0.5897` (46/78, 95% CI `[0.4744, 0.6923]`)
- **Paired exact McNemar test:** with-only=`15`, without-only=`0`, **p = `0.000061`**
