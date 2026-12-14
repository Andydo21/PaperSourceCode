# E5 Test (n=40) — Qwen 7B (**Gemini Neon Blind Grading**)

| Mode | Config | Subgroup | n | Strict Acc (95% CI) | P+C | ALR | Mean Prompt Toks |
|---|---|---|---:|---:|---:|---:|---:|
| gold | E5-A | all | 40 | 0.8500 [0.7500, 0.9500] | 0.8750 | 0.0500 | 347.8 |
| gold | E5-A | merged_cells | 12 | 0.5833 [0.3333, 0.8333] | 0.6667 | 0.1667 | 645.6 |
| gold | E5-A | multi_level_headers | 8 | 0.3750 [0.1250, 0.7500] | 0.5000 | 0.2500 | 780.5 |
| gold | E5-A | footnotes | 10 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 308.2 |
| gold | E5-B | all | 40 | 0.8500 [0.7250, 0.9500] | 0.8500 | 0.1000 | 425.5 |
| gold | E5-B | merged_cells | 12 | 0.8333 [0.5833, 1.0000] | 0.8333 | 0.0833 | 809.2 |
| gold | E5-B | multi_level_headers | 8 | 0.7500 [0.3750, 1.0000] | 0.7500 | 0.1250 | 996.5 |
| gold | E5-B | footnotes | 10 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 358.2 |
| gold | E5-C | all | 40 | 0.8500 [0.7250, 0.9500] | 0.8500 | 0.1000 | 444.7 |
| gold | E5-C | merged_cells | 12 | 0.6667 [0.4167, 0.9167] | 0.6667 | 0.2500 | 783.9 |
| gold | E5-C | multi_level_headers | 8 | 0.5000 [0.1250, 0.8750] | 0.5000 | 0.3750 | 939.5 |
| gold | E5-C | footnotes | 10 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 418.6 |
| gold | E5-D | all | 40 | 0.8500 [0.7250, 0.9500] | 0.8500 | 0.1250 | 497.8 |
| gold | E5-D | merged_cells | 12 | 0.6667 [0.4167, 0.9167] | 0.6667 | 0.3333 | 937.2 |
| gold | E5-D | multi_level_headers | 8 | 0.5000 [0.1250, 0.8750] | 0.5000 | 0.5000 | 1141.0 |
| gold | E5-D | footnotes | 10 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 450.3 |
| retrieved | E5-A | all | 40 | 0.9000 [0.8000, 0.9750] | 0.9000 | 0.0500 | 706.2 |
| retrieved | E5-A | merged_cells | 12 | 0.8333 [0.5833, 1.0000] | 0.8333 | 0.0000 | 838.5 |
| retrieved | E5-A | multi_level_headers | 8 | 0.7500 [0.3750, 1.0000] | 0.7500 | 0.0000 | 777.9 |
| retrieved | E5-A | footnotes | 10 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 825.5 |
| retrieved | E5-B | all | 40 | 0.8500 [0.7250, 0.9500] | 0.8500 | 0.1000 | 824.8 |
| retrieved | E5-B | merged_cells | 12 | 0.8333 [0.5833, 1.0000] | 0.8333 | 0.0000 | 1036.5 |
| retrieved | E5-B | multi_level_headers | 8 | 0.7500 [0.3750, 1.0000] | 0.7500 | 0.0000 | 1005.9 |
| retrieved | E5-B | footnotes | 10 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 927.7 |
| retrieved | E5-C | all | 40 | 0.9000 [0.8000, 0.9750] | 0.9000 | 0.0250 | 1014.7 |
| retrieved | E5-C | merged_cells | 12 | 0.8333 [0.5833, 1.0000] | 0.8333 | 0.0000 | 1134.8 |
| retrieved | E5-C | multi_level_headers | 8 | 0.7500 [0.3750, 1.0000] | 0.7500 | 0.0000 | 1002.9 |
| retrieved | E5-C | footnotes | 10 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 1210.8 |
| retrieved | E5-D | all | 40 | 0.9000 [0.8000, 0.9750] | 0.9000 | 0.0500 | 1514.2 |
| retrieved | E5-D | merged_cells | 12 | 0.8333 [0.5833, 1.0000] | 0.8333 | 0.0000 | 1560.2 |
| retrieved | E5-D | multi_level_headers | 8 | 0.7500 [0.3750, 1.0000] | 0.7500 | 0.0000 | 1295.1 |
| retrieved | E5-D | footnotes | 10 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 1815.8 |

## Paired Exact McNemar Tests (E5-D vs Baselines)

- **gold: E5-D vs E5-A** (n=40): D-only=1, E5-A-only=1, p=1.0000
- **gold: E5-D vs E5-B** (n=40): D-only=2, E5-B-only=2, p=1.0000
- **gold: E5-D vs E5-C** (n=40): D-only=0, E5-C-only=0, p=1.0000
- **retrieved: E5-D vs E5-A** (n=40): D-only=0, E5-A-only=0, p=1.0000
- **retrieved: E5-D vs E5-B** (n=40): D-only=2, E5-B-only=0, p=0.5000
- **retrieved: E5-D vs E5-C** (n=40): D-only=0, E5-C-only=0, p=1.0000
