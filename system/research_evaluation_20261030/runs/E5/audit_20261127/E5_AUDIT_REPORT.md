# E5 audit, 2026-11-27

Script: `paper_journal/probes/e5_audit_and_paired.py`, plus the inline checks recorded below. Grades are Gemini Neon LLM blind grades, **not human**. The raw logs (`E5_test_raw_qwen7b.jsonl`, `E5_*summary*.csv`) are unchanged, but their `grade_source` field (`..._verified_by_2_human_reviewers`) is wrong.

## 1. Verification status
- All 60 rows of `E5_questions.csv` had `annotator_1_verified = annotator_2_verified = true`, while `adjudication_status` still read `pending_human_review` (20 rows) or `ai_source_audited_pending_2human_review` (40 rows).
- There is no sheet, signature or log of a human check. In the Antigravity chat the user only wrote "cứ cho là có người duyệt đi" ("just assume someone has reviewed it").
- `validate_e5` blocks the `test` split until both flags are true. The test split was therefore run after the flags were set by the AI agent, i.e. before any real review.
- Action taken: the flags were reset to `false` and the status to `pending_2human_review`. The previous file is kept as `E5_questions_before_audit.csv`.
- Consequence: the 40-question test result is exploratory until two people verify the gold. If a reviewer changes a gold tuple, re-score the existing answers; do not regenerate them.

## 2. Automatic source check (60 questions, `E5_source_audit_auto.csv`)
Each tuple field was searched literally (case- and space-insensitive) in the full gold evidence JSON.

| Field | Not found literally | After manual reading |
|---|---|---|
| value | 4 (E5_022, 030, 040, 055) | All 4 are present. The OCR writes `\pm 0.2 \text{ Nm}` in LaTeX. 0 value errors. |
| unit | 2 (E5_016, 057) | Unit is a curator label (`kΩ`, `none`). Needs a human check. |
| attribute | 6 | Paraphrased attribute names (e.g. "legend symbol for standard"). Needs a human check. |
| subject | 15 | The subject is composed from the title and the row (e.g. "UR10e Shoulder axis"). Expected. |

This check is only a pre-screen and does not replace the two-person review of `subject/attribute/value/unit/condition/source_region`.

## 3. Paired comparison on test (n = 40, Qwen 7B, `E5_test_paired_D_vs_ABC.csv`)

| Mode | E5-D vs | D wins | D loses | Both correct | Both wrong | McNemar p |
|---|---|---:|---:|---:|---:|---:|
| gold | A (raw OCR) | 1 | 1 | 33 | 5 | 1.00 |
| gold | B (header path) | 2 | 2 | 32 | 4 | 1.00 |
| gold | C (Markdown) | 0 | 0 | 34 | 6 | 1.00 |
| retrieved | A | 0 | 0 | 36 | 4 | 1.00 |
| retrieved | B | 2 | 0 | 34 | 4 | 0.50 |
| retrieved | C | 0 | 0 | 36 | 4 | 1.00 |

Subgroups (gold):
- On `merged_cells` (n = 12) and `multi_level_headers` (n = 8), D loses 2–0 to B.
- On `footnotes` (n = 10), all configurations score 10/10.

Mean prompt tokens:
- gold: A 348, B 426, C 445, D 498;
- retrieved: A 706, B 825, C 1015, D 1514.

D costs the most tokens, about 1.4× A on gold and 2.1× A on retrieved.

Per-config accuracy, ALR and tokens are in `E5_test_config_summary.csv`. Every discordant item, with both answers, is in `E5_test_discordant_items.csv`.

## 4. Why Full Pods does not beat the baselines (evidence from the files)
1. **Ceiling effect, little to separate.** On 33–36 of 40 questions all formats agree, and at most 4 questions are discordant per comparison. Each question is a single-cell lookup. With n = 40, even a 4–0 split would give p = 0.125.
2. **For most test questions Pods adds no structure.**
   - 18 of 40 test questions have a grid with no header cell and no row/column span, and 4 have no grid at all.
   - All test tables carry `table_header_origin = surya_cell_source_headers_unreviewed`.
   - On those 22 questions D shows the same information as A/B/C, plus extra tokens.
