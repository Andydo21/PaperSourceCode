# TechDatasheetQA v1.2.0

Question–answer pairs on 24 public industrial datasheets (robots, sensors, PLC, pneumatics, power semiconductors). Each question comes with the table structure its answer depends on, the source page, the evidence regions, and the verdicts of two human reviewers.

| Subset | Documents | Questions | Splits | What the answer depends on |
|---|---|---|---|---|
| `lookup` | 14 | 60 | dev 20 (4 documents), test 40 (10 documents) | mostly one table cell |
| `structure` | 10 | 75 | test | a multi-level header (`MLH`, 32), a footnote (`FN`, 24), a merged row-group label (`MC`, 14) or a section heading (`heading_scope`, 5) |

The PDFs are **not** included, and neither is any text copied from them, because the vendors hold the copyright. `fetch_documents.py` downloads them from the vendor URLs in `documents.csv` and checks each file against its SHA-256. If a vendor has changed a file, the script reports it, because page numbers, boxes and answers refer to the exact bytes listed.

The 135 question ids, questions and reference answers are the ones used in the related research article (HEP-RAG) and in v1.0. They are never changed. `validate_dataset.py` checks this with a fixed hash. For what changed between versions, see `CHANGELOG.md`.

## Files

### `documents.csv`
Columns: `document, file, subset, vendor, domain, title, pages, sha256, source_url`.

### `questions.csv`
One row per question.

**Question and answer**
- `question_id`: `E5_###` for lookup, `E5T2_###` for structure.
- `subset`, `split`, `stratum`.
- `document`.
- `page`: 1-based page index in the vendor PDF. This is not the page number printed on the page.
- `question`, `reference_answer`: the released, locked pair.
- `subject, attribute, value, unit, condition`: the parts of the answer.
- `structure_needed`, `why_flat_fails` (structure subset only): the label, header or footnote the answer depends on, and why reading the row alone fails.
- `n_evidence_regions`: the number of source regions the answer needs.
- `has_merged_cells, has_multi_level_headers, has_footnotes`: flags describing the *table*, not the answer.
  - Lookup subset: set when the question was drafted.
  - Structure subset: copied from the stratum (`MC`, `MLH`, `FN`).

**Three separate layers: draft, what the reviewers judged, and the release**
- `draft_id` (structure only): id of the draft in `provenance/E5T2_drafts_round1.csv` (`T2D_###`) or `provenance/E5T2_drafts_round2_footnote.csv` (`T2F_###`).
- `draft_answer`: the answer as drafted by the language model.
- `reviewed_answer`: the answer the reviewers saw.
  - Lookup: the draft answer.
  - Structure: the draft after the AI edit, if there was one.
- `answer_changed_from_draft`, `answer_change_source`:
  - `reviewer1_corrected_answer`: lookup, 20 questions. The released answer adds the unit or symbol that both reviewers wrote in `corrected_answer`.
  - `ai_edit_before_review`: structure, 26 questions. See `provenance/E5T2_ai_edits.csv`.
  - No structure answer changed after review.
- `reviewer1_initial_verdict`, `reviewer2_initial_verdict`: each reviewer's verdict on the `reviewed_answer`, not on the released answer.
  - Lookup: `correct` or `partial`. For the 20 changed lookup answers, `partial` marks the missing unit, which the released answer adds.
  - Structure: `yes` or `no`.
- `reviewer2_accepts` (structure only): reviewer 2 answered yes to all four review questions.
- `ai_edited` (structure only): an AI assistant edited the wording against the page image before human review.

**Two flags that are easy to confuse.** They overlap on 8 questions.
- `extraction_failed_original` (structure only, 10 questions): the extraction-failed subgroup registered in the protocol and reported in the HEP-RAG article (`e5t2_run.EXTRACTION_FAILED`, recorded in the frozen run). It marks questions whose evidence the pipeline lost, as judged at the first freeze.
- `gold_evidence_amended` (10 questions): the gold region text of the evaluation files was empty at the first freeze, because the pipeline did not recover the table grid. It was filled with the page OCR of the same region in the amended freeze of 2026-12-13. Region, page and evidence id are unchanged. The region text itself is not distributed (see `evidence.jsonl`).
- Questions in only one group:
  - `extraction_failed_original` only: E5T2_066 and E5T2_067.
  - `gold_evidence_amended` only: E5T2_009 and E5T2_103.
- In v1.0 the column `extraction_failed` held the `gold_evidence_amended` set.

### `evidence.jsonl`
One line per question. Each line lists the gold evidence regions, with these fields:
- `evidence_id`: id in the frozen evaluation files.
- `page`: same convention as `questions.csv`.
- `page_width_pt`, `page_height_pt`: size of that PDF page in points.
- `bbox_norm1000`: `[x0, y0, x1, y1]` with each axis scaled to 0–1000 of the page. Origin is top-left; no page is rotated.
- `bbox_pdf_pt`: the same box in PDF points (`bbox_norm1000 × page size / 1000`).
- `text_amended_20261213`: see `gold_evidence_amended`.

The region text is not distributed, because it is the vendors' content (up to v1.1 the field `text` held the pipeline OCR of the region). To read it, download the PDFs and run `extract_region_text.py`, which takes the text of the PDF text layer inside each box. That text can differ from the OCR used in the related article; the four regions on the scanned page 1 of `epson_ls3_spec` have no text layer and come back empty.

The boxes were checked against the PDF text layer before release (`code/region_check.csv`, `DATASET_AUDIT.md`).

### `provenance/`
- The drafts of both drafting rounds.
- The AI pre-screen and the AI edits.
- Both reviewers' sheets for each subset. Reviewer names are replaced by `reviewer1` / `reviewer2`; the article states who they are.
- The drafts on which the structure reviewers disagreed.
- The protocol registered before drafting.
- The two freezes of the structure subset, each with its `FREEZE_MANIFEST.json`, `SHA256SUMS` and frozen `E5_questions.csv`, copied verbatim:
  - `freeze_20261128_first/`: the first freeze.
  - `freeze_20261213_amended/`: the amended freeze.

### Scripts and checksums
- `SHA256SUMS`: the SHA-256 of every other file.
- `validate_dataset.py`: needs Python 3.10 and the standard library only. It checks:
  - every checksum;
  - the locked question set, the columns and the counts;
  - the evidence boxes;
  - the freezes.
  - With `--pdf-dir` it also checks the downloaded PDFs. This needs PyMuPDF.
- `extract_region_text.py`: writes the PDF text inside every evidence box to a local file, from the downloaded PDFs. Needs PyMuPDF.
- `code/build_techdatasheetqa.py`: the script that built this folder from the frozen evaluation files. It needs the project repository and is included as a record.

## Licence
- **Annotations:** questions, answers, labels, metadata and scripts are released under CC BY 4.0 (`LICENSE.txt`).
- **Datasheet content:** the PDFs and their region text are not distributed. Short items that name the evidence (table titles, header labels, footnote conditions and quoted values in the questions, answers, drafts and review sheets) remain the vendors' content and are not covered by CC BY 4.0. See `LICENSE.txt`.

## Quick start
```
python fetch_documents.py pdfs
python validate_dataset.py --pdf-dir pdfs
python extract_region_text.py pdfs region_text.jsonl
```
