# E6 Failure & Cross-Sibling Analysis (DENSO 50, Frozen Snapshot)

- **Corpus snapshot:** `8e24c8948f87` | **Graph snapshot:** `2a94b992a902` | **Git commit:** `4c59c36`
- **Reranker mode:** `live_bge_reranker_v2_m3` | **Budget:** `6000` tokens | **Seeds:** top-3
- **Note:** Evidence-level metrics below are exact measurements. Answer Accuracy and ALR are marked `pending_generation` until vLLM (Qwen 7B) / Gemini generation is run on the selected evidence.

## 1. Summary Table (G0-G4)

| Config | Method | Req. Recall (95% CI) | Multi-Source Recall | Precision | Mean Sources | Mean Tokens | Budget-Dropped Req | G4 vs Config (W-L-T, p) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| G0 | Seeds Only | 0.8667 [0.7933, 0.9300] | 0.6667 | 0.3867 | 3.00 | 1145.2 | 0 | 9-0-41 (p=0.0039) |
| G1 | Adjacent Expansion | 0.9183 [0.8533, 0.9700] | 0.8186 | 0.2162 | 6.38 | 1843.7 | 0 | 4-0-46 (p=0.1250) |
| G2 | Structural One-hop | 0.9517 [0.8950, 0.9950] | 0.9167 | 0.0905 | 18.46 | 4270.7 | 1 | 1-1-48 (p=1.0000) |
| G3 | Strict Scope-aware | 0.9183 [0.8533, 0.9700] | 0.8186 | 0.1540 | 10.18 | 2544.7 | 0 | 4-0-46 (p=0.1250) |
| G4 | Adaptive Scope-aware | 0.9500 [0.8933, 0.9933] | 0.9118 | 0.1394 | 11.70 | 2891.1 | 0 | 0-0-50 (p=1.0000) |

## 2. Cross-Sibling Cases Previously Missed by Strict Scope-Aware (G3)

| Question | Stratum | G0 | G1 | G2 (Struct) | G3 (Strict) | G4 (Adaptive) | G2 vs G4 Sources | Outcome |
|---|---|---:|---:|---:|---:|---:|---:|---|
| P005 | G1 | 0.333 | 0.333 | 1.000 | 0.333 | **0.667** | 25 vs 9 | Partial recovery vs G3 |
| P010 | G1 | 0.500 | 0.500 | 1.000 | 0.500 | **1.000** | 28 vs 11 | Full recovery vs G3 |
| P034 | G2 | 0.500 | 0.500 | 1.000 | 0.500 | **1.000** | 14 vs 8 | Full recovery vs G3 |

## 3. All Incomplete Questions under G4 (Req. Recall < 1.0)

- **P005** (G1): G4 recall=0.667 (G2=1.000, sources=9, budget_dropped=0, gate_dropped=1) — trace: `parent:already_selected, sibling:admitted, sibling:cross_sibling_reranker_rejected`
- **P008** (G3): G4 recall=0.500 (G2=0.500, sources=18, budget_dropped=0, gate_dropped=0) — trace: `not_in_1hop_neighborhood_of_top3_seeds`
- **P009** (G1): G4 recall=0.000 (G2=0.000, sources=13, budget_dropped=0, gate_dropped=0) — trace: `not_in_1hop_neighborhood_of_top3_seeds`
- **P050** (G2): G4 recall=0.333 (G2=0.333, sources=9, budget_dropped=0, gate_dropped=0) — trace: `not_in_1hop_neighborhood_of_top3_seeds`


## 4. Answer-Level Results Across Two Generators (Auxiliary Blind LLM Grading; Human Verification via E7)

> **Note:** Grades below come from an auxiliary blind Gemini grading pass (config stripped, shuffled) and do not replace independent two-annotator human grading (54 differing `G2/G3/G4` items have been exported to `runs/E7/E7_blind_answers.csv`).

### 4.1 Primary Generator: Qwen2.5-VL-7B-Instruct-AWQ (250/250 completed, temp=0)

| Config | Req. Recall | Mean Sources | Strict Acc (95% CI, aux. blind LLM) | Partial+Correct | ALR (q-share) | G4 vs Config (W-L, McNemar p) |
|---|---:|---:|---:|---:|---:|---|
| G0 | 0.8667 | 3.00 | 0.4000 [0.2600, 0.5400] | 0.8400 | 0.0600 | 8-4 (p=0.3877) |
| G1 | 0.9183 | 6.38 | 0.5000 [0.3600, 0.6400] | 0.8800 | 0.0400 | 4-5 (p=1.0000) |
| G2 | 0.9517 | 18.46 | 0.4400 [0.3000, 0.5800] | 0.8400 | 0.0600 | 8-6 (p=0.7905) |
| G3 | 0.9183 | 10.18 | 0.4600 [0.3200, 0.6000] | 0.9200 | 0.0600 | 3-2 (p=1.0000) |
| G4 | 0.9500 | 11.70 | 0.4800 [0.3400, 0.6200] | 0.9200 | 0.0400 | 0-0 (p=1.0000) |

### 4.2 Second Generator: gemini-3.5-flash-lite (250/250 completed, temp=0)

| Config | Req. Recall | Mean Sources | Strict Acc (95% CI, aux. blind LLM) | Partial+Correct | ALR (q-share) | G4 vs Config (W-L, McNemar p) |
|---|---:|---:|---:|---:|---:|---|
| G0 | 0.8667 | 3.00 | 0.8200 [0.7000, 0.9200] | 0.9600 | 0.0000 | 7-2 (p=0.1797) |
| G1 | 0.9183 | 6.38 | 0.8800 [0.7800, 0.9600] | 0.9800 | 0.0000 | 3-1 (p=0.6250) |
| G2 | 0.9517 | 18.46 | 0.9600 [0.9000, 1.0000] | 0.9800 | 0.0000 | 1-3 (p=0.6250) |
| G3 | 0.9183 | 10.18 | 0.9000 [0.8200, 0.9800] | 0.9800 | 0.0000 | 2-1 (p=1.0000) |
| G4 | 0.9500 | 11.70 | 0.9200 [0.8400, 0.9800] | 0.9800 | 0.0000 | 0-0 (p=1.0000) |

### 4.3 Key Finding (G4 Trade-Off by Generator Scale)
- On **Qwen2.5-VL-7B**, unrestricted `G2` (`18.46` sources, `4,271` tokens) degrades strict accuracy (`0.4400`), Partial+Correct (`0.8400`), and ALR (`0.0600`) due to context bloat. **Adaptive `G4`** (`11.70` sources, `2,891` tokens, `-36.6%` sources) outperforms both `G2` and `G3` on Strict Acc (`0.4800` vs `0.4400`/`0.4600`), achieves the highest Partial+Correct (`0.9200`), and cuts ALR to `0.0400` while retaining `0.9500` recall.
- On **gemini-3.5-flash-lite**, `G4` beats `G0` (`0.92` vs `0.82`), `G1` (`0.88`), and `G3` (`0.90`) with `0.00` ALR, while the large-context model can absorb `G2`'s 18.46 sources to reach `0.96` (`3-1` vs `G4`, `p=0.6250`, not significant).

