"""Blind human grading pages for the 9 new E5 test answers of the 2026-12-11 retrieved rerun (answers whose text has no
existing human label). Same page, columns and gold as evaluation/runners/e5_grading_page.py; blind ids/order from
retrieved_rerun_20261211/human_grading_9_key.json. Output: retrieved_rerun_20261211/human_grading/.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5_rerun_grading_page.py
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners.e5_grading_page import COLS, E5, PAGE

RUN = E5/'retrieved_rerun_20261211'
OUT = RUN/'human_grading'
qcsv = E5/'E5_questions.csv'
gold = {r['question_id']: r for r in csv.DictReader(qcsv.open(encoding='utf-8-sig'))}
ev = {}
for line in (E5/'E5_gold_evidence.jsonl').open(encoding='utf-8'):
    g = json.loads(line)
    ev[g['question_id']] = [dict(page=e.get('page'), breadcrumb=' > '.join(e.get('breadcrumb') or [])[:300],
                                 text=e.get('text') or '') for e in g['gold_evidence']]
answers = {(r['config_id'], r['question_id']): (r['final_answer'] or '').strip()
           for r in map(json.loads, (RUN/'raw.jsonl').open(encoding='utf-8'))}
key = json.loads((RUN/'human_grading_9_key.json').read_text())
rows = []
for bid in sorted(key):
    cfg, qid = key[bid].split('|')
    g = gold[qid]
    assert g['split'] == 'test' and g['adjudication_status'] == 'agreed', qid
    tup = '; '.join(f'{k}={g[k]}' for k in ('subject', 'attribute', 'value', 'unit', 'condition') if g[k])
    rows.append(dict(blind_id=bid, question_id=qid, question=g['question'], reference_answer=g['reference_answer'],
                     gold_tuple=tup, candidate_answer=answers[(cfg, qid)], label='', leaked_claims='', note=''))
assert len(rows) == 9
OUT.mkdir(exist_ok=True)
for slot, name in ((1, 'An'), (2, 'reviewer2')):
    with (OUT/f'E5_rerun_grading_annotator_{slot}_{name}.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(rows)
    data = json.dumps(dict(cols=COLS, rows=rows, ev={q: ev[q] for q in {r['question_id'] for r in rows}}),
                      ensure_ascii=False).replace('<', '\\u003c')
    (OUT/f'E5_rerun_grading_page_annotator_{slot}_{name}.html').write_text(
        PAGE.replace('__SLOT__', str(slot)).replace('__DATA__', data).replace('Chấm E5 test', 'Chấm E5 test (bổ sung 9 câu)'),
        encoding='utf-8')
(OUT/'MANIFEST.json').write_text(json.dumps(dict(
    items=len(rows), source='retrieved_rerun_20261211/raw.jsonl', key_file='human_grading_9_key.json',
    gold_file='E5_questions.csv', gold_sha256=hashlib.sha256(qcsv.read_bytes()).hexdigest(),
    hidden=['config_id', 'evidence_mode', 'AI grade'],
    rule='same rubric as human_grading_20261128; disagreements adjudicated as before'), indent=2), encoding='utf-8')
print(OUT, len(rows))
