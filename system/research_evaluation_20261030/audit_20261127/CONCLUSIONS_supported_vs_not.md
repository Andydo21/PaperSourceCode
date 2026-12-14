# Audit of E5, E6, E7 and E9: what the results support (2026-11-27)

The audit was done by an AI assistant (Claude). The first author read it and accepted its findings. It is not a human annotation, and no label was set to "verified" or "agreed" during the audit. The numbers come from `final_verified_results.csv`, which lists the source file of each one.

## A. Claims the results support
1. **On E6, G4 selects fewer sources than G2 at about the same required-evidence recall:** 0.950 vs 0.952, with 36.6% fewer sources and 32.3% fewer tokens.
   - These are exact evidence-level measurements.
   - The rerun reproduces the original selection on all 50 questions.
2. **On E6, graph traversal itself is cheap.** Mean time is 2–12 ms for both G2 and G4.
   - Most of G2's time is token counting for the budget check.
   - Most of G4's time with the live reranker is the reranker call, 2.7 s per question.
3. **On E9, reference edges are traversed at retrieval time.** Target recall rises from 0.590 to 0.782 (15–0, p = 6×10⁻⁵).
   - This only shows that the edges are used. See C4.
4. **The numbered-link counts in E9 are exact**, for R0–R2 on identical OCR blocks.

## B. Claims the results do not support; keep these as negative or null results
1. **"Full Pods beat the flat baselines on unseen hierarchical tables" (E5).** The test set gives a tie:
   - D vs A, B and C: every p ≥ 0.5; at most 4 of 40 questions are discordant.
   - On merged and multi-level tables (gold), D loses 2–0 to B.
   - Causes:
     - a ceiling effect;
     - 22 of 40 test questions have no structured grid;
     - a misaligned OCR grid (FANUC SR-6iA) misleads Pods.
   - D also costs 1.4× (gold) to 2.1× (retrieved) the tokens of A.
2. **"Full Pods are more accurate than flat-chunk RAG" (E3 via E7).** With LLM grades, F beats B 0.48 vs 0.40 (p = 0.48). The difference is not significant.
3. **"G4 answers better than G2 or G3" (E6 via E7).** The difference is not significant (0.556 vs 0.389, n = 18, p = 0.55).
4. **"G4 expansion takes about 3.1 s vs 0.18 s for G2" (old E6 latency).** This is not a fair comparison:
   - it came from a single run;
   - the G4 timing includes live reranker HTTP and a 25–37 s model load;
   - G2 never calls the reranker.
   - Replace it with the component table in `runs/E6_latency_audit_20261127/`.
5. **"R3 removes 87.2% of noise links" and "R3 eliminated 10/10 false positives with 10 calls" (E9).**
   - 63 of the 188 confirmations were API errors that the code counted as rejections.
   - Of the 10 pairs on the 4 gold documents, 8 were real rejections and 2 were errors.
   - The code is now fixed.
   - **Update 2026-11-28:** the 9 MMLB-08 pairs were re-run with a valid key (0 errors) and all 9 were rejected. The "10/10 in 10 calls" claim on the 4 gold documents is therefore supported by a valid run.
   - **Full re-run 2026-11-28** (188 pairs, 189 requests, 0 errors):
     - R3 keeps **41** uncertain links and removes 147, i.e. **78.2%**, not 87.2%. Over 5 cold runs it keeps 41/42/45/45/41 (mean 42.8, **−77.2%**), 0 errors, gold 10/10 every run; per request mean 1.24 s, median 1.17 s, P95 1.66 s (752 requests). 16 of the 63 old errors were real "yes".
     - Verdicts are stable: 124/125 old valid verdicts are repeated.
     - The 4 gold documents again give 10/10 rejected.
   - Cost: 1.18 s per confirmation request; 45,874 prompt + 8,962 completion tokens in total. R2 costs 2.0 s warm (embedding 1.78 s, linker 0.25 s) and 26 s on a cold model load.
6. **"R3 confirmation costs 0.2 ms."** This is the time of dictionary lookups on a warm cache, not the cost of a confirmation.

## C. Claims that still lack evidence
1. **Every "human" or "verified by both authors" claim for E5, E6, E7 and E9.** No human labels exist yet:
   - E7: both annotator sheets are empty;
   - E5: the 60 gold tuples were drafted by AI and checked automatically only;
   - E9: the 110 gold mentions were drafted by AI.
2. **Cohen's κ between humans.** It cannot be computed yet. The reported κ values are between LLM graders.
3. **The E5 test protocol.** The test split was run before the two-person gold review that EXP.docx requires.
4. **That reference edges improve question answering (E9).** The query-impact test is circular:
   - each query is the text of the block that holds the reference;
   - the target is the block that the same edge points to.
   - Real questions are needed.
5. **That uncertain references help in E6.** E6 passes no confirmer, so G4 rejects every `REFERENCES_UNCERTAIN` edge.

## D. Reproducibility fixes made during the audit
- **E7:** evidence ids are masked to `S1…Sn` in the annotator sheets (`e7_human_eval.py mask`). Before, the flat-chunk ids revealed arm B.
- **E9:** a failed confirmation is no longer cached as "no". It is now counted apart (`confirm_errors`), together with HTTP requests, cache hits and tokens.
- **Token counting:** a missing `tokenizers` package now raises a warning. Before, it silently switched to a char/4 estimate, which changed G2's selection on 17/50 questions. The exact runs need the Python 3.10 environment that has `tokenizers` 0.23.1.
- **New latency modes** that do not overwrite the original logs:
  - `e6_adaptive_graph --latency-repeats N [--use-live-reranker]`;
  - `e9_run_live_mmlb latency <out> N`.
- **Original logs:** all kept. The renamed E7 files are listed in `runs/E7/E7_PROVENANCE.md`.

## E. Still to do
1. Two people label E7 (232 items), the E5 gold (60 questions) and the E9 gold (110 mentions) independently, starting from blank sheets. Then run adjudication and recompute the metrics.
2. Fix the paper text (list in `PAPER_FIX_LIST.md`).
3. Optionally: real questions for E9, and a Pods fallback tuned on E5 dev and tested on a new set.
