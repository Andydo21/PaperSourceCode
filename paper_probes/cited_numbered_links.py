"""Stored numbered reference links (link_method identifier) whose mention sits in a citation of another work
(cites_another_work: inside [...], after a year, after Eds./et al., before a page range). Latest completed run per document.
Usage (from MultiModelAndExtract): $PY -X utf8 ../paper_journal/probes/cited_numbered_links.py"""
import os, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from django.db.models import Max
from extraction.models import LayoutExtractionRun
from extraction.services.gliner_entity_service import cites_another_work
count = Counter()
for row in LayoutExtractionRun.objects.filter(status='COMPLETED').values('version__contract__contract_code').annotate(id=Max('id')):
    tree = LayoutExtractionRun.objects.get(id=row['id']).structure or {}
    leaves = {l['chunk_id']: l for l in tree.get('leaves', [])}
    for p in ((tree.get('knowledge_graph') or {}).get('document_relations') or {}).get('reference_proposals', []):
        if p.get('link_method') != 'identifier' or p['from_id'] not in leaves:
            continue
        count['identifier'] += 1
        text = leaves[p['from_id']]['text']
        if cites_another_work(text, p['from_char_start'], p['from_char_end']):
            count['in_citation'] += 1
            s = p['from_char_start']
            print(row['version__contract__contract_code'], '|', text[max(0, s-90):p['from_char_end']+30].replace('\n', ' '),
                  '=>', leaves.get(p['to_id'], {}).get('text', '')[:60].replace('\n', ' '))
print('#', dict(count), file=sys.stderr)
