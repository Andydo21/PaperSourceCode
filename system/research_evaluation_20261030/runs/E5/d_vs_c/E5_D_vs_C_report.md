# E5: Full Pods (D) vs Markdown + Breadcrumb (C), per question

Source: stored human-graded test run (40 questions x 2 evidence modes). No re-run, no algorithm change, no tuning on test.
Error causes: assigned by an AI reviewer (Claude Sonnet) from gold evidence text and the page image; not human-verified.

| evidence | D win | D loss | tie, both correct | tie, both not correct |
|---|---|---|---|---|
| gold | 1 | 0 | 33 | 6 |
| retrieved | 0 | 0 | 36 | 4 |

Exact McNemar D vs C: discordant pairs only (gold 1/0, retrieved 0/0), p = 1.0 in both modes.

## Every question where D or C is not correct

| evidence | question | outcome | C | D | cause C | cause D | reason (D, else C) |
|---|---|---|---|---|---|---|---|
| gold | E5_022 | tie_both_not_correct | wrong | wrong | generator | generator | The text table is intact (Precision row: +-5.0 N / +-0.2 Nm, matching the image) but the model read the Force column instead of the Torque column. |
| gold | E5_031 | tie_both_not_correct | wrong | wrong | generator | generator | The legend text '● standard' is correct and matches the image; the model returned the word 'standard' instead of the symbol. |
| gold | E5_041 | tie_both_not_correct | wrong | wrong | table_structure | table_structure | Garbled multi-level header lets the model take 650 (Reach) as Max load capacity; the image shows load 6 in the column after Type. |
| gold | E5_042 | tie_both_not_correct | wrong | wrong | table_structure | table_structure | The OCR row of the SR-6iA table is misaligned with garbled Arabic-like headers, so 650 vs the J3 '210 mm' cell cannot be tied to the Reach header (image shows Reach=650). |
| gold | E5_043 | tie_both_not_correct | partial | partial | table_structure | table_structure | OCR merged mechanical weight and J1 range into '30 ±148' and the header is garbled, so the model could not separate 30 kg from the J1 value (image shows 30 and ±148 as separate columns). |
| gold | E5_044 | tie_both_not_correct | partial | wrong | table_structure | table_structure | OCR misaligned the J1-J6 columns (±7¢ from the J4 ±720 cell), so the model tied ±7 to J1 instead of ±148. |
| gold | E5_057 | D_win | partial | correct | generator | - | Text correctly gives 'Class 5 at ≤ 40%*' as on the image, but the model answered only 'Class 5', dropping the condition. |
| retrieved | E5_022 | tie_both_not_correct | wrong | wrong | generator | generator | Evidence was fully retrieved (recall 1.0) with a clean table, but the model picked the Force precision instead of Torque. |
| retrieved | E5_031 | tie_both_not_correct | wrong | wrong | generator | generator | Evidence with the '● standard' legend was given (recall 1.0) but the model answered with a legend word/footnote instead of the symbol. |
| retrieved | E5_043 | tie_both_not_correct | no_answer | no_answer | retrieval | retrieval | Required evidence recall was 0.0 so the weight cell was not given to the model, which correctly said it was not stated. |
| retrieved | E5_044 | tie_both_not_correct | no_answer | no_answer | retrieval | retrieval | Required evidence recall was 0.0 so the J1 motion-range cell was not given to the model. |

E5_041-E5_044 (FANUC SR-6iA spec table): the reviewer filed these as table_structure, but the extracted header text is also garbled, so OCR and structure are not separable there. All four fail for both C and D.

## Causes (failing rows)

| cause | C | D |
|---|---|---|
| OCR | 0 | 0 |
| table_structure | 4 | 4 |
| retrieval | 2 | 2 |
| generator | 5 | 4 |
| gold_issue | 0 | 0 |

## Second classification run (independent, page image mandatory)

A fresh Claude Sonnet subagent, blind to run 1, had to open every page image and record what it saw. Same cause on 20/21 rows. Both runs are AI.

| cause | run 1 | run 2 |
|---|---|---|
| OCR | 0 | 0 |
| table_structure | 8 | 8 |
| retrieval | 4 | 4 |
| generator | 9 | 8 |
| gold_issue | 0 | 1 |

Disagreement gold:E5_057:E5-C: run 1 generator (Text correctly gives 'Class 5 at ≤ 40%*' as on the image, but the model answered only 'Class 5', dropping the condition.) vs run 2 gold_issue (Text and page both show 'Class 5 at <= 40%*'; the question already states the 40% condition, so 'Class 5' is correct and gold (LaTeX string with the condition) is stricter than needed.) Image: UR16e Features: Cleanroom classification ISO 14644-1 row shows Class 5 at <= 40%* and Class 8 at 80%*.

## Gold labels still disputed (An first review vs reviewer2 re-review v6)

Reference answers are what the graders compared against; a missing unit in the reference never turns a correct answer wrong, because answers that add the right unit were graded correct.

| question | split | reference | An | reviewer2 | grades C (gold/retr.) | grades D (gold/retr.) | D and C differ here? |
|---|---|---|---|---|---|---|---|
| E5_001 | dev | 200 W | correct  | Correct ['value'] value: 200 | -/- | -/- | dev split, not scored |
| E5_018 | dev | ±0.1 mm | partial  | Partial ['value'] value: ± 0.1 | -/- | -/- | dev split, not scored |
| E5_024 | test | 33,5 kg (73.9 lbs) | correct ['unit'] | Correct   | correct/correct | correct/correct | no |
| E5_030 | test | ±60 max. deg. | partial ['condition', 'subject'] | Partial ['condition'] condition: 30 < θ ≤ 35 | correct/correct | correct/correct | no |
| E5_042 | test | 650 | correct  | Partial   | wrong/correct | wrong/correct | no |
| E5_043 | test | 30 | correct  | Partial   | partial/no_answer | partial/no_answer | no |
| E5_044 | test | ±148 | correct  | Partial   | partial/no_answer | wrong/no_answer | no |
| E5_046 | test | 12 | correct  | Partial   | correct/correct | correct/correct | no |
| E5_047 | test | \pm 0.08 | correct  | Partial ['value'] value: ± 0.08 | correct/correct | correct/correct | no |
| E5_048 | test | 1,440 | correct  | Partial   | correct/correct | correct/correct | no |
| E5_049 | test | 1.5 | correct  | Partial   | correct/correct | correct/correct | no |
| E5_057 | test | Class 5 at \leq 40\% | correct  | Correct ['condition'] condition: ≤ 40% velocity and payload | partial/correct | correct/correct | yes (dispute is about a tuple field, not used in grading) |
