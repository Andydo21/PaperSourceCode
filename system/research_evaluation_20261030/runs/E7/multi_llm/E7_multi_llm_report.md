# E7: two-LLM blind evaluation with deterministic verification (232 items)

AI-only result. Graders: LLM1 flagship Gemini, logged as Gemini Neon (Google, file E7_neon_blind_grades.csv), LLM2 Claude Sonnet subagents (Anthropic); both blind to configuration, arm and generator.
Human labels (An, reviewer2) are kept unchanged and used only as a reference. Nothing here is human-verified.
Generator: Qwen2.5-VL-7B for 206 items; Gemini 3.5 flash-lite for 26 items (E3_gemini35), where only LLM2 is from a different vendor family than the generator.
Limitation: Claude (same family as LLM2) adjudicated 31 human disagreements earlier; LLM2 did not see those labels.

## Agreement

| pair | n | agreement | kappa 4-label | kappa correct-vs-not |
|---|---|---|---|---|
| LLM1 vs LLM2 (inter-LLM) | 232 | 0.862 | 0.788 | 0.888 |
| LLM1 vs human final | 232 | 0.853 | 0.780 | 0.897 |
| LLM2 vs human final | 232 | 0.897 | 0.843 | 0.905 |
| LLM final (rule) vs human final | 232 | 0.905 | 0.857 | 0.922 |

LLM disagreements: 32/232 ([(('wrong', 'partial'), 16), (('correct', 'partial'), 9), (('partial', 'correct'), 4), (('wrong', 'no_answer'), 3)]); resolved by rule: {'rule_det_pass': 18, 'rule_det_fail': 14}. Every disagreement is listed in `E7_llm_disagreements.csv`.
Deterministic checks: det_pass 163/232; answers citing nothing 9; answers with a cited id outside the gold excerpt 16.
Among items both LLMs call correct: det_pass 100/107 (the rest are flagged for review in the CSV).

## Re-check of the 31 Claude-adjudicated items and E7_120

Items: 31. Old adjudication (Claude) = new two-LLM rule label on 27/31; new label equals An on 9, reviewer2 on 20. Original labels are kept; the comparison is in `E7_recheck_31_and_E7_120.csv`.

## Per configuration

Accuracy = share labelled correct. ALR = share of answers with >= 1 leaked claim. CF = 1 - unsupported / cited claims.

| config | n | final acc [95% CI] | LLM1 acc | LLM2 acc | human acc | ALR LLM1 / LLM2 | CF LLM1 / LLM2 |
|---|---|---|---|---|---|---|---|
| E3_gemini35:B | 13 | 0.769 [0.538, 1.000] | 0.769 | 0.846 | 0.769 | 0.00 / 0.00 | 0.93 / 0.82 |
| E3_gemini35:F | 13 | 0.846 [0.615, 1.000] | 0.846 | 0.923 | 0.846 | 0.00 / 0.00 | 1.00 / 0.97 |
| E3_qwen7b:B | 50 | 0.400 [0.260, 0.540] | 0.400 | 0.380 | 0.340 | 0.30 / 0.14 | 0.33 / 0.45 |
| E3_qwen7b:F | 50 | 0.480 [0.340, 0.620] | 0.480 | 0.440 | 0.460 | 0.16 / 0.08 | 0.41 / 0.66 |
| E5_gold:E5-A | 8 | 0.375 [0.000, 0.750] | 0.500 | 0.375 | 0.375 | 0.25 / 0.25 | 0.67 / 0.67 |
| E5_gold:E5-B | 8 | 0.375 [0.125, 0.750] | 0.375 | 0.375 | 0.250 | 0.50 / 0.50 | 0.43 / 0.71 |
| E5_gold:E5-C | 8 | 0.250 [0.000, 0.625] | 0.375 | 0.250 | 0.250 | 0.62 / 0.50 | 0.38 / 0.75 |
| E5_gold:E5-D | 8 | 0.375 [0.125, 0.750] | 0.375 | 0.375 | 0.375 | 0.62 / 0.50 | 0.38 / 0.50 |
| E5_retrieved:E5-A | 5 | 0.800 [0.400, 1.000] | 0.800 | 0.800 | 0.600 | 0.20 / 0.20 | 0.40 / 0.40 |
| E5_retrieved:E5-B | 5 | 0.200 [0.000, 0.600] | 0.400 | 0.200 | 0.200 | 0.60 / 0.40 | 0.33 / 0.40 |
| E5_retrieved:E5-C | 5 | 0.800 [0.400, 1.000] | 0.800 | 0.800 | 0.800 | 0.00 / 0.00 | 0.57 / 0.71 |
| E5_retrieved:E5-D | 5 | 0.800 [0.400, 1.000] | 0.800 | 0.800 | 0.800 | 0.20 / 0.00 | 0.57 / 0.83 |
| G2 | 18 | 0.389 [0.167, 0.611] | 0.389 | 0.389 | 0.333 | 0.11 / 0.17 | 0.30 / 0.67 |
| G3 | 18 | 0.389 [0.167, 0.611] | 0.389 | 0.389 | 0.389 | 0.28 / 0.11 | 0.53 / 0.71 |
| G4 | 18 | 0.556 [0.333, 0.778] | 0.556 | 0.500 | 0.444 | 0.06 / 0.11 | 0.39 / 0.58 |