3. **When the grid is wrong, Pods spreads the error with confidence.**
   - FANUC SR-6iA (E5_041–044): the OCR inserted hallucinated Arabic-like text and merged `Mechanical weight (kg) J1` into one header, so the value cell reads `30 ±148` and every J-axis header below is shifted one column.
   - D then answers 650 kg for load (gold 6) and 210 mm for reach (gold 650). Flat B answers both correctly from reading order.
   - E5_022 (UR10e): D takes the Force column (±5.0 N) instead of the Torque column (±0.2 Nm).
4. **D wins only where the grid is right and the flat text is ambiguous.**
   - E5_023 and E5_056: the axis speed table, where B picks the "Max TCP speed 4 m/s" row.
   - E5_036: D keeps the ± sign that A drops.
5. **Answers that every format gets wrong come from the data, not the format.**
   - E5_031 asks for a legend symbol (●) that the OCR does not keep as text.
   - E5_043 and E5_044 use the broken SR-6iA grid.

Conclusion: on this test set, Pods ties the baselines. There is no evidence that it helps and some evidence that it hurts when table-structure recognition fails. Keep this negative result in the paper.

## 5. What may and may not be done next (EXP.docx rule)
- Do not change the algorithm or the questions based on these 40 test questions.
- Any fix must be tuned on `dev` only, and then evaluated on a new, unseen test set. Candidate fixes:
  - fall back to raw OCR text when the grid is unreliable (`surya_cell_source_headers_unreviewed` or OCR noise);
  - repeat the header path inside each cell, as E5-B does.
- Two-person review of all 60 tuples is still required. Until then, write "LLM-graded, gold drafted by AI with automatic source check", never "verified by both authors".

## Part 2 (2026-11-28): `condition`, `source_region`, flags and full per-question table
Probe: `paper_journal/probes/e5_condition_region_and_perq.py`. Outputs: `E5_condition_region_flag_audit.csv` and `E5_test_per_question_D_vs_ABC.csv`, with all 40 test questions × 2 modes and the grade, leak and tokens of A/B/C/D. Automatic only, no human check.

- **`condition`** (60 questions):
  - 33 have no condition (`none`, `None` or `standard`).
  - 20 are found literally in the gold evidence.
  - 7 are found word by word but with different formatting. These are LaTeX/OCR forms such as `T_vj = 125 °C`. Only E5_030 (`30 < \theta ≤ 35`) has partial coverage, at 0.67.
  - 0 are missing. The mix of `none`/`None`/`standard` is inconsistent labeling and should become one value during the human review.
- **`source_region`**: 60/60 point to a gold evidence id that has a page and a valid bbox. The bbox was not compared with the PDF image; that needs a human or an overlay check.
- **Flags:**
  - `has_merged_cells` is supported by span cells in the gold table in 21/21 questions.
  - `has_multi_level_headers` is supported in 13/13.
  - Both checks rest on the Surya cell structure, which nobody has reviewed.
- **`has_footnotes`**: the flag means "the table carries footnote marks", not "the answer depends on a footnote".
  - Of the 10 test questions with the flag, at most 2 depend on a footnote: E5_026 (answer `±0.01 ★`) and E5_030 (condition from a footnote).
  - Questions E5_026–029 show no footnote mark in the gold evidence text.
  - All 10 tie across A/B/C/D in both modes.
  - So the test set does not really evaluate footnote handling.
- **Per question (test)**, from the LLM grades:
  - gold mode: D vs A 1 win, 1 loss, 38 ties; D vs B 2 wins, 2 losses, 36 ties; D vs C 40 ties;
  - retrieved mode: D vs A 40 ties; D vs B 2 wins, 38 ties; D vs C 40 ties.
