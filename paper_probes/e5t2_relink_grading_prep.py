"""E5T2 after the footnote-mark relink: one blind human page for every rerun D_full answer (fullpods*_relink) whose text
matches no answer already in the final predictions of that set for that question (E5T2_package_20261212_Dfull/predictions).
Deduplicated across generators and modes, shuffled, shown without generator/config/mode.
Output: runs/E5T2/relink_grading_20261212/{human/*.html|csv, key.json}; key maps blind_id -> (question, answer, uses).

  Second round (number-paren marks): RELINK_GRADING=relink2_grading_20261213 RELINK_PREFIX=M RELINK_SEEN=relink_grading_20261212
  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5t2_relink_grading_prep.py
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
PRED = T2/'E5T2_package_20261212_Dfull/predictions'
import os
OUT = T2/os.environ.get('RELINK_GRADING', 'relink_grading_20261212')
BID = os.environ.get('RELINK_PREFIX', 'L')
# texts already on an earlier relink page (key.json) are not shown again
SEEN = {(e['question_id'], ' '.join(e['answer'].split())) for k in filter(None, os.environ.get('RELINK_SEEN', '').split(','))
        for e in json.loads((T2/k/'key.json').read_text(encoding='utf-8'))['human'].values()}
QW = 'Qwen2.5-VL-7B-Instruct-AWQ'
# set name in predictions -> relink run folder
RUNS = {'qwen_gold': f'fullpods_gold_{QW}_relink', 'qwen_retrieved': f'fullpods_{QW}_relink',
        'gemini_lite_gold': 'fullpods_gold_gemini-3.5-flash-lite_relink', 'gemini_lite_retrieved': 'fullpods_gemini-3.5-flash-lite_relink',
        'gemini_flash_gold': 'fullpods_gold_gemini-3.5-flash_relink', 'gemini_flash_retrieved': 'fullpods_gemini-3.5-flash_relink'}
norm = lambda s: ' '.join((s or '').split())
qs = {r['question_id']: r for r in csv.DictReader((FZ/'E5_questions.csv').open(encoding='utf-8-sig'))}
ev = {g['question_id']: g for g in map(json.loads, (FZ/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}


def tup(q):
    return '; '.join(f'{k}={q[k]}' for k in ('subject', 'attribute', 'value', 'unit', 'condition') if q[k])


need = {}   # (qid, answer) -> [set names]
for name, run in RUNS.items():
    labelled = {(r['question_id'], norm(r.get('final_answer'))) for r in map(json.loads, (PRED/f'{name}.jsonl').open(encoding='utf-8'))}
    for r in map(json.loads, (T2/run/'raw.jsonl').open(encoding='utf-8')):
        a = (r['final_answer'] or '').strip()
        if r['ok'] and a and (r['question_id'], norm(a)) not in labelled and (r['question_id'], norm(a)) not in SEEN:
            need.setdefault((r['question_id'], a), []).append(name)

items = sorted(need)
random.Random(20261212).shuffle(items)
hkey, hrows = {}, []
for n, (qid, a) in enumerate(items, 1):
    bid = f'{BID}{n:02d}'
    hkey[bid] = dict(question_id=qid, answer=a, uses=need[(qid, a)])
    q = qs[qid]
    hrows.append(dict(blind_id=bid, question_id=qid, question=q['question'], reference_answer=q['reference_answer'],
                      gold_tuple=tup(q), candidate_answer=a, label='', leaked_claims='', note=''))
(OUT/'human').mkdir(parents=True, exist_ok=True)
evd = {qid: [dict(page=e.get('page'), breadcrumb=' > '.join(e.get('breadcrumb') or [])[:300], text=e.get('text') or '')
             for e in ev[qid]['gold_evidence']] for qid in {q for q, _ in items}}
for slot, who in ((1, 'An'), (2, 'reviewer2')):
    with (OUT/'human'/f'E5T2_relink_grading_annotator_{slot}_{who}.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(hrows)
    data = json.dumps(dict(cols=COLS, rows=hrows, ev=evd), ensure_ascii=False).replace('<', '\\u003c')
    (OUT/'human'/f'E5T2_relink_grading_page_annotator_{slot}_{who}.html').write_text(
        PAGE.replace('__SLOT__', str(slot)).replace('__DATA__', data).replace('Chấm E5 test', 'Chấm E5T2 relink'),
        encoding='utf-8')
(OUT/'key.json').write_text(json.dumps(dict(seed=20261212, human=hkey), ensure_ascii=False, indent=1), encoding='utf-8')
print('answers to grade', len(hrows), '| per set', {s: sum(s in v for v in need.values()) for s in RUNS})
