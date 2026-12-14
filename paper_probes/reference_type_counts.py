"""How many stored reference links would be REFERENCES (numbered) or REFERENCES_UNCERTAIN (matched by wording or
similarity), per document set; plus the section/page/name links the new rules add. Latest completed run per document.
Prints every uncertain link for reading. Usage (from MultiModelAndExtract): $PY -X utf8 ../paper_journal/probes/reference_type_counts.py"""
import os, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from django.db.models import Max
from extraction.models import LayoutExtractionRun
from extraction.services.gliner_entity_service import CHECKED_LINK_METHODS
count = Counter()
for row in sorted(LayoutExtractionRun.objects.filter(status='COMPLETED').values('version__contract__contract_code')
                  .annotate(id=Max('id')), key=lambda r: r['version__contract__contract_code'] or ''):
    code = row['version__contract__contract_code'] or '?'
    tree = LayoutExtractionRun.objects.get(id=row['id']).structure or {}
    leaves = {l['chunk_id']: l for l in tree.get('leaves', [])}
    group = 'MMLB' if code.startswith('MMLB') else 'corpus'
    for p in ((tree.get('knowledge_graph') or {}).get('document_relations') or {}).get('reference_proposals', []):
        uncertain = p.get('link_method') in CHECKED_LINK_METHODS
        count[(group, 'REFERENCES_UNCERTAIN' if uncertain else 'REFERENCES', p.get('reference_type'))] += 1
        if uncertain:
            s, t = leaves.get(p['from_id'], {}), leaves.get(p['to_id'], {})
            i = p['from_char_start']
            print('\t'.join([code, p.get('reference_type', ''), (s.get('text', '')[max(0, i-70):p['from_char_end']+50]).replace('\n', ' '),
                             f"p{s.get('page_number')}->p{t.get('page_number')}", t.get('layout_type') or '', t.get('text', '')[:90].replace('\n', ' ')]))
for key, n in sorted(count.items()):
    print('#', *key, n, file=sys.stderr)
