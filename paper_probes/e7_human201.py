"""E7 agreement on the 201 items with a human-confirmed final label (31 AI-proposed labels excluded).
  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e7_human201.py
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.exp_protocol import cohen_kappa, exact_mcnemar  # noqa: E402

E7 = Path('research_evaluation_20261030/runs/E7')
rows = list(csv.DictReader((E7 / 'multi_llm/E7_multi_llm_labels.csv').open(encoding='utf-8-sig')))
src = {r['blind_id']: r['label_source'] for r in csv.DictReader((E7 / 'final232/E7_resolved_labels.csv').open(encoding='utf-8-sig'))}
assert len(rows) == 232
ai = [r for r in rows if src[r['blind_id']] == 'AI_adjudicated_not_human_confirmed']
hum = [r for r in rows if src[r['blind_id']] != 'AI_adjudicated_not_human_confirmed']
print('human', len(hum), 'ai', len(ai))
ok = lambda x: x == 'correct'
for name, group in (('human201', hum), ('ai31', ai), ('all232', rows)):
    print(f'## {name} (n={len(group)})')
    for a, b in (('llm1_gemini', 'llm2_sonnet'), ('llm1_gemini', 'human_label'), ('llm2_sonnet', 'human_label'), ('final_label', 'human_label')):
        x, y = [r[a] for r in group], [r[b] for r in group]
        po = sum(i == j for i, j in zip(x, y)) / len(x)
        print(f'{a} vs {b}: agree {po:.3f}  k4 {cohen_kappa(x, y):.3f}  kbin {cohen_kappa([ok(i) for i in x], [ok(j) for j in y]):.3f}')
    print('LLM disagreements:', sum(r['llm_disagree'] == '1' for r in group))
print('31 AI items: rule label == AI proposal:', sum(r['final_label'] == r['human_label'] for r in ai))
# Paired comparisons restricted to pairs where both answers have human-confirmed labels
idx = {(r['source_run'], r['arm'], r['question_id']): r for r in hum}
for run, a, c in (('E3_qwen7b', 'F', 'B'), ('E3_gemini35', 'F', 'B'), ('E6', 'G4', 'G2'), ('E6', 'G4', 'G3')):
    qs = sorted({q for (s, ar, q) in idx if s == run and ar == a} & {q for (s, ar, q) in idx if s == run and ar == c})
    for lab in ('human_label', 'final_label'):
        m = exact_mcnemar([ok(idx[(run, a, q)][lab]) for q in qs], [ok(idx[(run, c, q)][lab]) for q in qs])
        acc = lambda arm: sum(ok(idx[(run, arm, q)][lab]) for q in qs) / len(qs)
        print(f'{run} {a} vs {c} [{lab}] n={len(qs)} acc {acc(a):.3f} vs {acc(c):.3f} wins {m["a_only"]}/{m["b_only"]} p={m["p_value"]:.3f}')
