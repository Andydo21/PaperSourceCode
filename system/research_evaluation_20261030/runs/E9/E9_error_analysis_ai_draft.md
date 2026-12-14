# E9 Cross-Reference Linking Robustness (**AI-AUDITED GOLD DRAFT — PENDING 2-HUMAN REVIEW**)

- **Audited independent documents:** `MMLB-01, MMLB-05, MMLB-08, MMLB-16` (893 OCR blocks scanned for all reference cues, including mentions missed by R0-R3).
- **Provenance notice:** Gold mentions & targets in `E9_reference_gold_ai_draft.jsonl` were drafted by `gemini-3.5-flash-lite` blind to `R0-R3` outputs; two human reviewers must audit `E9_gold_draft_for_2human_review.csv` before treating these as final human ground-truth metrics.

| Subset | Config | Gold Mentions | Det P | Det R | Det F1 | Gold Linkable | Pred Links | Link P | Link R (95% CI) | Link F1 | Confirm Calls |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | R0 | 111 | 0.8558 | 0.8018 | 0.8279 | 101 | 81 | 0.8272 | 0.6634 [0.5743, 0.7525] | 0.7363 | 0 |
| all | R1 | 111 | 0.2733 | 0.8198 | 0.4099 | 101 | 70 | 0.8857 | 0.6139 [0.5149, 0.7129] | 0.7251 | 0 |
| all | R2 | 111 | 0.2708 | 0.9099 | 0.4174 | 101 | 85 | 0.7882 | 0.6634 [0.5743, 0.7525] | 0.7204 | 0 |
| all | R3 | 111 | 0.2708 | 0.9099 | 0.4174 | 101 | 75 | 0.8933 | 0.6634 [0.5743, 0.7525] | 0.7614 | 10 |
| numbered | R0 | 108 | 0.8558 | 0.8241 | 0.8396 | 99 | 81 | 0.8272 | 0.6768 [0.5758, 0.7677] | 0.7444 | 0 |
| numbered | R1 | 108 | 0.2875 | 0.8333 | 0.4276 | 99 | 70 | 0.8857 | 0.6263 [0.5253, 0.7273] | 0.7337 | 0 |
| numbered | R2 | 108 | 0.2833 | 0.9259 | 0.4338 | 99 | 75 | 0.8933 | 0.6768 [0.5758, 0.7677] | 0.7701 | 0 |
| numbered | R3 | 108 | 0.2833 | 0.9259 | 0.4338 | 99 | 75 | 0.8933 | 0.6768 [0.5758, 0.7677] | 0.7701 | 10 |
| numberless | R0 | 3 | 0.0000 | 0.0000 | 0.0000 | 2 | 0 | 0.0000 | 0.0000 [0.0, 0.0] | 0.0000 | 0 |
| numberless | R1 | 3 | 0.0500 | 0.3333 | 0.0870 | 2 | 0 | 0.0000 | 0.0000 [0.0, 0.0] | 0.0000 | 0 |
| numberless | R2 | 3 | 0.0500 | 0.3333 | 0.0870 | 2 | 10 | 0.0000 | 0.0000 [0.0, 0.0] | 0.0000 | 0 |
| numberless | R3 | 3 | 0.0500 | 0.3333 | 0.0870 | 2 | 0 | 0.0000 | 0.0000 [0.0, 0.0] | 0.0000 | 10 |

## Paired McNemar Tests on Link Recall (R2/R3 vs R0/R1)

- **R2 vs R0 (all linkable):** R2-only=5, R0-only=5, p=1.0000
- **R2 vs R1 (all linkable):** R2-only=5, R1-only=0, p=0.0625
- **R3 vs R0 (all linkable):** R3-only=5, R0-only=5, p=1.0000
- **R3 vs R1 (all linkable):** R3-only=5, R1-only=0, p=0.0625
