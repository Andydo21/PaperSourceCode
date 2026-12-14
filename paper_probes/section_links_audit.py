"""Every section/page/name link the new rules propose, on the latest completed run of every document, for reading.
Usage (from MultiModelAndExtract): $PY -X utf8 ../paper_journal/probes/section_links_audit.py > out.tsv"""
import os, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from django.db.models import Max
from extraction.models import LayoutExtractionRun
from extraction.services.gliner_entity_service import (link_reference_entities, page_and_name_links, section_reference_spans,
                                                        source_layout_excluded, source_text_eligible)
latest = LayoutExtractionRun.objects.filter(status='COMPLETED').values('version__contract__contract_code').annotate(id=Max('id'))
count = Counter()
for row in sorted(latest, key=lambda r: r['version__contract__contract_code'] or ''):
    tree = LayoutExtractionRun.objects.get(id=row['id']).structure or {}
    leaves = sorted([l for l in tree.get('leaves', []) if source_text_eligible(l) and not source_layout_excluded(l)],
                    key=lambda l: l.get('reading_document_position') or 0)
    blocks = [dict(id=l['chunk_id'], text=l['text'], layout=l.get('layout_type'), page=l.get('page_number')) for l in leaves]
    by = {b['id']: b for b in blocks}
    links, _ = link_reference_entities(blocks, section_reference_spans(blocks), embed=lambda t: [[1.]] * len(t))
    links += page_and_name_links(blocks)
    for l in links:
        s, t = by[l['from_id']], by[l['to_id']]
        i = s['text'].find(l['from_quote'])
        context = s['text'][max(0, i-60):i+len(l['from_quote'])+40].replace('\n', ' ').replace('\t', ' ')
        count[l['link_method']] += 1
        print('\t'.join([row['version__contract__contract_code'] or '?', str(row['id']), l['link_method'], f"p{s['page']}", s['layout'] or '',
                         context, f"p{t['page']}", t['layout'] or '', t['text'][:80].replace('\n', ' ')]))
print('#', dict(count), file=sys.stderr)
