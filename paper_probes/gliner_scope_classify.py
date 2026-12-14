"""GLiNER2 classify_text on a multi-number reference mention: one item with its parts, or several items?
Usage: <runtime python> gliner_scope_classify.py <path to gliner2-multi-v1>"""
import sys
from gliner2 import GLiNER2
CASES = [('Figure 1 parts 2 & 3', 'one'), ('Figure 1 panels (b) and (c)', 'one'), ('Figure 1.a and Figure 1.b', 'one'),
         ('Fig. 2 c) and d)', 'one'), ('Figure 3, left and right panels', 'one'),
         ('Figs. 1 and 2', 'several'), ('Figs.2 and 3', 'several'), ('tables (5 and 6', 'several'),
         ('Eqs. (3) and (4)', 'several'), ('Sections 2 and 3', 'several'), ('Tables 1-3', 'several')]
LABELS = {'one': 'names one table, figure or equation together with some of its parts or panels',
          'several': 'names several different tables, figures, equations or sections'}
model = GLiNER2.from_pretrained(sys.argv[1], map_location='cpu', local_files_only=True).eval()
ok = 0
for text, want in CASES:
    raw = model.classify_text('Reference: ' + text, {'scope': dict(labels=LABELS, multi_label=False)}, include_confidence=True)
    vote = raw['scope'] if isinstance(raw['scope'], dict) else raw['scope'][0] if isinstance(raw['scope'], list) else {'label': raw['scope']}
    got = vote.get('label')
    ok += got == want
    print(f"{'OK ' if got == want else 'BAD'} {text!r:36} -> {got} {vote.get('confidence')}")
print(f'{ok}/{len(CASES)}')
