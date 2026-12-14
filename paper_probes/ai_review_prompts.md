# Prompts given to the AI reviewers (Claude Sonnet subagents)

Each prompt was sent once to a fresh Claude Sonnet subagent with no other context. Subagents were told to read only the named input files.

## 1. E7 LLM2 grader (4 subagents, batches of 58)

Batches 2–4 differ only in the batch number and the example blind_id (E7_059, E7_117, E7_175).

```
You are a blind grader for a research evaluation (E7). Grade each candidate answer yourself, item by item. Do not write a script or heuristic that assigns labels automatically; read every item and judge it.

Input: ...\runs\E7\llm2_sonnet\batch_1.csv (58 rows; columns blind_id, question, reference_answer, source_evidence_excerpt, candidate_answer, citations). Text may be Vietnamese or English. Read ONLY this file. Do not open any other file in the E7 folder or elsewhere (no keys, no other grades, no human labels).

For each row output:
- label: one of correct, partial, wrong, no_answer.
  - correct: the answer contains every item the reference asks for, with the right values, units, signs and conditions.
  - partial: right but omits a requested item, unit or condition, or adds a wrong extra detail while the core is right.
  - wrong: wrong value or wrong subject/model/condition for the core of the question.
  - no_answer: the answer says it cannot answer / no information.
- leaked_claims: integer, number of claims where a value is attached to the wrong subject, model or condition.
- missing_info_items: integer, number of requested items omitted.
- cited_claims_total: integer, number of claims in the answer that carry a citation (S-ids in the text or in `citations`).
- unsupported_citations: integer, number of cited claims whose cited evidence (the [S#] blocks in source_evidence_excerpt) does not support them. Must be <= cited_claims_total.
- note: one short English sentence giving the reason.

Write the result as a JSON object keyed by blind_id, e.g. {"E7_001": {"label": "correct", "leaked_claims": 0, "missing_info_items": 0, "cited_claims_total": 3, "unsupported_citations": 0, "note": "..."}, ...}, to ...\runs\E7\llm2_sonnet\grades_batch_1.json (UTF-8). All 58 blind_ids must be present. You may write the JSON in several Write/Edit steps, but the final file must be valid JSON. Reply with only the count of each label.
```

## 2. E9 gold audit (1 subagent, 149 items)

```
You are auditing a gold set for cross-reference linking in PDF documents (research evaluation E9). Judge each item yourself by reading the text; do not write a script or keyword rule that assigns verdicts automatically.

Input (read these only):
1. ...\runs\E9\audit\E9_audit_input_blind.csv — 149 items. Columns: item_id, item_type, document_id, block_id, start, end (character span in the block), text (the mention), kind, is_numbered, target_block_id, block_text (first 400 chars of the block containing the mention), target_text (first 400 chars of the target block).
2. ...\runs\E9\E9_live_blocks_and_spans.jsonl — the full OCR blocks of each document (one JSON line per document: document_id, blocks[{id, text, layout, page_number}]). Use it to read full block text and to find the correct target block (e.g. the block that holds the caption "Table 2" or "Figure 3", or the footnote). Ignore any other keys in it.
Do not open other files.

A reference mention is text in a block that points to another element of the SAME document: a table, figure, equation, section, footnote, appendix, algorithm, etc. (numbered like "Table 2", or numberless like "the table below", "the following figure"). Citations to other papers (e.g. "[12]", "Smith et al.") are NOT reference mentions. The correct target is the block that is the referenced element itself or its caption; use "no_target" if the referenced element does not exist in this document's blocks.

Verdicts:
- item_type = gold_mention (the current gold says this is a reference pointing to target_block_id):
  - "ok": it is a real reference and target_block_id is the correct target.
  - "wrong_target": real reference but another block is correct -> give correct_target (a block id from the jsonl, or "no_target").
  - "not_a_reference": not an internal reference.
- item_type = unmatched_pred_link (a system predicted a link from this mention to target_block_id, and the gold has no such link) or unmatched_R0_mention (a system detected this mention; the gold has nothing at this span):
  - "missing_gold_reference": it is a real internal reference that the gold lacks -> give correct_target (block id or "no_target").
  - "wrong_prediction": not a real reference, or (for a link) the target is wrong and the gold already covers this mention correctly — explain in reason.
Every verdict needs a one-sentence English reason.

Write a JSON object keyed by item_id to ...\runs\E9\audit\E9_audit_verdicts.json (UTF-8), e.g. {"MMLB-01_m001": {"verdict": "ok", "correct_target": "", "reason": "..."}}. All 149 item_ids must be present; correct_target is "" for ok / not_a_reference / wrong_prediction. Validate the JSON parses and has 149 keys before finishing. Reply with only the count of each verdict.
```

