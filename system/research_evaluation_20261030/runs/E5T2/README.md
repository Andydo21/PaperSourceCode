# E5T2: which files the HEP-RAG manuscript uses

- `final_results_20261212/` holds the result tables of the manuscript. They come from the evidence freeze amended on 13 December 2026 and replace the first version of this folder (12 December), which is kept in `E5T2_package_20261212_Dfull/final_results/` and in the Git history.
- Rebuild the tables from stored answers and labels: `python -I final_results_20261212/build_final_results.py`. Rebuild the focused contrasts (Online Resource 1, Table S15): `python paper_probes/e5t2_focused_contrasts.py system/research_evaluation_20261030/runs/E5T2` from the repository root.
- `*_relink` and `*_ocrfix` hold the answers that were run again after the two extraction corrections; `*_grading_*` hold the blind labels.
- `final_results_20261212/audit/` has the labels of all 2,400 answers and the evidence IDs each format received.
- The evidence files `E5_gold_evidence.jsonl` of both freezes contain datasheet text and are not redistributed. `frozen_*/evidence_ids.jsonl` lists their evidence IDs; `SHA256SUMS` and `audit/E5T2_freeze_checksums.csv` refer to the full files. `export_audit.py` needs the full files, so its outputs are provided.
- MMLongBench-Doc and reference-linking results of the same correction are in `../MMLB_*_relink20261213/` and `../E9/relink_20261213/`; E5 in `../E5/*_ocrfix/` and `../E5/gold_dfull_20261213/`.
