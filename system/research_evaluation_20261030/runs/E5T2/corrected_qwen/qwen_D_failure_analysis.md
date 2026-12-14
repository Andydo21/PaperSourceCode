# E5T2 retrieved, Qwen 7B: why Full Pods (D) does not beat C

**Scope.** The 26 questions where Gemini flash-lite answered correctly from the same Full Pods prompt but Qwen 7B did not.

**Same input for both models:**
- same 75 questions and evidence;
- same pods render with graph links;
- same grader (flash-lite, LLM-only).

**Who classified.** Claude (AI) assigned each category by reading the question, the gold answer, the Qwen answer and the grader rationale. This is not human-verified. Per-question data: `qwen_D_failures_classified.csv`.

| Category | n | Structure flag | C correct on same question |
|---|---|---|---|
| Wrong cell: right subject, value from a neighbouring row/column (e.g. 703 vs 901, −83 vs −85, 70.4 vs 74.3) | 9 | MLH 7, MC 1, FN 1 | 2 (E5T2_019, _062) |
| Wrong subject: value of a sibling model/variant row (e.g. E3Z-D62/D67 vs E3Z-D81/D86) | 5 | MC 3, MLH 1, FN 1 | 0 |
| Dropped second part, condition or footnote (answers only the first value) | 10 | FN 10 | 1 (E5T2_095) |
| Surface: missing unit, last character dropped | 2 | MLH 2 | 0 |

**Reading.**
- **Table reading (14/26).** In 14 of 26 cases Qwen picked the wrong cell or the wrong row. The value it gave sits in the table, next to the gold value. The pods give the header path, scope and links, but the 7B model does not keep row/column alignment across a long prompt (D has 4,230 prompt tokens, C has 2,674).
- **Footnote questions (10/26).** All 10 dropped-condition cases are footnote questions. Qwen gives a one-value answer and leaves out the footnote/condition that Gemini states. This is instruction following (answer every part), not missing evidence.
- **C has the same weaknesses.** C fails on 23 of these 26 questions as well. So D and C tie at .320, with 3 discordant questions each way.