## Paired tests (exact McNemar, correct vs not, same question)

| comparison | pairs | final: a-only / b-only, p | LLM1 p | LLM2 p | human p |
|---|---|---|---|---|---|
| E3_qwen7b F vs B | 50 | 11 / 7, p = 0.481 | 0.481 | 0.648 | 0.263 |
| E3_gemini35 F vs B | 13 | 2 / 1, p = 1.000 | 1.000 | 1.000 | 1.000 |
| E6 G4 vs G2 | 18 | 7 / 4, p = 0.549 | 0.549 | 0.774 | 0.754 |
| E6 G4 vs G3 | 18 | 4 / 1, p = 0.375 | 0.375 | 0.625 | 1.000 |
| E6 G3 vs G2 | 18 | 5 / 5, p = 1.000 | 1.000 | 1.000 | 1.000 |
## Items both LLMs call correct but the deterministic check fails

7 items, reviewed one by one (`E7_flagged_correct_det_fail.csv`; reviewer: Claude Opus, AI). Categories: {'condition_in_question': 2, 'number_in_question': 2, 'breakdown_not_asked': 2, 'unit_conversion_not_asked': 1}. In every case the missing number is either already in the question, a breakdown or a unit conversion the question does not ask for, so none is a wrong value. The human final label is not correct on 3 of them (E7_014, E7_173: the human wanted the condition restated; E7_039 partial but the identical answer E7_152 correct: a human inconsistency).

Sensitivity of the adjudication rule (the fixed rule stays primary):

| rule | kappa 4-label vs human | kappa correct-vs-not vs human | labels changed vs fixed rule |
|---|---|---|---|
| fixed rule (primary) | 0.857 | 0.922 | 0 |
| det ignores numbers already in the question (post hoc) | 0.837 | 0.897 | 3 |
| det fail turns an agreed "correct" into partial | 0.851 | 0.913 | 7 |

## Deterministic subject / value / condition check (gold tuples)

