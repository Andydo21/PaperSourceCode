"""GLiNER2 identifier reading of multi-number reference mentions with the current schema and with a 'part' kind added,
on CPU (runtime windows-env). Mirrors gliner_entity_service.infer_reference_entities.identify (kind inheritance).
Usage: <runtime python> gliner_part_kind.py <path to gliner2-multi-v1>"""
import sys
from gliner2 import GLiNER2
CURRENT = {'identifier': ['kind::[table|figure|equation|section|step|footnote|clause|reference]::str::what kind of item the label names',
                          'number::str::the number or code of the item, e.g. 3, 3a, IV, 5.2.3, (4), [12], *1']}
WITH_PART = {'identifier': ['kind::[table|figure|equation|section|step|footnote|clause|reference|part]::str::what kind of item the label names; '
                            'part for a part, panel or subfigure inside another item',
                            'number::str::the number or code of the item, e.g. 3, 3a, IV, 5.2.3, (4), [12], *1']}
CASES = [('Figure 1 parts 2 & 3', [('figure', '1')]),            # the wrong link: must not give figure 3
         ('Figure 1 panels (b) and (c)', [('figure', '1')]),
         ('Figs. 1 and 2', [('figure', '1'), ('figure', '2')]),   # right today: must keep both
         ('Figs.2 and 3', [('figure', '2'), ('figure', '3')]),
         ('tables (5 and 6', [('table', '5'), ('table', '6')]),
         ('Figure 1.a and Figure 1.b', [('figure', '1')]),
         ('Fig. 2 c)', [('figure', '2')]),
         ('Table N° 1', [('table', '1')]),
         ('Eqs. (3) and (4)', [('equation', '3'), ('equation', '4')]),
         ('Sections 2 and 3', [('section', '2'), ('section', '3')])]
model = GLiNER2.from_pretrained(sys.argv[1], map_location='cpu', local_files_only=True).eval()
def identify(text, schema):
    found, kind = [], None
    for row in model.extract_json(text, schema, threshold=.3).get('identifier', []):
        kind = row.get('kind') or kind
        number = str(row['number']).strip('()[]*. ').upper() if row.get('number') else ''
        if number:
            found.append((kind, number))
    return found
for name, schema in (('current', CURRENT), ('with part', WITH_PART)):
    ok = 0
    print(f'\n== {name}')
    for text, want in CASES:
        got = [(k, n) for k, n in identify(text, schema) if k != 'part']
        good = sorted(set(got)) == sorted(set((k, n.upper()) for k, n in want))
        ok += good
        print(f"{'OK ' if good else 'BAD'} {text!r:32} -> {identify(text, schema)}")
    print(f'{ok}/{len(CASES)} as wanted')
