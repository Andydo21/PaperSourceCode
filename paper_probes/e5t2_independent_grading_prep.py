"""E5T2 retrieved, Gemini runs: prepare independent grading of D_full (fullpods_<m>) vs C seeds-only (seedbase_<m>).
1. Claude (different vendor) batches: every unique (question, answer) of D_full and C_seed for flash-lite and flash,
   blind (no model/config/LLM label), same reference + gold tuple the flash-lite grader saw.
2. Two-human blind pages: all questions where D and C differ in flash-lite correctness (11) or flash (7), plus 3 random
   concordant questions per model (seed 20261211); D and C answers of those questions, deduplicated.
Output: runs/E5T2/independent_grading_20261211/{claude/batch_k.csv, human/*.html|csv, key.json}.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5t2_independent_grading_prep.py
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
OUT = T2/'independent_grading_20261211'
MODELS = ('gemini-3.5-flash-lite', 'gemini-3.5-flash')
qs = {r['question_id']: r for r in csv.DictReader((FZ/'E5_questions.csv').open(encoding='utf-8-sig'))}
ev = {g['question_id']: g for g in map(json.loads, (FZ/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}


def load(d, cfg=None):
    g = json.loads((T2/d/'blind_grades.json').read_text(encoding='utf-8'))
    out = {}
    for r in map(json.loads, (T2/d/'raw.jsonl').open(encoding='utf-8')):
        if r['ok'] and (cfg is None or r['config_id'] == cfg):
            a = (r['final_answer'] or '').strip()
            out[r['question_id']] = (a, (g.get(f"{r['question_id']}||{a}") or {}).get('label', 'no_answer') if a else 'no_answer')
    return out


ans = {}   # (model, cfg, qid) -> (answer, llm_label)
for m in MODELS:
    for qid, v in load(f'fullpods_{m}').items():
        ans[(m, 'D_full', qid)] = v
    for qid, v in load(f'seedbase_{m}', 'E5-C').items():
        ans[(m, 'C_seed', qid)] = v
assert len(ans) == 300, len(ans)


def tup(q):
    return '; '.join(f'{k}={q[k]}' for k in ('subject', 'attribute', 'value', 'unit', 'condition') if q[k])


# 1. Claude batches
uniq = sorted({(qid, a) for (m, c, qid), (a, _) in ans.items() if a})
random.Random(20261211).shuffle(uniq)
key = {}
(OUT/'claude').mkdir(parents=True, exist_ok=True)
rows = []
for n, (qid, a) in enumerate(uniq, 1):
    bid = f'T2C_{n:03d}'
    key[bid] = dict(question_id=qid, answer=a, uses=[f'{m}|{c}' for (m, c, q), (x, _) in ans.items() if q == qid and x == a])
    q = qs[qid]
    rows.append(dict(blind_id=bid, question=q['question'], reference_answer=q['reference_answer'], gold_tuple=tup(q), candidate_answer=a))
size = -(-len(rows)//4)
for b in range(4):
    with (OUT/'claude'/f'batch_{b+1}.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows[b*size:(b+1)*size])
empty = sorted({qid for (m, c, qid), (a, _) in ans.items() if not a})

# 2. human pages
pick = set()
rng = random.Random(20261211)
for m in MODELS:
    disc = sorted(q for q in qs if (ans[(m, 'D_full', q)][1] == 'correct') != (ans[(m, 'C_seed', q)][1] == 'correct'))
    conc = sorted(set(qs) - set(disc))
    pick |= set(disc) | set(rng.sample(conc, 3))
hitems = sorted({(qid, ans[(m, c, qid)][0]) for qid in pick for m in MODELS for c in ('D_full', 'C_seed') if ans[(m, c, qid)][0]})
rng.shuffle(hitems)
hkey, hrows = {}, []
for n, (qid, a) in enumerate(hitems, 1):
    bid = f'H{n:02d}'
    hkey[bid] = dict(question_id=qid, answer=a)
    q = qs[qid]
    hrows.append(dict(blind_id=bid, question_id=qid, question=q['question'], reference_answer=q['reference_answer'],
                      gold_tuple=tup(q), candidate_answer=a, label='', leaked_claims='', note=''))
(OUT/'human').mkdir(exist_ok=True)
evd = {qid: [dict(page=e.get('page'), breadcrumb=' > '.join(e.get('breadcrumb') or [])[:300], text=e.get('text') or '')
             for e in ev[qid]['gold_evidence']] for qid in pick}
for slot, name in ((1, 'An'), (2, 'reviewer2')):
    with (OUT/'human'/f'E5T2_grading_annotator_{slot}_{name}.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(hrows)
    data = json.dumps(dict(cols=COLS, rows=hrows, ev=evd), ensure_ascii=False).replace('<', '\\u003c')
    (OUT/'human'/f'E5T2_grading_page_annotator_{slot}_{name}.html').write_text(
        PAGE.replace('__SLOT__', str(slot)).replace('__DATA__', data).replace('Chấm E5 test', 'Chấm E5T2'), encoding='utf-8')
(OUT/'key.json').write_text(json.dumps(dict(seed=20261211, claude=key, human=hkey, human_questions=sorted(pick),
                                            empty_answers=empty,
                                            answers={f'{m}|{c}|{q}': v for (m, c, q), v in ans.items()}),
                                       ensure_ascii=False, indent=1), encoding='utf-8')
print('claude items', len(rows), 'batch size', size, '| human questions', len(pick), 'answers', len(hrows), '| empty', empty)
