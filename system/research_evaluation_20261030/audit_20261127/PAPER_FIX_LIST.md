# Sentences to fix in `paper_journal/latex/main.tex` (line numbers as of 2026-11-27)

This file is a list only. `main.tex` itself was not edited, so the Overleaf copy is not overwritten. Evidence for each fix is in `CONCLUSIONS_supported_vs_not.md`.

| Line | Current claim | Problem | Suggested fix |
|---|---|---|---|
| 38, 513 | "rejecting 10/10 numberless false positives in 10 calls" | In the original run, 2 of the 10 pairs were API errors counted as rejections | **Re-measured 2026-11-28:** the 9 MMLB-08 pairs were sent to Gemini again with a valid key (0 errors, 11.9 s), and all 9 came back "no"; the MMLB-16 pair was already a real "no". The claim is now supported. Cite `runs/E9_latency_audit_20261127/E9_partial_confirm_cache_MMLB08_20261128b.json` and say the confirmation was re-run after an API-error fix. |
| 508 | "filtered 188 uncertain candidates down to 24 (−87.2% noise)" | 63 of 188 were API errors | **Re-measured 2026-11-28** (all 188 pairs, 0 errors): "R3 kept 41 of 188 uncertain candidates (−78.2%)". Verdicts are stable at temperature 0: 124/125 old valid verdicts are identical. Source: `runs/E9_latency_audit_20261127/`. Also update the 224 total-links figure: 200 numbered + 41 = 241. |
| new | (no latency in the paper yet) | — | If a cost is reported: 1.18 s per confirmation request (Gemini API), ~243 prompt + 47 completion tokens per pair, 189 requests for 188 pairs. Exclude the 570 s free-tier throttle wait. |
| 510, 543 | "110 verified gold mentions … verified by both authors" | The gold was drafted by AI; no human review is recorded | "AI-drafted gold, pending two-annotator review" (or the real result after the review) |
| 65, 661 | "two-reviewer-verified blinded audit (E7) … verified by two human reviewers" | The `agreed` columns were auto-filled by the AI agent; the labels are Gemini Neon LLM grades | "blind LLM grading (Gemini); independent human evaluation pending" |
| 597, 602, 615, 642 | E5 "two-reviewer-verified questions", "blind grades verified by both authors" | The flags were set without a review, and the test split was run before the gold review | "AI-drafted, automatically source-checked questions; LLM-graded" + say that the test split preceded the gold review |
| 697, 710 | E6 "blind-graded and verified by both authors" | LLM grades only | "blind LLM grading" |
| 1155–1157 | AI declaration: "all E5 questions, E7 blind grades, and E9 gold annotations were subsequently reviewed and approved by both authors" | No per-item human review exists | State what was done: AI drafted and graded; the authors read the audit; human annotation pending or done (once it is done) |
| 322 | "the target of a `REFERENCES_UNCERTAIN` candidate is admitted only if the generator confirms" | True for the system, but in E6 no confirmer was passed, so G4 rejected every uncertain edge | Add: "in E6 the confirmer is disabled, so uncertain edges are never admitted" |
| E5 results paragraph | (check how the tie is presented) | On test, D ties A/B/C (all p ≥ 0.5) and loses 2–0 to B on merged/multi-level tables | Report it as a null/negative result with the grid-error cause (FANUC SR-6iA) and the token cost |
| E9 query-impact sentences (38–40, 543b) | "+19.2 pp target recall" presented as retrieval benefit | The test is circular: the query is the text of the block that holds the reference | Phrase as "reference edges are reachable at retrieval time"; do not claim a QA gain |

After the two-person annotation, replace every "pending" with the real human numbers (κ, accuracy, ALR, citation faithfulness) produced by `e7_human_eval score`.
