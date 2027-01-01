"""Probe: can GLiNER2 (production checkpoint, no regex) read footnote marks in E5T2 tables and the numbers that open
their footnote lines? Gold pairs table+footnote from frozen_20261128. Prints per pair the marks found in the table, the
labels found in the footnote block, and whether a number matches. No write.

  ../Contract_DL/runtime/windows-env/Scripts/python.exe -X utf8 ../paper_journal/probes/e5t2_gliner2_footnote_probe.py
"""
import json
import os
from pathlib import Path

from gliner2 import GLiNER2

M = GLiNER2.from_pretrained(os.environ['GLINER2_MODEL_PATH'], map_location='cpu', local_files_only=True).eval().to('cuda')
SCHEMA = {'footnote': ['marker::str::the footnote marker attached to a value or name, e.g. *1, 1), (2), †',
                       'number::str::the number inside the marker']}
LABELS = ['footnote marker', 'footnote number']
T2 = Path('research_evaluation_20261030/runs/E5T2/frozen_20261128/E5_gold_evidence.jsonl')


def marks(text):
    found = M.extract_entities(text[:2000], LABELS, threshold=.3, include_spans=True).get('entities', {})
    out = set()
    for rows in found.values():
        for e in rows:
            num = ''.join(c for c in e['text'] if c.isdigit())
            if num and len(num) <= 2:
                out.add(num)
    return out


hit = total = 0
for r in map(json.loads, T2.open(encoding='utf-8')):
    g = [x['production_source'] for x in r['gold_evidence']]
    t = [x for x in g if x.get('layout_type') == 'table']
    f = [x for x in g if x.get('layout_type') != 'table']
    if len(g) < 2 or not t or not f:
        continue
    total += 1
    tm = set().union(*(marks(x['text']) for x in t))
    fm = set().union(*(marks(x['text'][:300]) for x in f))
    hit += bool(tm & fm)
    print(r['question_id'], 'table', sorted(tm)[:10], '| footnote', sorted(fm)[:10], '| match', sorted(tm & fm))
print(f'pairs with a matching mark: {hit}/{total}')
