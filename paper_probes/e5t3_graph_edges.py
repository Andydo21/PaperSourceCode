"""Count edge types in the E5-T3 ABB graph and check how many scanned cross-page refs became REFERENCES edges."""
import collections, csv, json
from evaluation.runners import e5_ingest_unseen  # noqa: F401  (Django setup)
from extraction.models import LayoutExtractionRun
T3 = e5_ingest_unseen.ROOT / 'research_evaluation_20261030/runs/E5T3'
log = json.loads((T3 / 'E5T3_ingest_log.json').read_text(encoding='utf-8'))
for code, e in log.items():
    if e.get('status') != 'COMPLETED':
        continue
    st = LayoutExtractionRun.objects.get(id=e['run_id']).structure or {}
    g = st.get('graph_index') or {}
    edges = g.get('edges') or []
    print(code, 'nodes', len(g.get('nodes') or []), 'edges', collections.Counter(x.get('type') for x in edges).most_common(12))
    nodes = {n['id']: n for n in g.get('nodes') or []}
    page = lambda n: n.get('page') or n.get('page_number') or (n.get('source_location') or {}).get('page')
    refs = [x for x in edges if x.get('type', '').startswith('REFERENCES')]
    cross = [(page(nodes.get(x['from_id'], {})), page(nodes.get(x['to_id'], {}))) for x in refs]
    print('  REFERENCES* edges', len(refs), 'sample pages', cross[:10])
    if refs: print('  sample edge', json.dumps(refs[0], ensure_ascii=False)[:400])
