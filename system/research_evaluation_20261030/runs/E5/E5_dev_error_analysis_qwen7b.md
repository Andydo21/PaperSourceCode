# E5 Dev (n=20) — Qwen 7B (**Gemini Neon Blind Grading**)

| Mode | Config | Subgroup | n | Strict Acc (95% CI) | P+C | ALR | Mean Prompt Toks |
|---|---|---|---:|---:|---:|---:|---:|
| gold | E5-A | all | 20 | 0.9000 [0.7500, 1.0000] | 0.9000 | 0.0500 | 749.1 |
| gold | E5-A | merged_cells | 9 | 0.7778 [0.4444, 1.0000] | 0.7778 | 0.1111 | 1231.1 |
| gold | E5-A | multi_level_headers | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 846.4 |
| gold | E5-A | footnotes | 5 | 0.6000 [0.2000, 1.0000] | 0.6000 | 0.2000 | 1419.6 |
| gold | E5-B | all | 20 | 0.9000 [0.7500, 1.0000] | 0.9000 | 0.0500 | 1129.7 |
| gold | E5-B | merged_cells | 9 | 0.8889 [0.6667, 1.0000] | 0.8889 | 0.0000 | 2010.1 |
| gold | E5-B | multi_level_headers | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 1043.8 |
| gold | E5-B | footnotes | 5 | 0.8000 [0.4000, 1.0000] | 0.8000 | 0.0000 | 2634.4 |
| gold | E5-C | all | 20 | 0.9500 [0.8500, 1.0000] | 0.9500 | 0.0000 | 859.5 |
| gold | E5-C | merged_cells | 9 | 0.8889 [0.6667, 1.0000] | 0.8889 | 0.0000 | 1369.7 |
| gold | E5-C | multi_level_headers | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 967.0 |
| gold | E5-C | footnotes | 5 | 0.8000 [0.4000, 1.0000] | 0.8000 | 0.0000 | 1564.2 |
| gold | E5-D | all | 20 | 0.9500 [0.8500, 1.0000] | 0.9500 | 0.0000 | 886.2 |
| gold | E5-D | merged_cells | 9 | 0.8889 [0.6667, 1.0000] | 0.8889 | 0.0000 | 1432.1 |
| gold | E5-D | multi_level_headers | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 1034.6 |
| gold | E5-D | footnotes | 5 | 0.8000 [0.4000, 1.0000] | 0.8000 | 0.0000 | 1609.0 |
| retrieved | E5-A | all | 20 | 0.9000 [0.7500, 1.0000] | 0.9000 | 0.0500 | 2011.6 |
| retrieved | E5-A | merged_cells | 9 | 0.7778 [0.4444, 1.0000] | 0.7778 | 0.1111 | 3155.3 |
| retrieved | E5-A | multi_level_headers | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 3731.0 |
| retrieved | E5-A | footnotes | 5 | 0.6000 [0.2000, 1.0000] | 0.6000 | 0.2000 | 2003.2 |
| retrieved | E5-B | all | 20 | 0.9000 [0.7500, 1.0000] | 0.9000 | 0.0500 | 2664.9 |
| retrieved | E5-B | merged_cells | 9 | 0.8889 [0.6667, 1.0000] | 0.8889 | 0.0000 | 4361.6 |
| retrieved | E5-B | multi_level_headers | 5 | 0.8000 [0.4000, 1.0000] | 0.8000 | 0.0000 | 4696.6 |
| retrieved | E5-B | footnotes | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 3218.8 |
| retrieved | E5-C | all | 20 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 2468.8 |
| retrieved | E5-C | merged_cells | 9 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 3789.0 |
| retrieved | E5-C | multi_level_headers | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 4527.6 |
| retrieved | E5-C | footnotes | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 2365.0 |
| retrieved | E5-D | all | 20 | 0.9000 [0.7500, 1.0000] | 0.9500 | 0.0500 | 2978.4 |
| retrieved | E5-D | merged_cells | 9 | 0.7778 [0.4444, 1.0000] | 0.8889 | 0.1111 | 4486.9 |
| retrieved | E5-D | multi_level_headers | 5 | 1.0000 [1.0000, 1.0000] | 1.0000 | 0.0000 | 5312.0 |
| retrieved | E5-D | footnotes | 5 | 0.6000 [0.2000, 1.0000] | 0.8000 | 0.2000 | 2841.6 |

## Paired Exact McNemar Tests (E5-D vs Baselines)

- **gold: E5-D vs E5-A** (n=20): D-only=1, E5-A-only=0, p=1.0000
- **gold: E5-D vs E5-B** (n=20): D-only=1, E5-B-only=0, p=1.0000
- **gold: E5-D vs E5-C** (n=20): D-only=0, E5-C-only=0, p=1.0000
- **retrieved: E5-D vs E5-A** (n=20): D-only=1, E5-A-only=1, p=1.0000
- **retrieved: E5-D vs E5-B** (n=20): D-only=2, E5-B-only=2, p=1.0000
- **retrieved: E5-D vs E5-C** (n=20): D-only=0, E5-C-only=2, p=0.5000
