"""Apply 'drop item numbers inside a GLiNER2 part/panel span, keep the first if none would remain' to the stored mentions
that produced two or more numbered links (multi_number_mentions.json). Usage: <runtime python> gliner_part_spans_real.py <model>"""
import json, sys
from gliner2 import GLiNER2
LABELS = ['number of a table, figure, equation or section', 'label of a part or panel inside a figure or table']
model = GLiNER2.from_pretrained(sys.argv[1], map_location='cpu', local_files_only=True).eval()
for m in json.load(open('multi_number_mentions.json', encoding='utf-8')):
    found = model.extract_entities(m['mention'], LABELS, threshold=.3, include_spans=True).get('entities', {})
    items = sorted(found.get(LABELS[0], []), key=lambda e: e['start'])
    parts = [(e['start'], e['end']) for e in found.get(LABELS[1], [])]
    kept = [e for e in items if not any(a <= e['start'] and e['end'] <= b for a, b in parts)] or items[:1]
    print(m['code'], repr(m['mention']), 'now ->', m['targets'], '| kept numbers:', [e['text'] for e in kept],
          '| parts:', [m['mention'][a:b] for a, b in parts])
