# E5 Unseen Hierarchical Table Benchmark — Pairwise & Error Analysis

## Mode: `gold` — Full Pods (`E5-D`) vs Baselines

| Comparison | Paired n | E5-D Wins | Baseline Wins | Ties | Exact McNemar p | Verdict |
|---|---:|---:|---:|---:|---:|---|
| E5-D vs E5-A (Flat Text) | 75 | 6 | 1 | 68 | 0.1250 | Win |
| E5-D vs E5-B (Flat Header-path) | 75 | 10 | 2 | 63 | 0.0386 | Win |
| E5-D vs E5-C (Markdown Table + Breadcrumb) | 75 | 0 | 3 | 72 | 0.2500 | Loss |

