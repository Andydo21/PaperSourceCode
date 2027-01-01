"""OCR-fix rerun: one blind human page for every answer now in use (any format, any set) that came from a *_ocrfix run
and whose text differs from the answer used before the rerun for the same (set, format, question) and from every text
on an earlier relink page. Dedup by (question, text); shown without model/format/mode; frozen_20261213 gold evidence.
Output: runs/E5T2/ocrfix_grading_20261213/{human/*.html|csv, key.json}. Run from final_results_20261212."""
import csv, json, random, sys
from pathlib import Path
sys.path.insert(0, '.'); sys.path.insert(0, '../../../..')
import build_final_results as b
from evaluation.runners.e5_grading_page import COLS, PAGE
T2 = b.E5T2; FZ = T2/'frozen_20261213'; OUT = T2/'ocrfix_grading_20261213'
new = {n: b.load_set(n) for n in b.SETS}
for n in b.SETS:
    raw, *rest = b.SETS[n]
    b.SETS[n] = ([s for s in raw if '_ocrfix' not in s[0]] if isinstance(raw, list) else raw, *rest)
old = {n: b.load_set(n) for n in b.SETS}
seen = {(e['question_id'], b.norm(e['answer'])) for k in ('relink_grading_20261212',)
        for e in json.loads((T2/k/'key.json').read_text(encoding='utf-8'))['human'].values()}
need = {}
for n, s in new.items():
    prev = {(r['config_id'], r['question_id']): b.norm(r['final_answer']) for r in old[n]['rows']}
    for r in s['rows']:
        a = (r.get('final_answer') or '').strip()
        if '_ocrfix' in r['_src'] and a and b.norm(a) != prev.get((r['config_id'], r['question_id'])) \
                and (r['question_id'], b.norm(a)) not in seen:
            need.setdefault((r['question_id'], b.norm(a)), dict(answer=a, uses=[]))['uses'].append(f"{b.SET_FILE[n]}|{r['config_id']}")
m_key = json.loads((T2/'relink2_grading_20261213'/'key.json').read_text(encoding='utf-8'))['human']
m_texts = {(e['question_id'], b.norm(e['answer'])) for e in m_key.values()}
for n, s in new.items():   # unlabelled M (number-paren) texts still in use join this page
    for r in s['rows']:
        k = (r['question_id'], b.norm(r.get('final_answer')))
        if k in m_texts and f"{b.SET_FILE[n]}|{r['config_id']}" not in need.get(k, {}).get('uses', []):
            need.setdefault(k, dict(answer=(r['final_answer'] or '').strip(), uses=[]))['uses'].append(f"{b.SET_FILE[n]}|{r['config_id']}")
qs = {r['question_id']: r for r in csv.DictReader((FZ/'E5_questions.csv').open(encoding='utf-8-sig'))}
ev = {g['question_id']: g for g in map(json.loads, (FZ/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
items = sorted(need); random.Random(20261213).shuffle(items)
tup = lambda q: '; '.join(f'{k}={q[k]}' for k in ('subject', 'attribute', 'value', 'unit', 'condition') if q[k])
hkey, rows = {}, []
for i, k in enumerate(items, 1):
    bid = f'O{i:03d}'; qid = k[0]; q = qs[qid]
    hkey[bid] = dict(question_id=qid, answer=need[k]['answer'], uses=need[k]['uses'])
    rows.append(dict(blind_id=bid, question_id=qid, question=q['question'], reference_answer=q['reference_answer'],
                     gold_tuple=tup(q), candidate_answer=need[k]['answer'], label='', leaked_claims='', note=''))
(OUT/'human').mkdir(parents=True, exist_ok=True)
evd = {qid: [dict(page=e.get('page'), breadcrumb=' > '.join(e.get('breadcrumb') or [])[:300], text=e.get('text') or '')
             for e in ev[qid]['gold_evidence']] for qid in {k[0] for k in items}}
for slot, who in ((1, 'An'), (2, 'reviewer2')):
    with (OUT/'human'/f'E5T2_ocrfix_grading_annotator_{slot}_{who}.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(rows)
    data = json.dumps(dict(cols=COLS, rows=rows, ev=evd), ensure_ascii=False).replace('<', '\\u003c')
    (OUT/'human'/f'E5T2_ocrfix_grading_page_annotator_{slot}_{who}.html').write_text(
        PAGE.replace('__SLOT__', str(slot)).replace('__DATA__', data).replace('Chấm E5 test', 'Chấm E5T2 OCR-fix'), encoding='utf-8')
(OUT/'key.json').write_text(json.dumps(dict(seed=20261213, human=hkey), ensure_ascii=False, indent=1), encoding='utf-8')
from collections import Counter
print('answers to grade', len(rows), '| questions', len({k[0] for k in items}),
      '| uses per set', Counter(u.split('|')[0] for v in need.values() for u in v['uses']))
# relink2 (M) texts no longer in use after the OCR fix: their labels are not needed
m = json.loads((T2/'relink2_grading_20261213'/'key.json').read_text(encoding='utf-8'))['human']
cur = {(r['question_id'], b.norm(r['final_answer'])) for s in new.values() for r in s['rows']}
print('M items still in use', sum((e['question_id'], b.norm(e['answer'])) in cur for e in m.values()), '/', len(m))
