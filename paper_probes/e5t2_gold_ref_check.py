"""Per E5T2 table+footnote gold pair: is there a REFERENCES edge table -> footnote in the current graph, and if not,
which marks the table and footnote blocks carry (footnote_mark_spans) and whether the footnote block opens with one."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from extraction.models import RetrievalSnapshot
from extraction.services.gliner_entity_service import footnote_mark_spans
T2 = Path('research_evaluation_20261030/runs/E5T2')
for r in map(json.loads, (T2 / 'frozen_20261128/E5_gold_evidence.jsonl').open(encoding='utf-8')):
    g = [x['production_source'] for x in r['gold_evidence']]
    t = [x for x in g if x.get('layout_type') == 'table']; f = [x for x in g if x.get('layout_type') != 'table']
    if len(g) < 2 or not t or not f: continue
    tree = RetrievalSnapshot.objects.get(version_id=t[0]['version_id']).tree
    leaves = {l['chunk_id']: l for l in tree['leaves']}
    refs = {(e['from_id'], e['to_id']) for e in tree.get('knowledge_graph', {}).get('source_relations', []) if e.get('origin') == 'gliner2_described_relation'}
    tc, fc = t[0]['chunk_id'], f[0]['chunk_id']
    tl, fl = leaves.get(tc, {}), leaves.get(fc, {})
    tm = [m['text'] for m in footnote_mark_spans([dict(id=tc, text=tl.get('text', ''), layout=tl.get('layout_type'))])]
    fm = [(m['text'], m['start']) for m in footnote_mark_spans([dict(id=fc, text=fl.get('text', ''), layout=fl.get('layout_type'))])]
    out = [e for e in refs if e[0] == tc]
    print(r['question_id'], 'EDGE' if (tc, fc) in refs else 'none', '| table marks', tm[:8], '| footnote marks', fm[:6],
          '| table edges to', [leaves.get(b, {}).get('text', '')[:25] for a, b in out][:3])
