# G4 on E5 test and E5T2 (post hoc, exploratory) - written 2026-12-27 before any output of this run

- Why: G4 was evaluated only on the 50 DENSO questions (E6, R3). The author asked to try it on E5 and E5T2.
- Status: post hoc and exploratory. Both question sets have already been used with the other systems. Results are reported whichever way they go.
- Questions: E5 test (40, E5_gold_evidence_ocrfix_20261213.jsonl) and E5T2 (75, frozen_20261213). Nothing is tuned: G4 thresholds as in E6/R3.
- Arms: C = seeds only, Markdown+breadcrumb (existing answers); D = seeds + typed one-hop, Full Pods (existing answers);
  G = the same seeds + G4, Full Pods render, under D's evidence-token budget for that question (the R3 rule). Only G is generated.
- Reranker gate: live bge-reranker-v2-m3 on candidates outside the retrieved pool (as R3).
- Step 1 (no LLM): required-evidence recall, regions, evidence tokens, G vs D and G vs seeds.
- Step 2: answers with the generators of the existing D runs (Qwen2.5-VL-7B when the server is up; Gemini), same prompt, schema, temperature 0.
- Grading: gemini-3.5-flash-lite with the existing prompt of each set (label set L). Self/same-vendor grades for Gemini generators.
- Main comparison: strict accuracy G vs D per generator and question set, exact McNemar two-sided; secondary: G vs C, tokens, leakage.
  Non-significance is not read as equivalence.

## Harness fix before any answer was generated (2026-12-27)
- First evidence build (discarded): live graph leaves had document_id `contract-version-N`, frozen seeds had the datasheet id, so G4's
  same-document check rejected every neighbour not already in the frozen records (145 on E5, 282 on E5T2). Fixed in the build script; G4 itself unchanged.
  Recall of the discarded build: E5 G .900 vs D .900; E5T2 G .867 vs D .867.
- The gate scores the candidate body text only, as in E6/R3; production retrieval scores heading path + text.

- Rendering fix, before any answer was stored: live leaves carried original_name/run fields that the frozen records lack, which would have split one datasheet into two source headers. The answer script drops these fields.
