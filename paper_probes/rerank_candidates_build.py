"""For each stored numberless (described_similarity) link: the sentence holding the mention and every caption/table/figure
block of its document as candidates, with Claude's reading of whether the link is right (author adjudication pending).
Usage (from MultiModelAndExtract): $PY -X utf8 ../paper_journal/probes/rerank_candidates_build.py > ../paper_journal/probes/rerank_candidates.json"""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from django.db.models import Max
from extraction.models import LayoutExtractionRun
from extraction.services.gliner_entity_service import SELF_LABEL_LAYOUTS
RIGHT = {'The following table': True, 'tabella precedente': True, 'decision table': None}   # all other mentions: wrong
def sentence(text, start, end):
    a = text.rfind('. ', 0, start) + 1
    b = text.find('. ', end)
    return text[a:b + 1 if b >= 0 else len(text)].strip()[:1200]
items = []
for row in LayoutExtractionRun.objects.filter(status='COMPLETED').values('version__contract__contract_code').annotate(id=Max('id')):
    tree = LayoutExtractionRun.objects.get(id=row['id']).structure or {}
    leaves = {l['chunk_id']: l for l in tree.get('leaves', [])}
    for p in ((tree.get('knowledge_graph') or {}).get('document_relations') or {}).get('reference_proposals', []):
        if p.get('link_method') != 'described_similarity':
            continue
        source = leaves[p['from_id']]['text']
        near = source[max(0, p['from_char_start'] - 40):p['from_char_end'] + 10].lower()
        right = next((v for q, v in RIGHT.items() if q.lower() in near), False)
        candidates = [dict(id=l['chunk_id'], text=l['text'][:600], linked=l['chunk_id'] == p['to_id'])
                      for l in leaves.values() if l.get('layout_type') in SELF_LABEL_LAYOUTS and l['chunk_id'] != p['from_id'] and l['text'].strip()]
        items.append(dict(code=row['version__contract__contract_code'], mention=p['from_quote'], right=right,
                          sentence=sentence(source, p['from_char_start'], p['from_char_end']), candidates=candidates))
json.dump(items, sys.stdout, ensure_ascii=False, indent=1)
