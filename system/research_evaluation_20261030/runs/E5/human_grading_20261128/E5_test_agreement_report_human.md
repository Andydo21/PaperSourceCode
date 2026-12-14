# E5 test — human grading agreement (An vs reviewer2)

- Items: 97 unique (question_id, answer) pairs covering all 320 test rows (40 questions × 4 configs × 2 evidence modes); blind to config, mode and AI label; gold = human-reviewed `E5_questions.csv` (sha 028945…). Built by `evaluation/runners/e5_grading_page.py`, seed 20261128.
- Sheets: `returned/E5_test_grading_annotator_1_An.csv` (sha 1abd1b1a…; normalized copy: G038 leaked 1→0, reviewer name; 0 label changes), `returned/E5_test_grading_annotator_2_reviewer2.csv` (sha bec7526c…, unchanged).
- Script: `paper_journal/probes/e5_human_agreement.py`.

| measure | agreement | Cohen's κ |
|---|---|---|
| 4 labels | 0.866 (84/97) | 0.665 |
| correct vs not | 0.948 | 0.860 |
| leaked_claims > 0 | 0.990 | 0.951 |

Crosstab (rows An, columns reviewer2; correct / partial / wrong / no_answer):

| An \ reviewer2 | correct | partial | wrong | no_answer |
|---|---|---|---|---|
| correct | 71 | 0 | 1 | 1 |
| partial | 3 | 1 | 0 | 0 |
| wrong | 0 | 1 | 11 | 7 |
| no_answer | 0 | 0 | 0 | 1 |

Main source of disagreement: 7 answers saying "not available / not stated" — An labelled them wrong, reviewer2 no_answer. This affects no_answer vs wrong only; strict accuracy (correct vs not) agrees on 92/97.
14 items (label or leak>0 differs) go to adjudication: `E5_test_adjudication_blank.csv`.
