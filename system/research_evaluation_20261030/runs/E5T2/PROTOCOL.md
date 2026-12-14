# E5-T2: structure-dependent table test set (pre-registered 2026-11-28)

This protocol is written before any E5-T2 question exists and before any E5-T2 run. It must not change after drafting starts. Every deviation is logged below with its date and reason.

## Why
E5 (40 test questions) gave a null result:
- 22 of the 40 questions sit on grids that carry no header or span structure;
- the `footnotes` flag marked tables, not answers: at most 2 of the 10 flagged answers depend on a footnote;
- the formats tie on 33–36 of the 40 questions.

E5-T2 asks the narrower question that E5 could not answer: **when the answer depends on table structure, do Hierarchical Evidence Pods (E5-D) answer better than Markdown + breadcrumb (E5-C) and flat header-path (E5-B)?**

## Data
- **Documents:** the 11 PDFs in `runs/E5/documents_extra/`, which no E5 split has used. They were downloaded with the E5 corpus, and their source URLs and SHA-256 are in `runs/E5/E5_downloaded_audit.json`.
- **Table pages:** chosen with PyMuPDF `find_tables`, which is independent of our pipeline.
- **Strata.** Each question belongs to exactly one stratum. The stratum names the structure that the answer depends on.
  - **MC, merged cells:** the answer cell sits under a row-group label that spans several rows. The question names that label, and without it the row would be ambiguous.
  - **MLH, multi-level headers:** the answer column is identified only by a parent header together with a child header. Example: "Max speed / J2".
  - **FN, footnote:** the correct answer, or a condition the answer requires, is given in a footnote linked by a mark in the table.
- **Target:** 20 kept questions per stratum, 60 in total. About 90 are drafted, so that review can drop the ones that fail.

## How questions are made
1. **Drafting.** `gemini-3.5-flash-lite` drafts the questions from the **rendered page image** at temperature 0, with one fixed prompt. It does not see Surya OCR, the cell grid, or any pod. This keeps the gold independent of the structure that E5-D renders.
2. **Draft record.** Each draft records:
   - question, answer, unit, condition;
   - stratum;
   - `structure_needed`: the label, parent header or footnote the answer depends on;
   - `why_flat_fails`: why reading the row alone would give a wrong or ambiguous answer;
   - page.
3. **Human review.** Two people review every draft against the PDF, independently, with blank sheets. Each answers:
   - answer correct?
   - does it really depend on `structure_needed`?
   - unambiguous?
   - is the stratum right?
   
   A question is kept only if both reviewers say yes to all four, or if a disagreement is resolved by adjudication, with the reason recorded. No AI label is shown to the reviewers.
4. **Gold evidence.** Gold evidence ids are mapped after ingest, by page and bbox overlap with the table region. The reviewers confirm the mapping.
5. **Freeze.** The kept set is frozen with a SHA-256 hash **before** any E5-T2 run.

## Systems and runs (fixed now)
- **Formats:** E5-A, E5-B, E5-C, E5-D, exactly as in E5. Code `evaluation/runners/e5_unseen_tables.py`; the code hash is recorded at freeze time.
- **Ingest:** the same pipeline and settings as E5 (`e5_ingest_unseen.py`), into the isolated E5 company.
- **Evidence modes:** gold, and retrieved (the same hybrid retrieval as E5).
- **Generators:**
  - Qwen2.5-VL-7B-Instruct-AWQ, primary, temperature 0;
  - `gemini-3.5-flash-lite`, secondary.
- **Grading:** a blind LLM grader as in E5, then the two-human E7 procedure on all items. Strict accuracy, ALR and prompt tokens are reported.
- **No change** to the pipeline, renderers, prompts or retrieval between this protocol and the run. If Pods must be improved, the change is developed on the E5 dev split only, and the result is reported as a new configuration next to the frozen one.

## Analysis (fixed now)
- **Primary:** E5-D vs E5-C, and E5-D vs E5-B, on all 60 questions, gold mode, Qwen 7B. Exact McNemar test, Holm correction over these 2 tests, α = 0.05.
- **Secondary:** the same comparisons per stratum (MC, MLH, FN), in retrieved mode, with Gemini, and D vs A. These are reported without being used for the claim.
- **Power caveat, stated in advance:** with 60 questions, a significant McNemar result needs about 10 discordant pairs or more, split at least about 9 to 1. A tie or a small difference is reported as it is.
- **All results are reported, including negative ones.**

## Deviations log
- 2026-11-28, **AI pre-screen added** before the human review, at the user's request. Claude checked all 82 drafts against the rendered page images.
  - Result: 45 keep, 3 weak, 34 reject. The reasons are in `E5T2_ai_prescreen.csv`.
  - The reject reasons:
    - the answer does not depend on structure (a unique key, or identical values in the competing column);
    - the question asks for the footnote text itself;
    - the question is ambiguous;
    - the answer is wrong (3).
  - Rejected drafts are left out of the human sheets. The AI verdict is not shown to reviewers.
  - This step does not replace either human reviewer.
