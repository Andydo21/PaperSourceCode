"""Probe: GLiNER2 told in the label description that a footnote marker is a symbol such as *1, 1), (1), †; does it read
marks in E5T2 tables (precision: spans with a symbol vs bare numbers) and how does its word splitter cut "time*2"?"""
import json, os
from pathlib import Path
from gliner2 import GLiNER2
M = GLiNER2.from_pretrained(os.environ['GLINER2_MODEL_PATH'], map_location='cpu', local_files_only=True).eval().to('cuda')
split = M.processor.word_splitter
print('splitter:', [w for w, *_ in split('Standard cycle time*2 0.45 s, cylinder1) and (1) VIN')])
LABELS = {'footnote marker': 'a footnote reference symbol placed right after a value or name, such as *1, *2, 1), (1) or †; '
                             'not a quantity, size, model number or range'}
T2 = Path('research_evaluation_20261030/runs/E5T2/frozen_20261128/E5_gold_evidence.jsonl')
sym = bad = 0
for r in map(json.loads, T2.open(encoding='utf-8')):
    t = [x['production_source'] for x in r['gold_evidence'] if x['production_source'].get('layout_type') == 'table']
    if len(r['gold_evidence']) < 2 or not t: continue
    out = M.extract_entities(t[0]['text'][:2000], LABELS, threshold=.3, include_spans=True).get('entities', {})
    spans = [e['text'] for rows in out.values() for e in rows]
    s = [x for x in spans if any(c in x for c in '*†)')]; sym += len(s); bad += len(spans) - len(s)
    print(r['question_id'], 'with symbol', s[:6], '| bare', [x for x in spans if x not in s][:6])
print('spans with a symbol', sym, 'bare numbers/other', bad)
