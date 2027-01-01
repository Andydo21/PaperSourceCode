"""Final independent grading page (advisor audit, 2026-12-13): the 58 distinct (question, answer) items on which the
available labels (L, Claude, An, reviewer2) disagree on correct vs not correct, from export_audit.py (audit/final_grading/
key.json, blind ids X001-X058, shuffled seed 20261213). Shown blind: no model, format, mode or earlier label; gold answer,
tuple and frozen_20261213 gold evidence, as in the earlier rounds (evaluation/runners/e5_grading_page.py).
Output: audit/final_grading/E5T2_final_grading_page_grader_3.html + blank CSV. Run from MultiModelAndExtract.
"""
import csv, json, sys
from pathlib import Path
sys.path.insert(0, '.')
from evaluation.runners.e5_grading_page import COLS, PAGE

T2 = Path('research_evaluation_20261030/runs/E5T2')
FG = T2 / 'final_results_20261212' / 'audit' / 'final_grading'
key = json.loads((FG / 'key.json').read_text(encoding='utf-8'))
qs = {r['question_id']: r for r in csv.DictReader((T2 / 'frozen_20261213' / 'E5_questions.csv').open(encoding='utf-8-sig'))}
ev = {g['question_id']: g for g in map(json.loads, (T2 / 'frozen_20261213' / 'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
tup = lambda q: '; '.join(f'{k}={q[k]}' for k in ('subject', 'attribute', 'value', 'unit', 'condition') if q[k])
rows = [dict(blind_id=bid, question_id=e['question_id'], question=qs[e['question_id']]['question'],
             reference_answer=qs[e['question_id']]['reference_answer'], gold_tuple=tup(qs[e['question_id']]),
             candidate_answer=e['answer'], label='', leaked_claims='', note='') for bid, e in sorted(key.items())]
evd = {q: [dict(page=x.get('page'), breadcrumb=' > '.join(x.get('breadcrumb') or [])[:300], text=x.get('text') or '')
           for x in ev[q]['gold_evidence']] for q in {r['question_id'] for r in rows}}
with (FG / 'E5T2_final_grading_grader_3.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(rows)
data = json.dumps(dict(cols=COLS, rows=rows, ev=evd), ensure_ascii=False).replace('<', '\\u003c')
page = (PAGE.replace('e5_grading___SLOT__', 'e5t2_final_grading___SLOT__')   # own browser storage key, not the earlier rounds'
        .replace('__SLOT__', '3').replace('__DATA__', data).replace('Chấm E5 test', 'Chấm E5T2 vòng cuối').replace('Chấm E5 ·', 'Chấm E5T2 vòng cuối ·'))
assert 'e5_grading_' not in page and '__' not in page.split('<script>')[0]
(FG / 'E5T2_final_grading_page_grader_3.html').write_text(page, encoding='utf-8')
print(len(rows), 'items,', len(evd), 'questions ->', FG)
