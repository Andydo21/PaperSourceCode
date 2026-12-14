"""GLiNER2 entity spans inside a multi-number mention: item numbers vs part/panel labels; numbers found as part labels
would be dropped from the identifiers. Usage: <runtime python> gliner_part_spans.py <path to gliner2-multi-v1>"""
import sys
from gliner2 import GLiNER2
CASES = [('Figure 1 parts 2 & 3', {'1'}), ('Figure 1 panels (b) and (c)', {'1'}), ('Figure 1.a and Figure 1.b', {'1'}),
         ('Fig. 2 c) and d)', {'2'}), ('Figs. 1 and 2', {'1', '2'}), ('Figs.2 and 3', {'2', '3'}),
         ('tables (5 and 6', {'5', '6'}), ('Eqs. (3) and (4)', {'3', '4'}), ('Sections 2 and 3', {'2', '3'})]
LABELS = ['number of a table, figure, equation or section', 'label of a part or panel inside a figure or table']
model = GLiNER2.from_pretrained(sys.argv[1], map_location='cpu', local_files_only=True).eval()
ok = 0
for text, want in CASES:
    found = model.extract_entities(text, LABELS, threshold=.3, include_confidence=True).get('entities', {})
    items = {str(e['text'] if isinstance(e, dict) else e).strip('()[]. ') for e in found.get(LABELS[0], [])}
    parts = {str(e['text'] if isinstance(e, dict) else e).strip('()[]. ') for e in found.get(LABELS[1], [])}
    numbers = {''.join(c for c in x if c.isalnum()) for x in items}
    numbers = {n for n in numbers if any(c.isdigit() for c in n)}
    good = {''.join(c for c in n if c.isdigit()) for n in numbers} == want
    ok += good
    print(f"{'OK ' if good else 'BAD'} {text!r:32} items={sorted(items)} parts={sorted(parts)}")
print(f'{ok}/{len(CASES)}')

print('\n== item numbers inside a part span dropped (span positions)')
ok = 0
for text, want in CASES:
    found = model.extract_entities(text, LABELS, threshold=.3, include_spans=True, include_confidence=True).get('entities', {})
    parts = [(e['start'], e['end']) for e in found.get(LABELS[1], [])]
    kept = [e for e in found.get(LABELS[0], []) if not any(a <= e['start'] and e['end'] <= b for a, b in parts)]
    numbers = {''.join(c for c in e['text'] if c.isdigit()) for e in kept} - {''}
    good = numbers == want
    ok += good
    print(f"{'OK ' if good else 'BAD'} {text!r:32} kept={[e['text'] for e in kept]} parts={[text[a:b] for a, b in parts]}")
print(f'{ok}/{len(CASES)}')
