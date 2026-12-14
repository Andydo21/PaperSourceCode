# E5 Unseen Hierarchical Table Benchmark — Pairwise & Error Analysis

## Mode: `gold` — Full Pods (`E5-D`) vs Baselines

| Comparison | Paired n | E5-D Wins | Baseline Wins | Ties | Exact McNemar p | Verdict |
|---|---:|---:|---:|---:|---:|---|
| E5-D vs E5-A (Flat Text) | 40 | 2 | 1 | 37 | 1.0000 | Win |
| E5-D vs E5-B (Flat Header-path) | 40 | 3 | 2 | 35 | 1.0000 | Win |
| E5-D vs E5-C (Markdown Table + Breadcrumb) | 40 | 1 | 0 | 39 | 1.0000 | Win |

## Mode: `retrieved` — Full Pods (`E5-D`) vs Baselines

| Comparison | Paired n | E5-D Wins | Baseline Wins | Ties | Exact McNemar p | Verdict |
|---|---:|---:|---:|---:|---:|---|
| E5-D vs E5-A (Flat Text) | 40 | 2 | 0 | 38 | 0.5000 | Win |
| E5-D vs E5-B (Flat Header-path) | 40 | 3 | 0 | 37 | 0.2500 | Win |
| E5-D vs E5-C (Markdown Table + Breadcrumb) | 40 | 0 | 0 | 40 | 1.0000 | Tie |

