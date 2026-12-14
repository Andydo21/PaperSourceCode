# E7 full human evaluation (232 items), 2026-11-29

- Sources: sample60 + rest132 (An, reviewer2; blind) + E5 items from E5/human_grading_20261128. Script: paper_journal/probes/e7_final232.py
- Label sources (232): {'human_adjudicated': 11, 'agreed': 150, 'AI_adjudicated_not_human_confirmed': 31, 'human_2_annotators_agreed': 27, 'human_2_annotators_adjudicated': 13}
- **rest132 disagreements (31) were adjudicated by Claude (AI), not confirmed by a human** unless label_source says human_confirmed. E7_120: reviewer2 left the label blank (page bug), not reachable; label from adjudication.
- Counts follow annotator 1 (An). E5 items have no citation counts (CF n/a).
- E5 items also in sample60 (12): E7 label kept; same label as the E5 human grade on 12/12.

## Main result: AI grader (Gemini, blind), validated by humans

Each row: accuracy from the LLM grader on the same answers, with the human (final) accuracy beside it.

| config | n | AI strict acc [95% CI] | Human strict acc | AI = human label |
|---|---|---|---|---|
| E3_gemini35:B | 13 | 0.769 [0.538, 0.923] | 0.769 | 13/13 |
| E3_gemini35:F | 13 | 0.846 [0.615, 1.000] | 0.846 | 13/13 |
| E3_qwen7b:B | 50 | 0.400 [0.260, 0.540] | 0.340 | 44/50 |
| E3_qwen7b:F | 50 | 0.460 [0.320, 0.600] | 0.460 | 50/50 |
| E5_gold:E5-A | 8 | 0.375 [0.000, 0.750] | 0.375 | 8/8 |
| E5_gold:E5-B | 8 | 0.250 [0.000, 0.625] | 0.250 | 8/8 |
| E5_gold:E5-C | 8 | 0.250 [0.000, 0.625] | 0.250 | 6/8 |
| E5_gold:E5-D | 8 | 0.375 [0.125, 0.750] | 0.375 | 7/8 |
| E5_retrieved:E5-A | 5 | 0.600 [0.200, 1.000] | 0.600 | 4/5 |
| E5_retrieved:E5-B | 5 | 0.200 [0.000, 0.600] | 0.200 | 4/5 |
| E5_retrieved:E5-C | 5 | 0.800 [0.400, 1.000] | 0.800 | 5/5 |
| E5_retrieved:E5-D | 5 | 0.600 [0.200, 1.000] | 0.800 | 3/5 |
| G2 | 18 | 0.389 [0.167, 0.611] | 0.333 | 16/18 |
| G3 | 18 | 0.444 [0.222, 0.667] | 0.389 | 13/18 |
| G4 | 18 | 0.500 [0.278, 0.722] | 0.444 | 14/18 |

Paired tests on AI labels (exact McNemar):
- E3_qwen7b F vs B: n=50, F-only 10, B-only 7, p = 0.6291
- E3_gemini35 F vs B: n=13, F-only 2, B-only 1, p = 1.0000
- E6 G4 vs G2: n=18, G4-only 8, G2-only 6, p = 0.7905
- E6 G4 vs G3: n=18, G4-only 3, G3-only 2, p = 1.0000
- E6 on all 50 questions (AI labels): runs/E6/E6_summary_qwen7b.csv (G4 vs G0..G3, McNemar p >= 0.22).
- Validation: human vs AI kappa 0.846 (4-label), 0.905 (correct vs not), n=232; advisor-required Human Strict Accuracy and paired tests on human labels are in the sections below.

## Inter-annotator agreement (original labels, before adjudication)

| Round | n | agreement | kappa 4-label | kappa correct-vs-not |
|---|---|---|---|---|
| sample60 | 60 | 0.817 | 0.725 | 0.794 |
| rest132 | 131 | 0.771 | 0.633 | 0.756 |

Human (final) vs LLM grader: agreement 0.897, kappa 0.846 (n=232); correct-vs-not kappa 0.905

## Per configuration (final labels)

