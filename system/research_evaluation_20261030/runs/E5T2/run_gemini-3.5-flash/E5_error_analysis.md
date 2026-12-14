# E5 Unseen Hierarchical Table Benchmark — Pairwise & Error Analysis

## Mode: `gold` — Full Pods (`E5-D`) vs Baselines

| Comparison | Paired n | E5-D Wins | Baseline Wins | Ties | Exact McNemar p | Verdict |
|---|---:|---:|---:|---:|---:|---|
| E5-D vs E5-A (Flat Text) | 75 | 2 | 3 | 70 | 1.0000 | Loss |
| E5-D vs E5-B (Flat Header-path) | 75 | 5 | 2 | 68 | 0.4531 | Win |
| E5-D vs E5-C (Markdown Table + Breadcrumb) | 75 | 0 | 2 | 73 | 0.5000 | Loss |

## Mode: `retrieved` — Full Pods (`E5-D`) vs Baselines

| Comparison | Paired n | E5-D Wins | Baseline Wins | Ties | Exact McNemar p | Verdict |
|---|---:|---:|---:|---:|---:|---|
| E5-D vs E5-A (Flat Text) | 75 | 4 | 1 | 70 | 0.3750 | Win |
| E5-D vs E5-B (Flat Header-path) | 75 | 2 | 1 | 72 | 1.0000 | Win |
| E5-D vs E5-C (Markdown Table + Breadcrumb) | 75 | 1 | 1 | 73 | 1.0000 | Tie |

