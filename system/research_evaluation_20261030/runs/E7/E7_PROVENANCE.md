# E7 provenance (audit 2026-11-27)

| File | What it really is |
|---|---|
| `E7_annotator_1.csv`, `E7_annotator_2.csv` | Blank sheets for the two humans. Labels empty for all 232 rows. Evidence ids masked to `S1..Sn` (before masking, flat-chunk ids `flat:v#:c#` revealed arm B). Unmasked originals: `_original_unmasked_20261127/`. |
| `E7_neon_blind_grades.csv` | Gemini Neon LLM grades (blind to arm). AI only. |
| `E7_gemini_neon_grades__agreed_autofilled__NOT_HUMAN.csv` | Same grades with `human_reviewer_1/2_override = agreed` filled by the AI agent for all 232 rows (formerly `E7_final_verified_grades.csv`). Not a human review. |
| `E7_agreement_report_gemini_neon__AI_ONLY.md` | Formerly `E7_agreement_report.md`; its title claimed two-human verification. AI only. |
| `E7_*_ai_draft*` | Gemini flash-lite / Qwen 7B draft grades (kappa 0.28 between them). AI only. |

Human result does not exist yet. To produce it:
1. Send `E7_annotator_1.csv` to annotator 1 and `E7_annotator_2.csv` to annotator 2 separately. Do not send `E7_blind_key.json`, any `*neon*`, `*ai_draft*` file, or each other's sheet.
2. Each fills `label` (correct/partial/wrong/no_answer), `leaked_claims`, `missing_info_items`, `unsupported_citations`, `cited_claims_total`, `note`.
3. `python -X utf8 -m evaluation.runners.e7_human_eval adjudicate` -> fill `adjudicated_*` + `adjudication_note` in `E7_adjudication.csv` for disagreements only.
4. `python -X utf8 -m evaluation.runners.e7_human_eval score` -> `E7_agreement_report.md` (human accuracy, ALR, citation faithfulness, inter-annotator kappa, human-vs-LLM kappa).

Remaining blinding limit: answers still differ in style and citation count between arms; annotators see both answers of a pair.
