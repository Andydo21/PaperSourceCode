"""Probe: can a dedicated GLiNER2 label find the footnote marks inside tables ("(*2)", "(*3)" in the LPH spec table,
EVAL-1000015) without the false positives of the v2 'footnote marker' pass (FINDINGS §19)?
For each label wording and threshold: marks found in the LPH table, and every span the label yields on all table
blocks of the 11 evaluation documents, split into marks (an asterisk/dagger in the span) and other spans (false
positives). The asterisk test is the evaluation key only. Run with windows-env python from MultiModelAndExtract."""
import json
import re

from gliner2 import GLiNER2

LABELS = {'F1': ['footnote mark such as (*1)'], 'F2': ['footnote reference mark'], 'F3': ['asterisk footnote mark'],
          'F4': ['footnote marker']}
SCHEMA = {'identifier': [
    'kind::[table|figure|equation|section|step|footnote|clause|reference]::str::what kind of item the label names',
    'number::str::the number or code of the item, e.g. 3, 3a, IV, 5.2.3, (4), [12], *1']}
MARK = re.compile(r'[*†‡]')
model = GLiNER2.from_pretrained('scratch/a3-models/gliner2-multi-v1', map_location='cpu', local_files_only=True).eval()
data = json.load(open('scratch/ref_probe_input.json', encoding='utf-8'))
tables = [(doc, b['text'][:2000]) for doc, blocks in data.items() for b in blocks if b['layout'] == 'table']
TRUE_MARK = re.compile(r'[*†‡]\s?\d')
print(f'{len(tables)} table blocks; true marks in tables: {sum(len(TRUE_MARK.findall(t)) for _, t in tables)}')
for name, labels in LABELS.items():
    for threshold in (.4, .3, .2):
        marks, other = [], []
        for doc, text in tables:
            out = model.extract_entities(text, labels, threshold=threshold, include_spans=True, include_confidence=True)
            for rows in out.get('entities', {}).values():
                for s in rows:
                    if text[s['start']:s['end']] != s['text']:
                        continue
                    (marks if MARK.search(text[max(0, s['start'] - 1):s['end'] + 1]) else other).append((doc, s['text']))
        lph = sorted(t for d, t in marks if d == '1000015')
        print(f'{name} thr={threshold}: marks {len(marks)} (LPH {lph}) | other {len(other)} {[t for _, t in other][:12]}')
print('identify on marks:', {t: model.extract_json(t, SCHEMA, threshold=.3).get('identifier') for t in ['(*2)', '*2', '(*3)']})
