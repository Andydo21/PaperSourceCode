"""E5T2 Qwen 7B retrieved mode (corrected_qwen/: D = seeds + typed one-hop + links, A-C seeds only): two-human pages.
Questions where D differs from C or from B in flash-lite correctness, plus 3 random concordant questions
(seed 20261211); all A-D answers of those questions, deduplicated, blind to configuration.
Output: runs/E5T2/qwen_retrieved_grading_20261211/{human/*.html|csv, key.json}.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5t2_qwen_retrieved_grading_prep.py
"""
import csv
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners.e5_grading_page import COLS, PAGE

T2 = Path('research_evaluation_20261030/runs/E5T2')
FZ = T2/'frozen_20261128'
RUN = T2/'corrected_qwen'
OUT = T2/'qwen_retrieved_grading_20261211'
CFG = ('E5-A', 'E5-B', 'E5-C', 'E5-D')
qs = {r['question_id']: r for r in csv.DictReader((FZ/'E5_questions.csv').open(encoding='utf-8-sig'))}
ev = {g['question_id']: g for g in map(json.loads, (FZ/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
grades = json.load((RUN/'blind_grades.json').open(encoding='utf-8'))
ans = {}   # (cfg, qid) -> (answer, flash-lite label)
for r in map(json.loads, (RUN/'raw.jsonl').open(encoding='utf-8')):
    a = (r['final_answer'] or '').strip()
    ans[(r['config_id'], r['question_id'])] = (a, grades[f"{r['question_id']}||{a}"]['label'] if a else 'no_answer')
assert len(ans) == 300, len(ans)
ok = {k: v[1] == 'correct' for k, v in ans.items()}
# self-check against the logged summary (D 0.32, C 0.32)
assert sum(ok[('E5-D', q)] for q in qs) == 24 and sum(ok[('E5-C', q)] for q in qs) == 24


def tup(q):
    return '; '.join(f'{k}={q[k]}' for k in ('subject', 'attribute', 'value', 'unit', 'condition') if q[k])


disc = sorted(q for q in qs if ok[('E5-D', q)] != ok[('E5-C', q)] or ok[('E5-D', q)] != ok[('E5-B', q)])
rng = random.Random(20261211)
pick = set(disc) | set(rng.sample(sorted(set(qs) - set(disc)), 3))
hitems = sorted({(qid, ans[(c, qid)][0]) for qid in pick for c in CFG if ans[(c, qid)][0]})
rng.shuffle(hitems)
hkey, hrows = {}, []
for n, (qid, a) in enumerate(hitems, 1):
    bid = f'R{n:03d}'
    hkey[bid] = dict(question_id=qid, answer=a)
    q = qs[qid]
    hrows.append(dict(blind_id=bid, question_id=qid, question=q['question'], reference_answer=q['reference_answer'],
                      gold_tuple=tup(q), candidate_answer=a, label='', leaked_claims='', note=''))
(OUT/'human').mkdir(parents=True, exist_ok=True)
evd = {qid: [dict(page=e.get('page'), breadcrumb=' > '.join(e.get('breadcrumb') or [])[:300], text=e.get('text') or '')
             for e in ev[qid]['gold_evidence']] for qid in pick}
for slot, name in ((1, 'An'), (2, 'reviewer2')):
    with (OUT/'human'/f'E5T2_qwen_retrieved_grading_annotator_{slot}_{name}.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(hrows)
    data = json.dumps(dict(cols=COLS, rows=hrows, ev=evd), ensure_ascii=False).replace('<', '\\u003c')
    (OUT/'human'/f'E5T2_qwen_retrieved_grading_page_annotator_{slot}_{name}.html').write_text(
        PAGE.replace('__SLOT__', str(slot)).replace('__DATA__', data).replace('Chấm E5 test', 'Chấm E5T2 (Qwen, retrieved)'),
        encoding='utf-8')
(OUT/'key.json').write_text(json.dumps(dict(seed=20261211, human=hkey, human_questions=sorted(pick), discordant=disc,
                                            answers={f'{c}|{q}': v for (c, q), v in ans.items()}),
                                       ensure_ascii=False, indent=1), encoding='utf-8')
print('discordant', len(disc), 'human questions', len(pick), 'answers', len(hrows))
