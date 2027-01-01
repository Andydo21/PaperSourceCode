"""Re-run the production reference step (GLiNER2 + footnote marks, gliner_entity_service.enrich_document_relations) on
the E5T2 documents after the footnote-mark fix ("Cycle time*2"), then republish their graph. Dry run by default: prints
old vs new REFERENCES per document. --apply writes run.structure + snapshot.tree knowledge_graph, re-syncs Neo4j, and
first saves the old knowledge_graph/graph_index to e5t2_relink_backup.json (--restore puts them back).

  cd MultiModelAndExtract && set -a && . ./.env && set +a && \
  DB_HOST=127.0.0.1 DB_PORT=55443 NEO4J_URI=bolt://127.0.0.1:7698 RAG_INFERENCE_URL= RAG_LOCAL_MODELS=True \
  GLINER2_MODEL_PATH=<hf cache>/models--fastino--gliner2-multi-v1/snapshots/ce747d79a8e362d3dee0b0b26d1201f7f1a8615a \
  ../Contract_DL/runtime/windows-env/Scripts/python.exe -X utf8 ../paper_journal/probes/e5t2_relink_references.py [--apply|--restore]
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django

django.setup()
from extraction.models import RetrievalSnapshot
from extraction.repositories import layout_repository
from extraction.services.document_graph_service import sync_graph
from extraction.services.gliner_entity_service import enrich_document_relations, infer_reference_entities
from extraction.services.layout_service import publish_document_references

# E5T2 by default; RELINK_SET=E5 for the 40-question E5 set (its own gold file and backup).
SET = os.environ.get('RELINK_SET', 'E5T2')
T2 = Path(f'research_evaluation_20261030/runs/{SET}')
GOLD = T2 / ('frozen_20261128/E5_gold_evidence.jsonl' if SET == 'E5T2' else 'E5_gold_evidence.jsonl')
BACKUP = T2 / f'{SET.lower()}_relink_backup.json'
MODE = sys.argv[1] if len(sys.argv) > 1 else '--dry'
versions = sorted({int(g['version']) for r in map(json.loads, GOLD.open(encoding='utf-8'))
                   for g in r['gold_evidence'] + r['retrieved_evidence']})
refs = lambda kg: {(r['from_id'], r['to_id']): r for r in kg.get('source_relations', []) if r.get('origin') == 'gliner2_described_relation'}

if MODE == '--restore':
    for v, old in json.loads(BACKUP.read_text(encoding='utf-8')).items():
        snap = RetrievalSnapshot.objects.select_related('run').get(version_id=int(v))
        snap.run.structure['knowledge_graph'] = old['knowledge_graph']
        snap.run.structure['graph_index'] = sync_graph(snap.run)
        layout_repository.save_run(snap.run, ['structure'])
        snap.tree['knowledge_graph'], snap.tree['graph_index'] = old['knowledge_graph'], snap.run.structure['graph_index']
        snap.save(update_fields=['tree'])
        print(v, 'restored', snap.tree['graph_index'].get('status'))
    sys.exit()

assert MODE != '--apply' or not BACKUP.exists(), 'already applied: --restore first, or the backup would hold new data'
backup = {}
for v in versions:
    snap = RetrievalSnapshot.objects.select_related('run').get(version_id=v)
    run, tree = snap.run, snap.run.structure
    old = tree.get('knowledge_graph', {})
    new = publish_document_references(enrich_document_relations(tree, old, request_model=infer_reference_entities))
    a, b = refs(old), refs(new)
    leaf = {l['chunk_id']: l for l in tree['leaves']}
    print(f'v{v} run {run.pk}: REFERENCES {len(a)} -> {len(b)}  (+{len(b.keys() - a.keys())} -{len(a.keys() - b.keys())})')
    for k in sorted(b.keys() - a.keys()):
        print('   +', b[k]['from_quote'], '|', leaf.get(k[0], {}).get('layout_type'), '->', leaf.get(k[1], {}).get('layout_type'),
              repr(leaf.get(k[1], {}).get('text', '')[:60]))
    for k in sorted(a.keys() - b.keys()):
        print('   -', a[k]['from_quote'], '->', repr(leaf.get(k[1], {}).get('text', '')[:60]))
    if MODE == '--apply':
        backup[v] = dict(knowledge_graph=old, graph_index=tree.get('graph_index'))
        BACKUP.write_text(json.dumps(backup, ensure_ascii=False), encoding='utf-8')
        tree['knowledge_graph'] = new
        tree['graph_index'] = sync_graph(run)
        layout_repository.save_run(run, ['structure'])
        snap.tree['knowledge_graph'], snap.tree['graph_index'] = new, tree['graph_index']
        snap.save(update_fields=['tree'])
        print('   graph', tree['graph_index'].get('status'), tree['graph_index'].get('edges'))
        assert tree['graph_index'].get('status') == 'ready', tree['graph_index']
