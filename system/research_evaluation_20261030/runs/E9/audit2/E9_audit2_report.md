# E9 gold: second independent AI audit with page images

Auditor 1: Claude Sonnet subagent, OCR text only. Auditor 2: a fresh Claude Sonnet subagent, OCR text + rendered PDF page images, blind to auditor 1 and to which configuration predicted each item. Both are AI; no human audit is recorded.

Items: 149. Same verdict: 149/149 (1.000), Cohen kappa (verdict) 1.000. Same change to the gold (verdict and corrected target): 149/149.

| verdict | auditor 1 | auditor 2 |
|---|---|---|
| missing_gold_reference | 26 | 26 |
| ok | 106 | 106 |
| wrong_prediction | 13 | 13 |
| wrong_target | 4 | 4 |

## Link and detection metrics under each gold

| gold | config | gold mentions | det F1 | link P | link R | link F1 |
|---|---|---|---|---|---|---|
| original | R0 | 110 | 0.832 | 0.827 | 0.638 | 0.720 |
| original | R1 | 110 | 0.411 | 0.886 | 0.591 | 0.709 |
| original | R2 | 110 | 0.414 | 0.788 | 0.638 | 0.705 |
| original | R3 | 110 | 0.414 | 0.893 | 0.638 | 0.744 |
| auditor 1 | R0 | 122 | 0.894 | 1.000 | 0.669 | 0.802 |
| auditor 1 | R1 | 122 | 0.448 | 1.000 | 0.579 | 0.733 |
| auditor 1 | R2 | 122 | 0.449 | 0.882 | 0.620 | 0.728 |
| auditor 1 | R3 | 122 | 0.449 | 1.000 | 0.620 | 0.765 |
| auditor 2 | R0 | 122 | 0.894 | 1.000 | 0.669 | 0.802 |
| auditor 2 | R1 | 122 | 0.448 | 1.000 | 0.579 | 0.733 |
| auditor 2 | R2 | 122 | 0.449 | 0.882 | 0.620 | 0.728 |
| auditor 2 | R3 | 122 | 0.449 | 1.000 | 0.620 | 0.765 |
| consensus | R0 | 122 | 0.894 | 1.000 | 0.669 | 0.802 |
| consensus | R1 | 122 | 0.448 | 1.000 | 0.579 | 0.733 |
| consensus | R2 | 122 | 0.449 | 0.882 | 0.620 | 0.728 |
| consensus | R3 | 122 | 0.449 | 1.000 | 0.620 | 0.765 |

## Paired exact McNemar on link recall, per gold

- original: R2 vs R0: R2-only 5, R0-only 5, p = 1.000; R3 vs R0: R3-only 5, R0-only 5, p = 1.000; R3 vs R2: R3-only 0, R2-only 0, p = 1.000
- auditor 1: R2 vs R0: R2-only 5, R0-only 11, p = 0.210; R3 vs R0: R3-only 5, R0-only 11, p = 0.210; R3 vs R2: R3-only 0, R2-only 0, p = 1.000
- auditor 2: R2 vs R0: R2-only 5, R0-only 11, p = 0.210; R3 vs R0: R3-only 5, R0-only 11, p = 0.210; R3 vs R2: R3-only 0, R2-only 0, p = 1.000
- consensus: R2 vs R0: R2-only 5, R0-only 11, p = 0.210; R3 vs R0: R3-only 5, R0-only 11, p = 0.210; R3 vs R2: R3-only 0, R2-only 0, p = 1.000

Disagreements: `E9_audit1_vs_audit2_disagreements.csv` (0 rows). Consensus gold applies a change only when both auditors make the same change; otherwise the original gold item is kept.

Limits: both auditors are the same model family (Claude Sonnet); pooling bias as in audit 1; no human audit.