| config | n | Human strict acc [95% CI] | ALR | CF (items) |
|---|---|---|---|---|
| ALL | 232 | 0.448 [0.388, 0.513] | 0.224 | 0.647 (174) |
| E3_gemini35:B | 13 | 0.769 [0.538, 0.923] | 0.000 | 0.786 (12) |
| E3_gemini35:F | 13 | 0.846 [0.615, 1.000] | 0.000 | 1.000 (13) |
| E3_qwen7b:B | 50 | 0.340 [0.200, 0.480] | 0.340 | 0.375 (46) |
| E3_qwen7b:F | 50 | 0.460 [0.320, 0.600] | 0.140 | 0.623 (44) |
| E5_gold:E5-A | 8 | 0.375 [0.000, 0.750] | 0.250 | 1.000 (2) |
| E5_gold:E5-B | 8 | 0.250 [0.000, 0.625] | 0.500 | 1.000 (2) |
| E5_gold:E5-C | 8 | 0.250 [0.000, 0.625] | 0.500 | 1.000 (2) |
| E5_gold:E5-D | 8 | 0.375 [0.125, 0.750] | 0.625 | 1.000 (2) |
| E5_retrieved:E5-A | 5 | 0.600 [0.200, 1.000] | 0.200 | 0.000 (1) |
| E5_retrieved:E5-B | 5 | 0.200 [0.000, 0.600] | 0.600 | 1.000 (1) |
| E5_retrieved:E5-C | 5 | 0.800 [0.400, 1.000] | 0.000 | 1.000 (1) |
| E5_retrieved:E5-D | 5 | 0.800 [0.400, 1.000] | 0.000 | 1.000 (1) |
| G2 | 18 | 0.333 [0.111, 0.556] | 0.056 | 0.710 (14) |
| G3 | 18 | 0.389 [0.167, 0.611] | 0.333 | 0.667 (16) |
| G4 | 18 | 0.444 [0.222, 0.667] | 0.111 | 0.657 (17) |

## E3 Qwen by stratum

| arm, stratum | n | acc [95% CI] | ALR | CF |
|---|---|---|---|---|
| B G1 | 30 | 0.300 [0.133, 0.467] | 0.333 | 0.385 (27) |
| B G2 | 7 | 0.714 [0.429, 1.000] | 0.143 | 0.200 (7) |
| B G3 | 13 | 0.231 [0.000, 0.462] | 0.462 | 0.500 (12) |
| F G1 | 30 | 0.533 [0.367, 0.700] | 0.067 | 0.630 (26) |
| F G2 | 7 | 0.429 [0.143, 0.714] | 0.143 | 0.833 (7) |
| F G3 | 13 | 0.308 [0.077, 0.538] | 0.308 | 0.474 (11) |

## Paired tests (same question, correct vs not; exact McNemar, two-sided)

- E3_qwen7b F vs B: n=50 pairs, F-only 13, B-only 7, p = 0.2632
- E3_qwen7b F vs B G1: n=30 pairs, F-only 10, B-only 3, p = 0.0923
- E3_qwen7b F vs B G2: n=7 pairs, F-only 1, B-only 3, p = 0.6250
- E3_qwen7b F vs B G3: n=13 pairs, F-only 2, B-only 1, p = 1.0000
- E3_gemini35 F vs B: n=13 pairs, F-only 2, B-only 1, p = 1.0000
- E6 G4 vs G2: n=18 pairs, G4-only 6, G2-only 4, p = 0.7539
- E6 G4 vs G3: n=18 pairs, G4-only 3, G3-only 2, p = 1.0000
- E6 G3 vs G2: n=18 pairs, G3-only 5, G2-only 4, p = 1.0000

E5 paired tests use all 320 human-graded rows: see E5/human_grading_20261128/scored/E5_rescore_report.md.

## Sensitivity: rest132 AI-adjudicated items replaced by one annotator

- An: E3_qwen7b F 0.440 vs B 0.340; F-only 11, B-only 6, p = 0.3323
- An: E6 G4 0.556 vs G2 0.333; G4-only 7, G2-only 3, p = 0.3438
- An: E6 G4 0.556 vs G3 0.444; G4-only 4, G3-only 2, p = 0.6875
- reviewer2: E3_qwen7b F 0.440 vs B 0.340; F-only 13, B-only 8, p = 0.3833
- reviewer2: E6 G4 0.389 vs G2 0.333; G4-only 6, G2-only 5, p = 1.0000
- reviewer2: E6 G4 0.389 vs G3 0.389; G4-only 4, G3-only 4, p = 1.0000