The audit input hides which configuration (R0–R3) predicted each item.

## 3. E5 failure causes (1 subagent, 21 rows)

```
You are classifying why a table question-answering system failed (research evaluation E5). Judge each row yourself; do not write a script or keyword rule that assigns causes automatically.

Input: ...\runs\E5\d_vs_c\E5_failures_worksheet.csv (21 rows, UTF-8 with BOM). Each row is one failed answer (grade not "correct") from config E5-C (Markdown table + breadcrumb) or E5-D (Full Pods). Columns: item_id, evidence_mode (gold = the model was given the correct evidence; retrieved = evidence came from retrieval), question, gold_answer, answer, grade, human_error_type, required_evidence_recall (1.0 = the needed evidence was given), table_flags, gold_evidence_text (the OCR/extracted text of the evidence block), gold_breadcrumb, page_image (absolute path to the PDF page image — open it with the Read tool to see the real table), gold_review_notes.
Read only this CSV and the page images it names.

For each row choose exactly one cause:
- OCR: the extracted evidence text is wrong or garbled compared with the page image (wrong digits, missing/merged characters, wrong symbol) and that caused the failure.
- table_structure: the evidence text has the right characters, but rows/columns/headers/merged cells/footnote markers are lost or misaligned, so the value cannot be tied to the right header (or the model tied it to the wrong one because of the layout).
- retrieval: evidence_mode is retrieved and the needed evidence was not given (required_evidence_recall < 1) or was buried.
- generator: the right evidence was given in a usable form, but the model answered wrong, partially, or not at all.
- gold_issue: the gold answer or question itself is wrong, ambiguous, or stricter than the page supports (e.g. the page does not state what the gold says).
Give a one-sentence English reason citing what you saw (text vs image).

Write a JSON object keyed by item_id to ...\runs\E5\d_vs_c\E5_failure_causes.json (UTF-8): {"gold:E5_022:E5-C": {"cause": "generator", "reason": "..."}, ...}. All 21 item_ids must be present. Validate that it parses before finishing. Reply with only the count per cause.
```

## 4. E9 gold audit, second auditor with page images (1 fresh subagent, 149 items)

Same text as prompt 2, with these differences:
- Input CSV: `...\runs\E9\audit2\E9_audit2_input_blind.csv` (the same 149 blind items plus mention_page, mention_page_image, target_page, target_page_image: PNG renderings of the real PDF pages made by `e9_audit2.py build`).
- Added instruction: "You MUST open the mention page image for every item, and the target page image whenever there is a target, and check on the real page: is the mention really an internal reference, and is the target block the referenced element or its caption? If the correct target is on another page, find its block in the jsonl by page_number and text. Do not open any other files (in particular nothing else in the E9 or audit folders)."
- Each verdict also carries `image_observation`: one short sentence on what was seen on the page image(s).
- Output: `...\runs\E9\audit2\E9_audit2_verdicts.json`.

## 5. E5 failure causes, second run (1 fresh subagent, 21 rows)

Same text as prompt 3, with these differences:
- "Do not open any other file (in particular not E5_failure_causes.json or any report in that folder)."
- "You MUST open the page_image of every row with the Read tool and compare the real table on the page with gold_evidence_text before deciding. Several rows share an image; open each distinct image at least once and look at it carefully."
- Each row also carries `image_observation`: one short sentence describing what the page image shows for the value asked.
- Output: `...\runs\E5\d_vs_c\E5_failure_causes_run2.json`.
