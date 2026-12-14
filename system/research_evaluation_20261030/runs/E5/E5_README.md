# E5 Unseen Hierarchical Table Benchmark Kit

## Checklist per EXP.docx Section II
1. Place 10-20 new non-DENSO technical PDFs in `documents/` (see `E5_corpus_plan.csv` for 16 suggested unseen datasheets split 4 dev / 12 test by document).
2. Ingest PDFs through the exact current pipeline (Surya 2 block-first + TATR + v22 cell OCR + GLiNER2 + Neo4j; ColPali OFF).
3. Author 50-100 questions in `E5_questions.csv` and export matching gold/retrieved evidence envelopes into `E5_gold_evidence.jsonl`.
4. Have **two independent human annotators** verify all gold labels (`annotator_1_verified=true`, `annotator_2_verified=true`, `adjudication_status=resolved`) BEFORE running the `test` split.
5. Validate split & gold integrity:
   ```bash
   python -X utf8 -m evaluation.runners.e5_unseen_tables validate research_evaluation_20261030/runs/E5
   ```
6. Run Gold Evidence and Retrieved Evidence modes across `E5-A`, `E5-B`, `E5-C`, `E5-D`:
   ```bash
   python -X utf8 -m evaluation.runners.e5_unseen_tables run research_evaluation_20261030/runs/E5 --mode gold --split test
   python -X utf8 -m evaluation.runners.e5_unseen_tables run research_evaluation_20261030/runs/E5 --mode retrieved --split test
   ```
7. Generate `E5_summary.csv` and `E5_error_analysis.md` (after blind human grading via E7):
   ```bash
   python -X utf8 -m evaluation.runners.e5_unseen_tables report research_evaluation_20261030/runs/E5
   ```
