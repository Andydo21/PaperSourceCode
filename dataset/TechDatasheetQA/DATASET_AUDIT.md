# Dataset quality audit (v1.1.0, 2026-12-13; applies to v1.2.0)

v1.2.0 removes the region text from `evidence.jsonl` and changes nothing else (`CHANGELOG.md`). Section 5 was run on
v1.1, whose region text is not distributed any more: its result is kept in `code/region_check.csv`.

Every number below can be reproduced. The checks are asserted by `code/build_techdatasheetqa.py` at build time. `validate_dataset.py` repeats them on the released files. `code/region_check.csv` records the box check of Section 5.

## 1. Draft answer, reviewed answer, released answer, verdict
- **Lookup subset (60 questions).**
  - Both reviewers judged the drafted answer (`draft_answer` = `reviewed_answer`).
  - 20 released answers differ from the draft: E5_010–020, 026–030, 034–036 and 041.
  - Each change adds the unit or symbol that was missing from the draft, as reviewer 1 wrote it in `corrected_answer`. Reviewer 2 wrote the same value; for E5_018 only the spacing differs ("± 0.1 mm").
  - Both reviewers marked all 20 drafts `partial`.
  - The verdict columns are now named `*_initial_verdict` and refer to `reviewed_answer`.
- **Structure subset (75 questions).**
  - 26 released answers differ from the draft. All 26 changes are AI edits made before human review (`provenance/E5T2_ai_edits.csv`).
  - The reviewers saw the edited text, and every released answer equals the reviewed answer.

## 2. `extraction_failed_original` and `gold_evidence_amended`
- `extraction_failed_original` (10 questions): the subgroup registered in the protocol and used in the HEP-RAG article (`e5t2_run.EXTRACTION_FAILED`, read from the frozen run).
- `gold_evidence_amended` (10 questions): regions whose `text` was empty at the first freeze and was filled with page OCR at the amended freeze.
- For every question, the amendment changed only the text of empty regions. Evidence ids, pages and boxes are identical in the two freezes.
- The two groups overlap on 8 questions. Questions in only one group:
  - only `extraction_failed_original`: E5T2_066 and E5T2_067;
  - only `gold_evidence_amended`: E5T2_009 and E5T2_103.
- The v1.0 column `extraction_failed` held the `gold_evidence_amended` set, not the subgroup of the article.

## 3. `questions.csv` against README and the data article
- The README and the article's field table listed `has_merged_cells`, `has_multi_level_headers` and `has_footnotes`, but v1.0 did not contain them. v1.1 adds them from the frozen question files.
- In the structure subset these flags equal the stratum (asserted).
- `validate_dataset.py` checks that the column list matches the README exactly.

## 4. Draft ids, freezes, version history
- **Draft ids.** All 75 structure questions carry their `draft_id`: 59 `T2D_` (round 1) and 16 `T2F_` (footnote round). The id matches `E5T2_gold_mapping.csv` and the frozen notes, and the drafted page equals the question page.
- **Freezes.** Both freezes ship verbatim. The frozen `E5_questions.csv` is byte-identical in the two (SHA-256 `99d42a6d…`), and the validator checks each against its freeze's `SHA256SUMS`.
- **Known inconsistency in the first freeze.** The first manifest lists `E5_questions.csv` as `441d523c…`, but its `SHA256SUMS` and the file give `99d42a6d…`.
  - The manifest was written before amendment E5T2_096: an empty subject was set to "(no printed table title)" before any run, as logged in the amended manifest and in the project log of 2026-11-28.
  - The released questions match `99d42a6d…`.
- **Gold evidence files.** The two frozen `E5_gold_evidence.jsonl` files (13 MB each, mostly retrieved system evidence) are not shipped. Their hashes are in the manifests.
- **Version history.** See `CHANGELOG.md`.

## 5. Pages, boxes and rendering, checked on the vendor PDFs
All 24 PDFs were checked against their SHA-256, page counts and page sizes (`validate_dataset.py --pdf-dir`, all passed). For the 157 evidence regions:
- **Pages.** Every page is inside the document, and no page is rotated.
  - 153 regions lie on pages with a text layer. On those pages, the PDF text holds at least 69% of the region's OCR tokens (median 97%).
  - The remaining 4 regions are on page 1 of `epson_ls3_spec`, which is a scanned image. They were checked visually: the boxes cover the specification table and its footnote.
- **Boxes.**
  - The box values are per-axis 0–1000 coordinates of the page, not pixels of a 150-dpi rendering as v1.0 stated.
  - Read as 150-dpi pixels (`check_regions.py dpi150`), 0 of 153 regions keep at least 70% of their tokens inside the box.
  - Read as 0–1000 (`check_regions.py norm1000`), all 153 keep at least 50%, 149 keep at least 70% and 120 keep at least 90%.
  - The weakest boxes are E5T2_063–066, at 69%. That equals their whole-page value, so the box is not the cause; the gap is OCR versus text-layer tokenization.
- **v1.1 fields.** v1.1 states the frame (`bbox_norm1000`) and adds the page size and the box in PDF points.
- **Page numbers.** `page` is the 1-based page index of the vendor PDF, not the printed page number. On `epson_ls3_spec` page 1 is printed "23".

## 6. Build, validation, checksums
- `SHA256SUMS` lists every file.
- `validate_dataset.py` uses only the standard library. A test copy with one reference answer changed by one space fails two checks: the checksum and the locked question set.

## 7. Licence and reviewer identity
- **Licence.** Annotations and code are released under CC BY 4.0. Datasheet content is excluded and remains vendor property (`LICENSE.txt`). From v1.2 the region text is not distributed; what remains are table titles, header labels, footnote conditions and quoted values in the questions and provenance. The PDFs are not redistributed.
- **Reviewer identity.**
  - Reviewer names in the six review sheets are replaced by `reviewer1` / `reviewer2`.
  - The source file names of the HTML exports carry a mistyped name of reviewer 2. They are not part of the release.
  - The two freeze manifests are copied verbatim, because their hashes must stay verifiable. They name reviewer 1 (the first author) once, as in the data article.
  - No e-mail address, local path or account name appears in the release.

## 8. Unchanged
- The 135 question ids, questions and reference answers equal v1.0 and the frozen files used in the HEP-RAG article (`LOCKED_QA`).
- `split`, `stratum`, `document`, `page`, the answer parts, the structure fields and the number of regions also equal v1.0 (asserted by the build).
- No historical file was overwritten: v1.0 and its zips are kept as they were.
