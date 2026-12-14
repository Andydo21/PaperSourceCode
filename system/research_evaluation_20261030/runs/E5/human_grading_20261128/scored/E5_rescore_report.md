# E5 test re-scored with human labels (An + reviewer2, adjudicated) and the reviewed gold

Supersedes the Gemini-only grades in `../../E5_test_summary_qwen7b.csv`. That file used to carry `grade_source` = "blind_gemini_neon_verified_by_2_human_reviewers", which was inaccurate (the two reviewers checked the gold, not the grades); on 2026-11-28 it was relabelled `blind_gemini_neon_llm_only_not_human_verified` (originals in `runs/_label_fix_backup_20261128/`).

- Labels: 97 unique (question, answer) items; 83 agreed, 14 adjudicated (`../E5_test_adjudication.csv`).
  The adjudicators' 14 final labels equal Claude's written suggestions (`../E5_test_adjudication_draft_CLAUDE_SUGGESTION.csv`) on 14/14 — disclose.
- Agreement An vs reviewer2: 4-label κ 0.665, correct-vs-not κ 0.860 (`../E5_test_agreement_report_human.md`).
- Human final vs Gemini on the 320 rows: 4-label agreement 0.975, κ 0.900; correct-vs-not κ 0.935.
- Script: `paper_journal/probes/e5_human_rescore.py` (uses `report_e5`). Files: `E5_raw_results.jsonl`, `E5_summary.csv`, `E5_error_analysis.md`, `E5_paired_per_question.csv`.

## Accuracy (strict), ALR, prompt tokens — all 40 test questions

| mode | config | accuracy [95% CI] | ALR | tokens | (Gemini acc) |
|---|---|---|---|---|---|
| gold | A flat | 0.825 [0.70, 0.93] | 0.050 | 348 | 0.85 |
| gold | B header-path | 0.825 [0.70, 0.93] | 0.100 | 426 | 0.85 |
| gold | C Markdown+breadcrumb | 0.825 [0.70, 0.93] | 0.100 | 445 | 0.85 |
| gold | D Full Pods | 0.850 [0.73, 0.95] | 0.125 | 498 | 0.85 |
| retrieved | A | 0.875 [0.78, 0.98] | 0.050 | 706 | 0.90 |
| retrieved | B | 0.825 [0.70, 0.93] | 0.100 | 825 | 0.85 |
| retrieved | C | 0.900 [0.80, 0.98] | 0.025 | 1015 | 0.90 |
| retrieved | D | 0.900 [0.80, 0.98] | 0.050 | 1514 | 0.90 |

Subgroups (gold mode, n): merged_cells (12) A 0.58 / B 0.83 / C 0.67 / D 0.67; multi_level_headers (8) A 0.38 / B 0.75 / C 0.50 / D 0.50 (ALR D 0.50, highest);
footnotes (10) all 1.00. Retrieved mode: all four configs equal in every subgroup. Full table: `E5_summary.csv`.

## Paired, per question (correct vs not; exact McNemar)

| mode | D vs A | D vs B | D vs C |
|---|---|---|---|
| gold | 2 win / 1 loss / 37 tie, p = 1.00 | 3 / 2 / 35, p = 1.00 | 1 / 0 / 39, p = 1.00 |
| retrieved | 1 / 0 / 39, p = 1.00 | 3 / 0 / 37, p = 0.25 | 0 / 0 / 40, p = 1.00 |

Non-tie questions: E5_022, E5_023, E5_036, E5_041, E5_042, E5_056, E5_057 (`E5_paired_per_question.csv`).
D's only win over C: E5_057 in gold mode (C partial: missed the "at ≤ 40%" condition). D's losses are to B (header-path) on E5_041/E5_042 (merged/multi-level tables).

## Verdict
No configuration differs significantly. Full Pods does not beat Markdown+breadcrumb on E5 (1 win, 0 losses, 79 ties over both modes).
Human grading changes accuracy by at most 0.025 per cell versus Gemini and leaves every conclusion unchanged.
