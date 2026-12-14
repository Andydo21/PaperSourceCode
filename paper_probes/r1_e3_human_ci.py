"""R1: bootstrap 95% CI of E3 (Qwen) strict accuracy for F and B, and of their paired difference, on the E7 human final labels.

python -X utf8 paper_journal/probes/r1_e3_human_ci.py MultiModelAndExtract/research_evaluation_20261030/runs/E7
"""
import csv, json, random, sys
from pathlib import Path

E7 = Path(sys.argv[1])
key = json.loads((E7/'E7_blind_key.json').read_text(encoding='utf-8'))['key']
labels = {r['blind_id']: r['final_label'] for r in csv.DictReader(open(E7/'final232'/'E7_adjudication_232.csv', encoding='utf-8-sig'))}
arms = {}
for bid, k in key.items():
    if k['source_run'] == 'E3_qwen7b':
        arms.setdefault(k['arm'], {})[k['question_id']] = labels[bid] == 'correct'
qs = sorted(set(arms['F']) & set(arms['B']))
assert len(qs) == 50, len(qs)
f = [arms['F'][q] for q in qs]
b = [arms['B'][q] for q in qs]
rng = random.Random(20261206)
boot = {'F': [], 'B': [], 'F-B': []}
for _ in range(10000):
    idx = [rng.randrange(50) for _ in range(50)]
    fs, bs = sum(f[i] for i in idx)/50, sum(b[i] for i in idx)/50
    boot['F'].append(fs); boot['B'].append(bs); boot['F-B'].append(fs-bs)
for name, point in (('F', sum(f)/50), ('B', sum(b)/50), ('F-B', (sum(f)-sum(b))/50)):
    xs = sorted(boot[name])
    print(f'{name}: {point:.3f}  95% CI [{xs[249]:.3f}, {xs[9749]:.3f}]')
print('F-only', sum(x and not y for x, y in zip(f, b)), 'B-only', sum(y and not x for x, y in zip(f, b)))
