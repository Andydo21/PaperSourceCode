"""Build (sentence with the mention, target passage) pairs for the uncertain reference links, with the author-pending
labels read in FINDINGS §41d, for probes/rerank_reference_score.py. Usage (from MultiModelAndExtract):
$PY -X utf8 ../paper_journal/probes/rerank_reference_pairs.py > ../paper_journal/probes/rerank_reference_pairs.json"""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from django.db.models import Max
from extraction.models import LayoutExtractionRun
from extraction.services.gliner_entity_service import (CHECKED_LINK_METHODS, page_and_name_links, source_layout_excluded,
                                                        source_text_eligible)
# Read by Claude, not yet adjudicated by the author: True right, False wrong, None doubtful.
RIGHT = {('EVAL-1000154', 'The following table'): True, ('EVAL-1000079', 'tabella precedente'): True,
         ('EVAL-1000059', 'decision table'): None}
def sentence(text, start, end):
    a = text.rfind('. ', 0, start) + 1
    b = text.find('. ', end)
    return text[a:b + 1 if b >= 0 else len(text)].strip()[:1200]
pairs = []
for row in LayoutExtractionRun.objects.filter(status='COMPLETED').values('version__contract__contract_code').annotate(id=Max('id')):
    code = row['version__contract__contract_code']
    tree = LayoutExtractionRun.objects.get(id=row['id']).structure or {}
    leaves = {l['chunk_id']: l for l in tree.get('leaves', [])}
    stored = [p for p in ((tree.get('knowledge_graph') or {}).get('document_relations') or {}).get('reference_proposals', [])
              if p.get('link_method') in CHECKED_LINK_METHODS]
    eligible = sorted([l for l in leaves.values() if source_text_eligible(l) and not source_layout_excluded(l)],
                      key=lambda l: l.get('reading_document_position') or 0)
    new = page_and_name_links([dict(id=l['chunk_id'], text=l['text'], layout=l.get('layout_type'), page=l.get('page_number'))
                               for l in eligible])
    for p in stored + new:
        source = leaves[p['from_id']]['text']
        label = next((v for (c, q), v in RIGHT.items() if c == code and q.lower() in source[max(0, p['from_char_start'] - 40):p['from_char_end'] + 10].lower()),
                     True if p in new else False)
        pairs.append(dict(code=code, method=p['link_method'], mention=p['from_quote'], right=label,
                          sentence=sentence(source, p['from_char_start'], p['from_char_end']),
                          passage=leaves[p['to_id']]['text'][:1500]))
json.dump(pairs, sys.stdout, ensure_ascii=False, indent=1)
