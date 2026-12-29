# R4: G4 on the E5 test and E5T2 questions (post hoc, exploratory)

- `PLAN.md`: plan written before the outputs, with the harness fixes.
- `evidence.jsonl`: selected region ids, required-evidence recall and evidence tokens per question. The text of the selected regions (`G_items`) is removed because it is copied from vendor datasheets.
- One folder per generator: `raw.jsonl` (answers), `blind_grades.json` (LLM grades, label set L), `per_question.csv` (labels of G4 = G, typed expansion = D, seeds only = C), `summary.json`.
- Scripts: `paper_probes/e5_e5t2_g4_build.py` and `paper_probes/e5_e5t2_g4_answers.py`. Rerunning them needs the ingested datasheets and the frozen evidence text, which are not distributed; accuracies and paired tests can be recomputed from `per_question.csv`.
