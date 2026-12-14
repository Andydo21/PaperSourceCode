# E9 metrics before and after the AI audit of the gold

Gold: Gemini Neon draft, audited by a Claude Sonnet subagent (AI). No human audit is recorded, so this gold is not independently human-verified.
Changes: 16 (see `E9_audit_changes.csv`). Predictions are the stored live run (no re-run).

| subset | config | gold | det P | det R | det F1 | link P | link R | link F1 | det F1 before | link F1 before |
|---|---|---|---|---|---|---|---|---|---|---|
| all | R0 | 122 | 0.971 | 0.828 | 0.894 | 1.000 | 0.669 | 0.802 | 0.832 | 0.720 |
| all | R1 | 122 | 0.306 | 0.836 | 0.448 | 1.000 | 0.579 | 0.733 | 0.411 | 0.709 |
| all | R2 | 122 | 0.298 | 0.910 | 0.449 | 0.882 | 0.620 | 0.728 | 0.414 | 0.705 |
| all | R3 | 122 | 0.298 | 0.910 | 0.449 | 1.000 | 0.620 | 0.765 | 0.414 | 0.744 |
| numbered | R0 | 119 | 0.971 | 0.849 | 0.906 | 1.000 | 0.681 | 0.810 | 0.844 | 0.728 |
| numbered | R1 | 119 | 0.323 | 0.849 | 0.468 | 1.000 | 0.588 | 0.741 | 0.429 | 0.717 |
| numbered | R2 | 119 | 0.312 | 0.924 | 0.466 | 1.000 | 0.630 | 0.773 | 0.430 | 0.753 |
| numbered | R3 | 119 | 0.312 | 0.924 | 0.466 | 1.000 | 0.630 | 0.773 | 0.430 | 0.753 |
| numberless | R0 | 3 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| numberless | R1 | 3 | 0.050 | 0.333 | 0.087 | 0.000 | 0.000 | 0.000 | 0.087 | 0.000 |
| numberless | R2 | 3 | 0.050 | 0.333 | 0.087 | 0.000 | 0.000 | 0.000 | 0.087 | 0.000 |
| numberless | R3 | 3 | 0.050 | 0.333 | 0.087 | 0.000 | 0.000 | 0.000 | 0.087 | 0.000 |

## Paired exact McNemar on link recall (all linkable gold)

- R2 vs R0: R2-only 5, R0-only 11, p = 0.2101
- R2 vs R1: R2-only 5, R1-only 0, p = 0.0625
- R3 vs R0: R3-only 5, R0-only 11, p = 0.2101
- R3 vs R1: R3-only 5, R1-only 0, p = 0.0625
- R3 vs R2: R3-only 0, R2-only 0, p = 1.0000

## Focus cases (advisor list)

- Regex links correctly but GLiNER2 misses the mention: MMLB-01_m008, MMLB-16_m027.
- Numberless references in gold: 3; no configuration links any of them (link recall 0 in every row above).
- Wrong links (a configuration links a gold mention to another block): 3 gold mentions; predicted links that match no gold item: 24, of which the audit judged 14 correct (missing from gold) and 10 wrong.

## Limits

- Pooling bias: the audit could only add references that some configuration (or the regex) had predicted. References no system found are not searched, so recall is an upper bound and precision of the predicting systems rises after the audit.
- Audit by one AI (Claude Sonnet), from the OCR text, without the PDF page images. No human audit.
- 4 documents, 122 mentions, 3 numberless: too few for conclusions on numberless references.

LLM confirmation in this 4-document gold subset: R3 10 calls (stored cache-lookup time 0.03 ms). Real API cost is reported separately in `E6_E9_LATENCY_REPORT.md` (cold runs).
