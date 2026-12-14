"""REFERENCES (numbered) links whose mention and target label disagree in kind or number, read from the stored quotes.
Latest completed run per document. Usage (from MultiModelAndExtract): $PY -X utf8 ../paper_journal/probes/certain_link_mismatch.py"""
import os, re, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from django.db.models import Max
from extraction.models import LayoutExtractionRun
from extraction.services.gliner_entity_service import CHECKED_LINK_METHODS
ITEM = re.compile(r'(tab|fig|eq|sec|chap|step|\*|†)\w*\.?\s*\(?([IVX]+|\d+(?:\.\d+)*)', re.I)
def read(quote):
    return [(k.lower()[:3].replace('cha', 'sec'), n.upper()) for k, n in ITEM.findall(quote)]
count = Counter()
for row in LayoutExtractionRun.objects.filter(status='COMPLETED').values('version__contract__contract_code').annotate(id=Max('id')):
    tree = LayoutExtractionRun.objects.get(id=row['id']).structure or {}
    for p in ((tree.get('knowledge_graph') or {}).get('document_relations') or {}).get('reference_proposals', []):
        if p.get('link_method') in CHECKED_LINK_METHODS:
            continue
        mention, label = read(p['from_quote']), read(p['to_quote'])
        if not mention or not label:
            count['unreadable'] += 1
            print('UNREADABLE', row['version__contract__contract_code'], repr(p['from_quote']), '=>', repr(p['to_quote']))
        elif label[0] in mention:
            count['agree'] += 1
        else:
            count['disagree'] += 1
            print('DISAGREE', row['version__contract__contract_code'], repr(p['from_quote']), '=>', repr(p['to_quote']))
print('#', dict(count))
