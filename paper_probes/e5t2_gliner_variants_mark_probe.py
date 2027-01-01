"""Probe: other local GLiNER checkpoints (gliner2.5-multi-v1 via gliner2, gliner-relex-multi-v1.0 via gliner) read each
E5T2 gold table row alone with a described "footnote marker" label. Counts spans with a mark symbol vs bare numbers."""
import json, sys
from pathlib import Path
R = '../Contract_DL/runtime/models/'
DESC = ('a footnote reference symbol placed right after a value or name, such as *1, *2, 1), (1) or †; '
        'not a quantity, size, model number or range')
which = sys.argv[1]
if which == 'gliner2.5':
    from gliner2 import GLiNER2
    from gliner2 import AutoExtractor; M = AutoExtractor.from_pretrained(R + 'gliner2.5-multi-v1', map_location='cuda', local_files_only=True).eval()
    read = lambda row: [e['text'] for rows in M.extract_entities(row, {'footnote marker': DESC}, threshold=.3,
                        include_spans=True).get('entities', {}).values() for e in rows]
else:
    from gliner import GLiNER
    M = GLiNER.from_pretrained(R + 'gliner-relex-multi-v1.0', local_files_only=True).to('cuda')
    read = lambda row: [e['text'] for e in M.predict_entities(row, ['footnote marker'], threshold=.3)]
T2 = Path('research_evaluation_20261030/runs/E5T2/frozen_20261128/E5_gold_evidence.jsonl')
sym = bad = 0
for r in map(json.loads, T2.open(encoding='utf-8')):
    t = [x['production_source'] for x in r['gold_evidence'] if x['production_source'].get('layout_type') == 'table']
    if len(r['gold_evidence']) < 2 or not t: continue
    spans = [s for row in t[0]['text'].split('\n') if row.strip() for s in read(row)]
    s = [x for x in spans if any(c in x for c in '*†)')]; sym += len(s); bad += len(spans) - len(s)
    print(r['question_id'], 'with symbol', s[:8], '| bare', [x for x in spans if x not in s][:5])
print(which, 'spans with a symbol', sym, 'bare numbers/other', bad)
