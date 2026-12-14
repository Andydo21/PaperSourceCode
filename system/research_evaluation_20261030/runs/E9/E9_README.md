# E9 Independent Cross-Reference Linking Benchmark Kit

## Ground-Truth Schema (`E9_reference_gold.jsonl`)
Each line is one document record:
```json
{
  "document_id": "DOC-01",
  "blocks": [{"id": "b1", "text": "See Table 2 for details.", "layout": "paragraph", "page_number": 1}],
  "gliner_spans": [],
  "gold_mentions": [
    {"mention_id": "m1", "block_id": "b1", "start": 4, "end": 11, "text": "Table 2", "kind": "table", "is_numbered": true, "gold_target_block_id": "b5", "difficulty": "standard"}
  ]
}
```
## Annotation Rules (per EXP.docx Section V)
- Annotate **every** reference mention in the chosen independent documents, including mentions missed by all models.
- Include numbered table/figure/footnote references, unnumbered references ("the following table"), ambiguous/duplicate labels, OCR-corrupted captions, and running-header distractors (`gold_target_block_id: "no_target"`).
- Keep OCR blocks identical across `R0`, `R1`, `R2`, and `R3`.
- Run evaluation:
  ```bash
  python -X utf8 -m evaluation.runners.e9_reference_robustness run research_evaluation_20261030/runs/E9
  ```
