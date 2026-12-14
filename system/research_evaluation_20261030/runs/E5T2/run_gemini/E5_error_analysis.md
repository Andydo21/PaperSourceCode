# E5 Unseen Hierarchical Table Benchmark — Pairwise & Error Analysis

## Mode: `gold` — Full Pods (`E5-D`) vs Baselines

| Comparison | Paired n | E5-D Wins | Baseline Wins | Ties | Exact McNemar p | Verdict |
|---|---:|---:|---:|---:|---:|---|
| E5-D vs E5-A (Flat Text) | 75 | 5 | 1 | 69 | 0.2188 | Win |
| E5-D vs E5-B (Flat Header-path) | 75 | 10 | 2 | 63 | 0.0386 | Win |
| E5-D vs E5-C (Markdown Table + Breadcrumb) | 75 | 0 | 3 | 72 | 0.2500 | Loss |

## Mode: `retrieved` — Full Pods (`E5-D`) vs Baselines

| Comparison | Paired n | E5-D Wins | Baseline Wins | Ties | Exact McNemar p | Verdict |
|---|---:|---:|---:|---:|---:|---|
| E5-D vs E5-A (Flat Text) | 75 | 5 | 3 | 67 | 0.7266 | Win |
| E5-D vs E5-B (Flat Header-path) | 75 | 10 | 2 | 63 | 0.0386 | Win |
| E5-D vs E5-C (Markdown Table + Breadcrumb) | 75 | 2 | 5 | 68 | 0.4531 | Loss |

