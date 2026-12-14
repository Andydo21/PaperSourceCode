"""Every reference link of the latest completed run of the given documents, with its relation type (REFERENCES or
REFERENCES_UNCERTAIN), the mention in context and the target opening. Usage (from MultiModelAndExtract):
$PY -X utf8 ../paper_journal/probes/doc_links.py EVAL-1000097 EVAL-1000142"""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from extraction.models import LayoutExtractionRun
from extraction.services.gliner_entity_service import CHECKED_LINK_METHODS
for code in sys.argv[1:]:
    run = LayoutExtractionRun.objects.filter(version__contract__contract_code=code, status='COMPLETED').latest('id')
    tree = run.structure
    leaves = {l['chunk_id']: l for l in tree['leaves']}
    links = (tree.get('knowledge_graph') or {}).get('document_relations', {}).get('reference_proposals', [])
    print(f'== {code} run {run.id}: {len(links)} links')
    for p in links:
        s, t = leaves[p['from_id']], leaves[p['to_id']]
        i = p['from_char_start']
        kind = 'UNCERTAIN ' if p['link_method'] in CHECKED_LINK_METHODS else 'REFERENCES'
        print(f"  {kind} {p['link_method']:<20} p{s.get('page_number')} {s.get('layout_type')}: "
              f"...{s['text'][max(0, i-50):p['from_char_end']+30]!r}...\n      -> p{t.get('page_number')} {t.get('layout_type')}: {t['text'][:80]!r}")
