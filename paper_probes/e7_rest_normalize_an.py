"""Mechanical clean-up of An's E7 round-2 sheet (2026-11-28). No label is invented or changed.

- reviewer '' -> 'An'
- label=correct with blank leaked/missing -> 0 (implied by the rubric); other blanks stay blank
- every row that cannot be fixed mechanically is listed in _flags.csv (blank label, label/count conflict,
  unsupported > cited total, partial without note) and must go to human adjudication.
The original file is kept unchanged.

  python -X utf8 paper_journal/probes/e7_rest_normalize_an.py
"""
import csv
from pathlib import Path

D = Path(r'D:\Django_project\Contract_DL\MultiModelAndExtract\research_evaluation_20261030\runs\E7\rest132\returned')
SRC = D / 'E7_rest132_annotator_1_An_v4.csv'  # v4 = An's final re-export after page fix; v1-v3 kept
rows = list(csv.DictReader(SRC.open(encoding='utf-8-sig')))
assert len(rows) == 132
log, flags = [], []
for r in rows:
    b, L = r['blind_id'], r['label']
    if not r['reviewer']:
        r['reviewer'] = 'An'
    if L == 'correct':
        for k in ('leaked_claims', 'missing_info_items'):
            if not r[k].strip():
                r[k] = '0'
                log.append(dict(blind_id=b, field=k, old='', new='0', why='correct implies 0'))
    n = {k: int(r[k]) if r[k].strip().isdigit() else None
         for k in ('leaked_claims', 'missing_info_items', 'unsupported_citations', 'cited_claims_total')}
    if not L:
        flags.append(dict(blind_id=b, issue='blank_label'))
    if L == 'correct' and (n['leaked_claims'] or n['missing_info_items']):
        flags.append(dict(blind_id=b, issue='correct_but_leak_or_missing>0'))
    if L == 'no_answer' and n['leaked_claims']:
        flags.append(dict(blind_id=b, issue='no_answer_but_leak>0'))
    if None not in (n['unsupported_citations'], n['cited_claims_total']) and n['unsupported_citations'] > n['cited_claims_total']:
        flags.append(dict(blind_id=b, issue='unsupported>cited_total'))
    if n['unsupported_citations'] is None:
        flags.append(dict(blind_id=b, issue='blank_unsupported_citations'))
    if L == 'partial' and not r['note'].strip():
        flags.append(dict(blind_id=b, issue='partial_no_note'))
with (D / 'E7_rest132_annotator_1_An_normalized.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, list(rows[0]))
    w.writeheader()
    w.writerows(rows)
for name, data, cols in (('normalization_log', log, ['blind_id', 'field', 'old', 'new', 'why']),
                         ('flags', flags, ['blind_id', 'issue'])):
    with (D / f'E7_rest132_annotator_1_An_{name}.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(data)
from collections import Counter
print('changes', len(log), 'flags', Counter(x['issue'] for x in flags))
