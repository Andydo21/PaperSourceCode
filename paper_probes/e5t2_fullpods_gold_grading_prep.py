"""E5T2 gold, Full Pods rerun (fullpods_gold_<model>): one blind human page for every new D_full answer that falls on a
question of the earlier human grading set and has no human label yet (its text differs from every answer already
labelled for that question). Answers are deduplicated across generators, shuffled, and shown without generator/config.
Qwen items are added automatically once fullpods_gold_Qwen2.5-VL-7B-Instruct-AWQ exists (rerun this script).
Output: runs/E5T2/fullpods_gold_grading_20261212/{human/*.html|csv, key.json}; key maps blind_id -> (question, answer,
uses = [generator]) so the labels can be split back per row.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5t2_fullpods_gold_grading_prep.py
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
OUT = T2/'fullpods_gold_grading_20261212'
# generator -> (Full Pods gold run, earlier human grading folder, key prefix in that folder's answers)
RUNS = {'gemini-3.5-flash-lite': ('fullpods_gold_gemini-3.5-flash-lite', 'gemini_gold_grading_20261211', 'gemini-3.5-flash-lite|'),
        'gemini-3.5-flash': ('fullpods_gold_gemini-3.5-flash', 'gemini_gold_grading_20261211', 'gemini-3.5-flash|'),
        'Qwen/Qwen2.5-VL-7B-Instruct-AWQ': ('fullpods_gold_Qwen2.5-VL-7B-Instruct-AWQ', 'qwen_gold_grading_20261211', '')}
norm = lambda s: ' '.join((s or '').split())
qs = {r['question_id']: r for r in csv.DictReader((FZ/'E5_questions.csv').open(encoding='utf-8-sig'))}
ev = {g['question_id']: g for g in map(json.loads, (FZ/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}


def tup(q):
    return '; '.join(f'{k}={q[k]}' for k in ('subject', 'attribute', 'value', 'unit', 'condition') if q[k])


need = {}   # (qid, answer) -> [generators]
for gen, (run, gdir, prefix) in RUNS.items():
    if not (T2/run/'raw.jsonl').exists():
        print('skip (no run yet):', gen)
        continue
    key = json.loads((T2/gdir/'key.json').read_text(encoding='utf-8'))
    labelled = {(e['question_id'], norm(e['answer'])) for e in key['human'].values()}
    for r in map(json.loads, (T2/run/'raw.jsonl').open(encoding='utf-8')):
        a = (r['final_answer'] or '').strip()
        if r['ok'] and a and r['question_id'] in key['human_questions'] and (r['question_id'], norm(a)) not in labelled:
            need.setdefault((r['question_id'], a), []).append(gen)

items = sorted(need)
random.Random(20261212).shuffle(items)
hkey, hrows = {}, []
for n, (qid, a) in enumerate(items, 1):
    bid = f'F{n:02d}'
    hkey[bid] = dict(question_id=qid, answer=a, uses=need[(qid, a)])
    q = qs[qid]
    hrows.append(dict(blind_id=bid, question_id=qid, question=q['question'], reference_answer=q['reference_answer'],
                      gold_tuple=tup(q), candidate_answer=a, label='', leaked_claims='', note=''))
(OUT/'human').mkdir(parents=True, exist_ok=True)
evd = {qid: [dict(page=e.get('page'), breadcrumb=' > '.join(e.get('breadcrumb') or [])[:300], text=e.get('text') or '')
             for e in ev[qid]['gold_evidence']] for qid in {q for q, _ in items}}
for slot, name in ((1, 'An'), (2, 'reviewer2')):
    with (OUT/'human'/f'E5T2_fullpods_gold_grading_annotator_{slot}_{name}.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(hrows)
    data = json.dumps(dict(cols=COLS, rows=hrows, ev=evd), ensure_ascii=False).replace('<', '\\u003c')
    (OUT/'human'/f'E5T2_fullpods_gold_grading_page_annotator_{slot}_{name}.html').write_text(
        PAGE.replace('__SLOT__', str(slot)).replace('__DATA__', data).replace('Chấm E5 test', 'Chấm E5T2 Full Pods gold'),
        encoding='utf-8')
(OUT/'key.json').write_text(json.dumps(dict(seed=20261212, human=hkey), ensure_ascii=False, indent=1), encoding='utf-8')
print('answers to grade', len(hrows), '| per generator', {g: sum(g in v for v in need.values()) for g in RUNS})