- 2026-11-28, **stratum gap.** The kept drafts are MC 20, MLH 16, FN 7, plus 2 that depend on heading scope. FN and MLH are short of 20, so more pages will be drafted with the same prompt after the Gemini daily quota resets (seed unchanged; next pages per document).
- 2026-11-28, **second drafting round** with the same prompt and seed, up to 24 pages per document, covering all 166 table pages. It gave 61 more drafts (143 in total).
  - AI pre-screen of all 143 drafts: 80 keep, 7 weak, 56 reject.
  - Kept drafts by stratum: MLH 41, MC 27, FN 7, heading scope 5.
  - FN cannot reach 20, because these 11 documents have few table values whose meaning depends on a footnote, and the drafter mostly asked for the footnote text itself.
  - Decision, made before any run: the primary analysis stays on all kept questions. FN (n < 20) is reported as exploratory only. No question is written by the analysts.

- 2026-11-28, **AI edit pass** at the user's request ("để nó viết, sau Claude chỉnh lại"). Gemini stays the drafter. Claude (AI) edited 23 kept drafts against the page images, and the edits are in `E5T2_claude_edits.csv`. The original drafts are unchanged in `E5T2_drafts.csv`.
  - Kinds of edit:
    - the answer is copied exactly as printed (±, units, 470/25);
    - duplicated units are removed;
    - an answer is completed with the footnote condition the question asks for;
    - a non-existent model name is fixed;
    - a wrong stratum is fixed;
    - 4 weak drafts (012, 060, 110, 121) are rewritten so that they depend on structure, and promoted to keep.
  - The review sheets show the edited wording. The reviewers verify that wording against the PDF; they are not told which drafts were edited.
  - This step changes the wording only. It does not replace either human reviewer, and every kept question still needs both reviewers' yes.
  - This relaxes the earlier rule "no question is written by the analysts": 4 questions were reworded by the AI assistant, and none was written from scratch. The paper must say so.
- 2026-11-28, **footnote-targeted drafting round** for FN.
  - Same model and temperature, a second fixed prompt (`FN_PROMPT` in `e5t2_draft.py`).
  - Pages: the 52 table pages whose PyMuPDF text has footnote-style lines.
  - IDs `T2F_###`; output `E5T2_drafts_fn.csv`.
  - The drafts get the same AI pre-screen, AI edit pass and two-human review.
- **Bias note, fixed before any run:** Gemini drafted the questions and is also the secondary generator. Gemini results on E5-T2 are reported with this caveat, and only Qwen (primary) is used for the claim.
- 2026-11-28, **FN round result.**
  - Drafts: 62 (`E5T2_drafts_fn.csv`).
  - AI pre-screen on the page images: 15 keep, 1 weak, 46 reject.
  - Most rejects:
    - the question asks what a footnote defines (CRC class, ATEX on a column header, "terminal connector supplied");
    - duplicates;
    - 2 have wrong answers.
  - 15 kept drafts were edited (`E5T2_claude_edits.csv`, 38 edits in total).
  - The review sheets now hold 103 drafts: MLH 47, MC 29, FN 25, heading scope 2. Strata are as drafted unless edited, and the reviewers check them.
- 2026-11-28, **page-subset ingest** at the user's request, because a full ingest would take about 5 more hours.
  - **Full documents:** 5 documents had already finished full ingest (FANUC CRX, UR3e, Epson LS3, Infineon IKW40N120, Omron NX1P2), and they stay as full documents.
  - **Page subsets:** the other 6 are ingested as page-subset PDFs that hold only the pages with a draft in the review sheet. There are 38 pages instead of 377. The files are in `documents_pages/`, and `page_map.json` maps subset pages back to original pages.
  - **Contract codes:** subset documents use codes ending in `-P`. The stopped full ingest of Omron E3Z (run 311) is left unfinished and is not used.
  - **Effect:**
    - Gold mode is unchanged.
    - Retrieved mode searches fewer distractor pages in these 6 documents, so retrieved results are easier than in E5. They are reported as secondary only, with this caveat.
    - The primary test (gold mode) is unaffected.
- 2026-11-28, **gold mapping and the extraction-failure subgroup.** These are fixed before any run, and the user agreed to them.
  - **Mapping.** Gold evidence was mapped automatically by `evaluation/runners/e5t2_gold.py` (v3).
    - The table leaf on the question page is the one that holds the answer value. An unresolved table is located through its retained OCR text, but its evidence keeps the pipeline output, which is empty.
    - For FN, the footnote leaf is added.
    - Retrieved mode uses live `retrieve_hybrid`, top 12.
  - **Coverage.** In 91 of 103 drafts, the gold leaves contain at least half of the answer tokens.
  - **12 drafts are pipeline extraction failures.** The answer region is right, but the pipeline output does not contain the answer:
    - 10 sit on tables marked `unresolved`, where the cross-check of the grid failed and the pipeline emptied the table text: CRX, E3Z p7 and p10, Festo p38 and p44.
    - 2 had a part number misread by cell OCR: Festo p27 and p36.
  - **Decision.**
    - These drafts stay in the set. They are a real system failure and hit all four formats equally.
    - They are reported as a separate "extraction failed" subgroup.
    - The primary test uses all kept questions.
    - A secondary analysis excludes the extraction-failed subgroup.
    - The pipeline is not changed on this test set. Emptying the text of unresolved tables is reported as a limitation.
  - **Review.** The mapping is in `E5T2_gold_mapping.csv`, and reviewers confirm it in the `reviewer_gold_ok` column.
