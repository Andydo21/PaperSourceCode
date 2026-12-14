# Version history

The 135 question ids, questions and reference answers are the same in every version: the set used in the HEP-RAG
article (`validate_dataset.py`, `LOCKED_QA`). Earlier versions are kept unchanged; a correction is only ever released as
a new version.

| Version | Date | Structure-subset freeze | Changes |
|---|---|---|---|
| 1.0.0 | 2026-12-12 | first (2026-11-28) | First build (`TechDatasheetQA_release_2026-12-12.zip`). The 10 gold regions whose table grid the pipeline did not recover have empty `text`. |
| 1.0.1 | 2026-12-13 | amended (2026-12-13) | Rebuilt with the amended freeze (`TechDatasheetQA_release_2026-12-13.zip`): those 10 regions carry the page OCR of the region; region, page, id and all questions unchanged. Freeze manifest replaced by the amended one; README updated. |
| 1.1.0 | 2026-12-13 | both shipped | Dataset quality audit (`DATASET_AUDIT.md`). No question, answer, page or box value changed. |
| 1.2.0 | 2026-12-14 | both shipped | Region text removed from `evidence.jsonl` (vendor content); `extract_region_text.py` reads it from the downloaded PDFs. No question, answer, page, box or flag changed. |

## 1.2.0 in detail
- `evidence.jsonl`: the field `text` (pipeline OCR of the region) is removed; every other field is unchanged.
- Added `extract_region_text.py`: the PDF text-layer text inside each box, from the PDFs fetched by `fetch_documents.py`.
- `validate_dataset.py` checks that no region carries text.
- `code/check_regions.py` is no longer shipped: it compares the removed region text with the PDF. Its v1.1 result stays in `code/region_check.csv`.
- README, LICENSE and DATASET_AUDIT updated accordingly.

## 1.1.0 in detail
- `questions.csv`
  - added `draft_id` (structure), `draft_answer`, `reviewed_answer`, `answer_changed_from_draft`, `answer_change_source`;
  - `reviewer1_answer` / `reviewer2_answer` renamed `reviewer1_initial_verdict` / `reviewer2_initial_verdict` (same values; they judge `reviewed_answer`);
  - `extraction_failed` split into `extraction_failed_original` (the registered subgroup of the article) and `gold_evidence_amended` (the set v1.0 called `extraction_failed`); they overlap on 8 of 10;
  - added `has_merged_cells`, `has_multi_level_headers`, `has_footnotes` (documented in v1.0 but missing from the file).
- `evidence.jsonl`
  - `bbox_pipeline_px` renamed `bbox_norm1000`: same numbers. v1.0 described it as pixels of the page rendering; it is the box scaled to 0–1000 on each page axis;
  - added `evidence_id`, `page_width_pt`, `page_height_pt`, `bbox_pdf_pt`, `text_amended_20261213`.
- `provenance/`
  - reviewer names replaced by `reviewer1` / `reviewer2`;
  - both freezes shipped (`freeze_20261128_first/`, `freeze_20261213_amended/`) with their manifests, `SHA256SUMS` and frozen question file.
- Added `SHA256SUMS`, `validate_dataset.py`, `LICENSE.txt`, `DATASET_AUDIT.md`, `code/` (build script, box check).
