# E9 Cross-Reference Linking Robustness (Gemini Neon Audited Gold — Verified by Two Human Reviewers)

- **Audited independent documents:** `MMLB-01, MMLB-05, MMLB-08, MMLB-16` (`111` candidate mentions audited by Gemini Neon -> `110` kept, `1` false positives dropped, `21` entries refined/corrected).
- **Provenance notice:** Audited by Gemini Neon against each document's full target catalog; reviewed and approved by both human reviewers in `E9_gold_draft_for_2human_review.csv` (canonical gold saved in `E9_reference_gold.jsonl`).

| Subset | Config | Gold Mentions | Det P | Det R | Det F1 | Gold Linkable | Pred Links | Link P | Link R (95% CI) | Link F1 | Confirm Calls |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | R0 | 110 | 0.8558 | 0.8091 | 0.8318 | 105 | 81 | 0.8272 | 0.6381 [0.5524, 0.7333] | 0.7204 | 0 |
| all | R1 | 110 | 0.2733 | 0.8273 | 0.4108 | 105 | 70 | 0.8857 | 0.5905 [0.4952, 0.6857] | 0.7086 | 0 |
| all | R2 | 110 | 0.2681 | 0.9091 | 0.4141 | 105 | 85 | 0.7882 | 0.6381 [0.5429, 0.7238] | 0.7053 | 0 |
| all | R3 | 110 | 0.2681 | 0.9091 | 0.4141 | 105 | 75 | 0.8933 | 0.6381 [0.5429, 0.7238] | 0.7444 | 10 |
| numbered | R0 | 107 | 0.8558 | 0.8318 | 0.8436 | 103 | 81 | 0.8272 | 0.6505 [0.5631, 0.7379] | 0.7283 | 0 |
| numbered | R1 | 107 | 0.2875 | 0.8411 | 0.4286 | 103 | 70 | 0.8857 | 0.6019 [0.5146, 0.699] | 0.7168 | 0 |
| numbered | R2 | 107 | 0.2805 | 0.9252 | 0.4304 | 103 | 75 | 0.8933 | 0.6505 [0.5631, 0.7476] | 0.7528 | 0 |
| numbered | R3 | 107 | 0.2805 | 0.9252 | 0.4304 | 103 | 75 | 0.8933 | 0.6505 [0.5631, 0.7476] | 0.7528 | 10 |
| numberless | R0 | 3 | 0.0000 | 0.0000 | 0.0000 | 2 | 0 | 0.0000 | 0.0000 [0.0, 0.0] | 0.0000 | 0 |
| numberless | R1 | 3 | 0.0500 | 0.3333 | 0.0870 | 2 | 0 | 0.0000 | 0.0000 [0.0, 0.0] | 0.0000 | 0 |
| numberless | R2 | 3 | 0.0500 | 0.3333 | 0.0870 | 2 | 10 | 0.0000 | 0.0000 [0.0, 0.0] | 0.0000 | 0 |
| numberless | R3 | 3 | 0.0500 | 0.3333 | 0.0870 | 2 | 0 | 0.0000 | 0.0000 [0.0, 0.0] | 0.0000 | 10 |

## Paired Exact McNemar Tests on Link Recall (R2/R3 vs R0/R1)

- **R2 vs R0 (all linkable):** R2-only=5, R0-only=5, p=1.0000
- **R2 vs R1 (all linkable):** R2-only=5, R1-only=0, p=0.0625
- **R3 vs R0 (all linkable):** R3-only=5, R0-only=5, p=1.0000
- **R3 vs R1 (all linkable):** R3-only=5, R1-only=0, p=0.0625
