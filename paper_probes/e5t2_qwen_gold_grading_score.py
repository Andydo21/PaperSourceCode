"""Score the pre-registered E5T2 primary tests (Qwen 7B, gold: D vs C, D vs B, Holm; D vs A secondary) under
the flash-lite labels, the independent Claude Sonnet labels (qwen_gold_grading_20261211/claude/grades_batch_*.json)
and, when present, adjudicated human labels (human/E5T2_qwen_adjudicated.csv: blind_id,final_label) overriding Claude.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5t2_qwen_gold_grading_score.py
"""
import csv
import json
from collections import Counter
from math import comb
from pathlib import Path

D = Path('research_evaluation_20261030/runs/E5T2/qwen_gold_grading_20261211')
key = json.loads((D/'key.json').read_text(encoding='utf-8'))
claude = {}
for p in sorted((D/'claude').glob('grades_batch_*.json')):
    claude.update(json.loads(p.read_text(encoding='utf-8')))
missing = sorted(set(key['claude']) - set(claude))
assert not missing, f'{len(missing)} Claude labels missing'
by_text = {(v['question_id'], v['answer']): claude[b]['label'] for b, v in key['claude'].items()}
human = {}
hp = D/'human'/'E5T2_qwen_adjudicated.csv'
if hp.exists():
    hk = key['human']
    human = {(hk[r['blind_id']]['question_id'], hk[r['blind_id']]['answer']): r['final_label']
             for r in csv.DictReader(hp.open(encoding='utf-8-sig'))}


def mcn(a, b):
    x = sum(p and not q for p, q in zip(a, b)); y = sum(q and not p for p, q in zip(a, b)); n = x+y
    return dict(D_only=x, base_only=y, p=min(1, 2*sum(comb(n, k) for k in range(min(x, y)+1))/2**n) if n else 1.0)


ans = {tuple(k.split('|')): v for k, v in key['answers'].items()}
qids = sorted({q for _, q in ans})
res = {}
for src in ('flash_lite_grader', 'claude', 'claude_with_human_override'):
    if src == 'claude_with_human_override' and not human:
        continue

    def lab(c, q):
        a, llm = ans[(c, q)]
        if not a:
            return 'no_answer'
        if src == 'flash_lite_grader':
            return llm
        if src == 'claude_with_human_override' and (q, a) in human:
            return human[(q, a)]
        return by_text[(q, a)]
    ok = {c: [lab(c, q) == 'correct' for q in qids] for c in ('E5-A', 'E5-B', 'E5-C', 'E5-D')}
    t = {b: mcn(ok['E5-D'], ok[b]) for b in ('E5-C', 'E5-B', 'E5-A')}
    p1, p2 = sorted([t['E5-C']['p'], t['E5-B']['p']])   # Holm over the 2 primary tests
    holm = {p1: min(1, 2*p1), p2: min(1, max(2*p1, p2))}
    for b in ('E5-C', 'E5-B'):
        t[b]['p_holm'] = round(holm[t[b]['p']], 4)
    for b in t:
        t[b]['p'] = round(t[b]['p'], 4)
    res[src] = dict(acc={c: round(sum(v)/len(qids), 4) for c, v in ok.items()}, **{f'D vs {b}': v for b, v in t.items()})
pairs = [(v[1], by_text[(q, v[0])]) for (c, q), v in ans.items() if v[0]]
res['agreement_flashlite_vs_claude'] = dict(
    exact=round(sum(a == b for a, b in pairs)/len(pairs), 3),
    correct_vs_not=round(sum((a == 'correct') == (b == 'correct') for a, b in pairs)/len(pairs), 3),
    n=len(pairs), claude_labels=dict(Counter(b for _, b in pairs)))
(D/'summary_independent.json').write_text(json.dumps(res, indent=2), encoding='utf-8')
print(json.dumps(res, indent=2))
