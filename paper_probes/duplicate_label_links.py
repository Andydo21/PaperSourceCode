"""Numbered reference links (identifier) whose target label (kind, number) opens more than one block of the document,
i.e. the linker had to choose; also links whose target block is not a caption/table/figure/footnote/equation/title.
Latest completed run per document. Usage (from MultiModelAndExtract): $PY -X utf8 ../paper_journal/probes/duplicate_label_links.py"""
import os, re, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from django.db.models import Max
from extraction.models import LayoutExtractionRun
OPEN = re.compile(r'\s*(?:\([a-z]\)\s*)*(Table|Tab\.|Fig\.?|Figure)\s*([IVX]+|\d+[a-z]?)\b', re.I)
LABEL_LAYOUTS = {'figure_caption', 'caption', 'table', 'figure', 'footnote', 'formula', 'equation', 'title'}
count = Counter()
for row in sorted(LayoutExtractionRun.objects.filter(status='COMPLETED').values('version__contract__contract_code')
                  .annotate(id=Max('id')), key=lambda r: r['version__contract__contract_code'] or ''):
    code = row['version__contract__contract_code']
    tree = LayoutExtractionRun.objects.get(id=row['id']).structure or {}
    leaves = {l['chunk_id']: l for l in tree.get('leaves', [])}
    opened = defaultdict(set)   # (kind, number) -> source blocks opening with it
    for l in leaves.values():
        m = OPEN.match(l['text'])
        if m:
            opened[(m.group(1)[:3].lower(), m.group(2).upper())].add(l.get('source_chunk_id') or l['chunk_id'])
    for p in ((tree.get('knowledge_graph') or {}).get('document_relations') or {}).get('reference_proposals', []):
        if p.get('link_method') != 'identifier' or p['to_id'] not in leaves:
            continue
        count['identifier'] += 1
        target = leaves[p['to_id']]
        m = OPEN.match(target['text'])
        if target.get('layout_type') not in LABEL_LAYOUTS:
            count['target_not_label_layout'] += 1
            print(code, 'NOT-LABEL', target.get('layout_type'), '|', p['from_quote'][:30], '=>', target['text'][:70].replace('\n', ' '))
        if m and len(opened[(m.group(1)[:3].lower(), m.group(2).upper())]) > 1:
            count['duplicate_label'] += 1
            print(code, 'DUPLICATE', len(opened[(m.group(1)[:3].lower(), m.group(2).upper())]), '|', p['from_quote'][:30],
                  f"p{leaves[p['from_id']].get('page_number')} => p{target.get('page_number')}", target['text'][:70].replace('\n', ' '))
print('#', dict(count), file=sys.stderr)
