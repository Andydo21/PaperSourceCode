# E7 Independent Human Evaluation Packet

- **Total blind items prepared:** `232` (shuffled with seed `20261127`).
- **Contents:** All 50 E3 Qwen 7B pairs (100 items: F vs B) + all E3 Gemini 3.5 label-disagreement pairs + seeded random stability sample of matching Gemini pairs.
- **Blinding:** Method (`F`/`B`), generator, and LLM grades are stripped from `E7_annotator_1.csv` and `E7_annotator_2.csv` and sealed in `E7_blind_key.json`.

## Instructions for the Two Independent Annotators
1. Send `E7_annotator_1.csv` to Annotator 1 and `E7_annotator_2.csv` to Annotator 2 (do NOT share `E7_blind_key.json`).
2. For each row, fill:
   - `label`: one of `correct`, `partial`, `wrong`, `no_answer` (omitting any requested item => `partial`).
   - `leaked_claims`: integer count of attribute-leakage claims (value attached to wrong subject/model/condition).
   - `missing_info_items`: integer count of requested items omitted.
   - `unsupported_citations`: integer count of claims whose cited evidence does not support them.
   - `cited_claims_total`: total number of cited claims in the answer.
3. After both annotators return their CSVs, run:
   ```bash
   python -X utf8 -m evaluation.runners.e7_human_eval adjudicate research_evaluation_20261030/runs/E7
   ```
   Resolve disagreements in `E7_adjudication.csv`, then run:
   ```bash
   python -X utf8 -m evaluation.runners.e7_human_eval score research_evaluation_20261030/runs/E7
   ```
