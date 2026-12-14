"""E5T2 Gemini gold mode (run_gemini/ = flash-lite, run_gemini-3.5-flash/): two-human blind pages.
Per generator, questions where D differs from C or from B in flash-lite-grader correctness, plus 3 random concordant
questions (seed 20261211); the B, C and D answers (the configurations compared) of those questions for both generators, deduplicated by (question, answer).
Output: runs/E5T2/gemini_gold_grading_20261211/{human/*.html|csv, key.json}.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5t2_gemini_gold_grading_prep.py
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
OUT = T2/'gemini_gold_grading_20261211'
RUNS = {'gemini-3.5-flash-lite': T2/'run_gemini', 'gemini-3.5-flash': T2/'run_gemini-3.5-flash'}
CFG = ('E5-A', 'E5-B', 'E5-C', 'E5-D')
EXPECT = {'gemini-3.5-flash-lite': (56, 59), 'gemini-3.5-flash': (58, 60)}   # D, C correct in tab:e5t2 (.747/.787, .773/.800)
qs = {r['question_id']: r for r in csv.DictReader((FZ/'E5_questions.csv').open(encoding='utf-8-sig'))}
ev = {g['question_id']: g for g in map(json.loads, (FZ/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
ans = {}   # (model, cfg, qid) -> (answer, grade)
for m, d in RUNS.items():
    for r in map(json.loads, (d/'E5_raw_results.jsonl').open(encoding='utf-8')):
        if r['evidence_mode'] == 'gold':
            a = (r['final_answer'] or '').strip()
            ans[(m, r['config_id'], r['question_id'])] = (a, r['grade'] if a else 'no_answer')
assert len(ans) == 600, len(ans)
ok = {k: v[1] == 'correct' for k, v in ans.items()}
for m, (d_ok, c_ok) in EXPECT.items():
    got = (sum(ok[(m, 'E5-D', q)] for q in qs), sum(ok[(m, 'E5-C', q)] for q in qs))
    assert got == (d_ok, c_ok), (m, got)


def tup(q):
    return '; '.join(f'{k}={q[k]}' for k in ('subject', 'attribute', 'value', 'unit', 'condition') if q[k])


disc = {m: sorted(q for q in qs if ok[(m, 'E5-D', q)] != ok[(m, 'E5-C', q)] or ok[(m, 'E5-D', q)] != ok[(m, 'E5-B', q)])
        for m in RUNS}
rng = random.Random(20261211)
allq = set().union(*disc.values())
pick = allq | set(rng.sample(sorted(set(qs) - allq), 3))
hitems = sorted({(qid, ans[(m, c, qid)][0]) for m in RUNS for qid in pick for c in CFG[1:] if ans[(m, c, qid)][0]})
rng.shuffle(hitems)
hkey, hrows = {}, []
for n, (qid, a) in enumerate(hitems, 1):
    bid = f'G{n:03d}'
    hkey[bid] = dict(question_id=qid, answer=a)
    q = qs[qid]
    hrows.append(dict(blind_id=bid, question_id=qid, question=q['question'], reference_answer=q['reference_answer'],
                      gold_tuple=tup(q), candidate_answer=a, label='', leaked_claims='', note=''))
(OUT/'human').mkdir(parents=True, exist_ok=True)
evd = {qid: [dict(page=e.get('page'), breadcrumb=' > '.join(e.get('breadcrumb') or [])[:300], text=e.get('text') or '')
             for e in ev[qid]['gold_evidence']] for qid in pick}
for slot, name in ((1, 'An'), (2, 'reviewer2')):
    with (OUT/'human'/f'E5T2_gemini_gold_grading_annotator_{slot}_{name}.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(hrows)
    data = json.dumps(dict(cols=COLS, rows=hrows, ev=evd), ensure_ascii=False).replace('<', '\\u003c')
    (OUT/'human'/f'E5T2_gemini_gold_grading_page_annotator_{slot}_{name}.html').write_text(
        PAGE.replace('__SLOT__', str(slot)).replace('__DATA__', data).replace('Chấm E5 test', 'Chấm E5T2 (Gemini, gold)'),
        encoding='utf-8')
(OUT/'key.json').write_text(json.dumps(dict(seed=20261211, human=hkey, human_questions=sorted(pick), discordant=disc,
                                            answers={f'{m}|{c}|{q}': v for (m, c, q), v in ans.items()}),
                                       ensure_ascii=False, indent=1), encoding='utf-8')
print('discordant', {m: len(v) for m, v in disc.items()}, 'human questions', len(pick), 'answers', len(hrows))