Auxiliary signal only; it never changes a label. Tuples: frozen gold `ground_truth_tuples` (P### questions) and `E5_questions.csv` (E5 questions). Attribute names are schema keys, not text, so the attribute is not checked. n/a = field empty or not checkable.

| field | checked | pass | pass rate |
|---|---|---|---|
| subject_ok | 115 | 57 | 0.496 |
| value_ok | 181 | 77 | 0.425 |
| condition_ok | 82 | 39 | 0.476 |
| sav_pass | 232 | 87 | 0.375 |

| human label | n | sav_pass | value_ok (checked) | condition_ok (checked) |
|---|---|---|---|---|
| correct | 104 | 0.490 | 55/83 | 18/32 |
| partial | 71 | 0.380 | 17/50 | 8/19 |
| wrong | 41 | 0.146 | 4/35 | 12/26 |
| no_answer | 16 | 0.188 | 1/13 | 1/5 |

Rule label correct but sav_pass 0: 57 items (E7_012, E7_014, E7_016, E7_017, E7_022, E7_023, E7_029, E7_030, E7_032, E7_034, E7_037, E7_041, E7_043, E7_044, E7_050, E7_057, E7_059, E7_071, E7_077, E7_081, E7_084, E7_091, E7_096, E7_111, E7_115, E7_116, E7_119, E7_124, E7_126, E7_130, E7_135, E7_137, E7_142, E7_146, E7_148, E7_149, E7_151, E7_155, E7_160, E7_166, E7_168, E7_173, E7_176, E7_181, E7_187, E7_188, E7_195, E7_197, E7_198, E7_199, E7_206, E7_208, E7_217, E7_219, E7_225, E7_229, E7_230); human label on them: {'correct': 53, 'partial': 4}. Listed in `E7_sav_condition_check.csv`.

## Statistical tests for ALR and CF

ALR: exact McNemar on "answer has >= 1 leaked claim", paired by question. CF: per-question CF = 1 - unsupported/cited; mean paired difference (a - b) with a 95% bootstrap CI (2000 resamples), on questions where both answers cite something. Leak and citation counts come from each LLM grader; no human counted them.

| comparison | grader | pairs | ALR a / b | leak a-only / b-only, p | CF pairs | CF a / b | CF diff [95% CI] |
|---|---|---|---|---|---|---|---|
| E3_qwen7b F vs B | LLM1 | 50 | 0.16 / 0.30 | 4 / 11, p = 0.118 | 46 | 0.49 / 0.36 | +0.130 [-0.020, +0.277] |
| E3_qwen7b F vs B | LLM2 | 50 | 0.08 / 0.14 | 2 / 5, p = 0.453 | 45 | 0.66 / 0.46 | +0.206 [+0.033, +0.378] |
| E3_gemini35 F vs B | LLM1 | 13 | 0.00 / 0.00 | 0 / 0, p = 1.000 | 12 | 1.00 / 0.92 | +0.083 [+0.000, +0.250] |
| E3_gemini35 F vs B | LLM2 | 13 | 0.00 / 0.00 | 0 / 0, p = 1.000 | 12 | 0.97 / 0.79 | +0.181 [-0.028, +0.417] |
| E6 G4 vs G2 | LLM1 | 18 | 0.06 / 0.11 | 1 / 2, p = 1.000 | 17 | 0.52 / 0.45 | +0.065 [-0.218, +0.336] |
| E6 G4 vs G2 | LLM2 | 18 | 0.11 / 0.17 | 1 / 2, p = 1.000 | 17 | 0.63 / 0.69 | -0.059 [-0.304, +0.201] |
| E6 G4 vs G3 | LLM1 | 18 | 0.06 / 0.28 | 0 / 4, p = 0.125 | 18 | 0.52 / 0.63 | -0.112 [-0.312, +0.090] |
| E6 G4 vs G3 | LLM2 | 18 | 0.11 / 0.11 | 2 / 2, p = 1.000 | 18 | 0.65 / 0.68 | -0.032 [-0.250, +0.181] |
| E6 G3 vs G2 | LLM1 | 18 | 0.28 / 0.11 | 5 / 2, p = 0.453 | 17 | 0.61 / 0.45 | +0.154 [-0.098, +0.392] |
| E6 G3 vs G2 | LLM2 | 18 | 0.11 / 0.17 | 2 / 3, p = 1.000 | 17 | 0.69 / 0.69 | +0.005 [-0.216, +0.225] |
