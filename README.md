# Source code and data for HEP-RAG and TechDatasheetQA

This repository holds the code, evaluation scripts, per-question logs and data behind two manuscripts:

- **HEP-RAG**: an empirical study of Hierarchical Evidence Pods and adaptive scope-aware graph expansion for technical document question answering;
- **TechDatasheetQA**: question–answer pairs with table-structure and evidence annotations on industrial datasheets (data article).

| Folder | Content |
|---|---|
| `system/` | The question-answering system (document extraction, graph, retrieval, Pods, generation; Django + workers, `docker-compose.yml`), the experiment runners in `system/evaluation/`, and the frozen inputs, run outputs and per-question logs in `system/research_evaluation_20261030/` (experiments E1–E10, R3, MMLongBench-Doc). See `system/README.md`. |
| `paper_probes/` | Scripts that recompute every number, table and figure of the HEP-RAG manuscript from the run outputs (scoring, statistical tests, human-label merging, figure drawing, review pages). |
| `dataset/TechDatasheetQA/` | The TechDatasheetQA release (questions, evidence, documents with URL + SHA-256, provenance, `fetch_documents.py`); `dataset/build_techdatasheetqa.py` rebuilds it from the run files. |

## What is not included
- **Source PDFs** (vendor datasheets, technical manuals, MMLongBench-Doc papers) and rendered page images: they belong to their publishers. `dataset/TechDatasheetQA/fetch_documents.py` downloads the datasheets and checks their SHA-256; other corpora are listed with their sources in `system/research_evaluation_20261030/CORPUS_LIST.csv`.
- Model weights, API keys and `.env` files; archives and files over 20 MB.

## Licence
Code: MIT (`system/LICENSE`). TechDatasheetQA annotations: CC BY 4.0 (`dataset/TechDatasheetQA/README.md`).
