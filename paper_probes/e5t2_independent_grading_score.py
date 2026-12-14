"""Score E5T2 retrieved D_full vs C_seed (Gemini flash-lite, flash) with the independent Claude Sonnet labels
(independent_grading_20261211/claude/grades_batch_*.json) and, when present, the adjudicated human labels
(human/E5T2_adjudicated.csv: blind_id,final_label). Reports accuracy, exact McNemar, and agreement with flash-lite.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5t2_independent_grading_score.py
"""
import csv
import json
from collections import Counter
from math import comb
from pathlib import Path

D = Path('research_evaluation_20261030/runs/E5T2/independent_grading_20261211')
key = json.loads((D/'key.json').read_text(encoding='utf-8'))
claude = {}
for p in sorted((D/'claude').glob('grades_batch_*.json')):
    claude.update(json.loads(p.read_text(encoding='utf-8')))
missing = sorted(set(key['claude']) - set(claude))
assert not missing, f'{len(missing)} Claude labels missing'
by_text = {(v['question_id'], v['answer']): claude[b]['label'] for b, v in key['claude'].items()}
human = {}
hp = D/'human'/'E5T2_adjudicated.csv'
if hp.exists():
    hk = key['human']
    human = {(hk[r['blind_id']]['question_id'], hk[r['blind_id']]['answer']): r['final_label']
             for r in csv.DictReader(hp.open(encoding='utf-8-sig'))}


def mcn(a, b):
    x = sum(p and not q for p, q in zip(a, b)); y = sum(q and not p for p, q in zip(a, b)); n = x+y
    return dict(D_only=x, C_only=y, p=round(min(1, 2*sum(comb(n, k) for k in range(min(x, y)+1))/2**n), 4) if n else 1.0)


ans = {tuple(k.split('|')): v for k, v in key['answers'].items()}
qids = sorted({q for _, _, q in ans})
res = {}
for m in ('gemini-3.5-flash-lite', 'gemini-3.5-flash'):
    for src in ('flash_lite_grader', 'claude', 'claude_with_human_override'):
        def lab(c, q):
            a, llm = ans[(m, c, q)]
            if not a:
                return 'no_answer'
            if src == 'flash_lite_grader':
                return llm
            if src == 'claude_with_human_override' and (q, a) in human:
                return human[(q, a)]
            return by_text[(q, a)]
        if src == 'claude_with_human_override' and not human:
            continue
        d = [lab('D_full', q) == 'correct' for q in qids]
        c = [lab('C_seed', q) == 'correct' for q in qids]
        res[f'{m} / {src}'] = dict(D=round(sum(d)/len(qids), 4), C=round(sum(c)/len(qids), 4), **mcn(d, c))
pairs = [(v[1], by_text[(q, v[0])]) for (m, c, q), v in ans.items() if v[0]]
res['agreement_flashlite_vs_claude'] = dict(
    exact=round(sum(a == b for a, b in pairs)/len(pairs), 3),
    correct_vs_not=round(sum((a == 'correct') == (b == 'correct') for a, b in pairs)/len(pairs), 3),
    n=len(pairs), claude_labels=dict(Counter(b for _, b in pairs)))
(D/'summary_independent.json').write_text(json.dumps(res, indent=2), encoding='utf-8')
print(json.dumps(res, indent=2))
