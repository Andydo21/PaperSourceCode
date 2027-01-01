"""Probe: footnote targets fixed by Surya (layout `footnote` / reading stream `footnote`); GLiNER2 reads each footnote
line's own label ("*2", "1)", "(1)") and the table is searched for that same label text. No hand-written pattern: the
label form comes from the document. E5T2 gold table+footnote pairs; no write.

  ../Contract_DL/runtime/windows-env/Scripts/python.exe -X utf8 ../paper_journal/probes/e5t2_surya_footnote_probe.py
"""
import json
import os
from pathlib import Path

from gliner2 import GLiNER2

M = GLiNER2.from_pretrained(os.environ['GLINER2_MODEL_PATH'], map_location='cpu', local_files_only=True).eval().to('cuda')
LABELS = ['footnote marker']
T2 = Path('research_evaluation_20261030/runs/E5T2/frozen_20261128/E5_gold_evidence.jsonl')
surya_footnote = lambda s: s.get('layout_type') == 'footnote' or s.get('reading_stream_kind') == 'footnote'


def labels(text):
    """Marker texts GLiNER2 finds in a footnote block (its own labels)."""
    found = M.extract_entities(text[:2000], LABELS, threshold=.3, include_spans=True).get('entities', {})
    return {e['text'].strip() for rows in found.values() for e in rows if any(c.isdigit() for c in e['text'])}


n = linked = 0
for r in map(json.loads, T2.open(encoding='utf-8')):
    g = [x['production_source'] for x in r['gold_evidence']]
    t = [x for x in g if x.get('layout_type') == 'table']
    f = [x for x in g if x.get('layout_type') != 'table']
    if len(g) < 2 or not t or not f:
        continue
    if not any(surya_footnote(x) for x in f):
        print(r['question_id'], 'footnote not typed by Surya:', [x.get('layout_type') for x in f])
        continue
    n += 1
    own = set().union(*(labels(x['text']) for x in f if surya_footnote(x)))
    table = ' '.join(x['text'] for x in t)
    inside = sorted(l for l in own if l in table)
    linked += bool(inside)
    print(r['question_id'], 'footnote labels', sorted(own), '| found in table', inside)
print(f'Surya-typed pairs: {n}; linked: {linked}')
