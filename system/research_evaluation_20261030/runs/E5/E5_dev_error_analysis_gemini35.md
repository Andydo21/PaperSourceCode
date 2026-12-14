# E5 Dev (n=20) — Gemini 3.5 (**Gemini Neon Blind Grading**)

| Mode | Config | Subgroup | n | Strict Acc (95% CI) | P+C | ALR | Mean Prompt Toks |
|---|---|---|---:|---:|---:|---:|---:|
| gold | E5-A | all | 20 | 0.9000 [0.7500, 1.0000] | 1.0000 | 0.0000 | 743.5 |
| gold | E5-A | merged_cells | 9 | 0.8889 [0.6667, 1.0000] | 1.0000 | 0.0000 | 1233.2 |
| gold | E5-A | multi_level_headers | 5 | 0.8000 [0.4000, 1.0000] | 1.0000 | 0.0000 | 831.0 |
| gold | E5-A | footnotes | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 1438.6 |
| gold | E5-B | all | 20 | 0.9000 [0.7500, 1.0000] | 0.9500 | 0.0000 | 1098.0 |
| gold | E5-B | merged_cells | 9 | 0.7778 [0.4444, 1.0000] | 0.8889 | 0.0000 | 1963.6 |
| gold | E5-B | multi_level_headers | 5 | 0.8000 [0.4000, 1.0000] | 0.8000 | 0.0000 | 993.6 |
| gold | E5-B | footnotes | 5 | 0.8000 [0.4000, 1.0000] | 1.0000 | 0.0000 | 2600.6 |
| gold | E5-C | all | 20 | 0.9500 [0.8500, 1.0000] | 1.0000 | 0.0000 | 860.2 |
| gold | E5-C | merged_cells | 9 | 0.8889 [0.6667, 1.0000] | 1.0000 | 0.0000 | 1372.6 |
| gold | E5-C | multi_level_headers | 5 | 0.8000 [0.4000, 1.0000] | 1.0000 | 0.0000 | 950.6 |
| gold | E5-C | footnotes | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 1588.0 |
| gold | E5-D | all | 20 | 0.9000 [0.7500, 1.0000] | 1.0000 | 0.0000 | 891.2 |
| gold | E5-D | merged_cells | 9 | 0.8889 [0.6667, 1.0000] | 1.0000 | 0.0000 | 1442.1 |
| gold | E5-D | multi_level_headers | 5 | 0.8000 [0.4000, 1.0000] | 1.0000 | 0.0000 | 1024.6 |
| gold | E5-D | footnotes | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 1639.2 |
| retrieved | E5-A | all | 20 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 2041.7 |
| retrieved | E5-A | merged_cells | 9 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 3197.9 |
| retrieved | E5-A | multi_level_headers | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 3739.8 |
| retrieved | E5-A | footnotes | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 2072.0 |
| retrieved | E5-B | all | 20 | 0.9500 [0.8500, 1.0000] | 0.9500 | 0.0000 | 2625.6 |
| retrieved | E5-B | merged_cells | 9 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 4283.7 |
| retrieved | E5-B | multi_level_headers | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 4542.2 |
| retrieved | E5-B | footnotes | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 3234.0 |
| retrieved | E5-C | all | 20 | 0.9500 [0.8500, 1.0000] | 1.0000 | 0.0000 | 2496.2 |
| retrieved | E5-C | merged_cells | 9 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 3808.1 |
| retrieved | E5-C | multi_level_headers | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 4519.8 |
| retrieved | E5-C | footnotes | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 2410.6 |
| retrieved | E5-D | all | 20 | 0.9500 [0.8500, 1.0000] | 0.9500 | 0.0000 | 3034.6 |
| retrieved | E5-D | merged_cells | 9 | 0.8889 [0.6667, 1.0000] | 0.8889 | 0.0000 | 4544.8 |
| retrieved | E5-D | multi_level_headers | 5 | 0.8000 [0.4000, 1.0000] | 0.8000 | 0.0000 | 5354.0 |
| retrieved | E5-D | footnotes | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 2907.0 |

## Paired Exact McNemar Tests (E5-D vs Baselines)

- **gold: E5-D vs E5-A** (n=20): D-only=0, E5-A-only=0, p=1.0000
- **gold: E5-D vs E5-B** (n=20): D-only=1, E5-B-only=1, p=1.0000
- **gold: E5-D vs E5-C** (n=20): D-only=0, E5-C-only=1, p=1.0000
- **retrieved: E5-D vs E5-A** (n=20): D-only=0, E5-A-only=1, p=1.0000
- **retrieved: E5-D vs E5-B** (n=20): D-only=1, E5-B-only=1, p=1.0000
- **retrieved: E5-D vs E5-C** (n=20): D-only=1, E5-C-only=1, p=1.0000
