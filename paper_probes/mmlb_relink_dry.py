"""Dry run (no writes): would the current reference linker change the REFERENCES of the MMLongBench-Doc documents
used by the 152-question runs? Same comparison as e5t2_relink_references.py --dry. 2026-12-13, after the
number-paren kind separation. Run from MultiModelAndExtract with e5t2_env.sh sourced."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django

django.setup()
from extraction.models import RetrievalSnapshot
from extraction.services.gliner_entity_service import enrich_document_relations, infer_reference_entities
from extraction.services.layout_service import publish_document_references
from webapp.models import Contract

refs = lambda kg: {(r['from_id'], r['to_id']): r for r in kg.get('source_relations', []) if r.get('origin') == 'gliner2_described_relation'}
# scratch/ingest_benchmark.json (used by mmlongbench_run.contracts) is gone; the benchmark contracts carry the file as title
docs = {c.title: c for c in Contract.objects.filter(company__company_name='MMLongBench (local)')}
qdocs = {json.loads(l)['doc_id'] for l in Path('research_evaluation_20261030/benchmark/mmlongbench_doc/subset_questions.jsonl').open(encoding='utf-8')}
assert qdocs <= docs.keys(), qdocs - docs.keys()
wanted = sorted(qdocs)
changed, total = {}, 0
for name in wanted:
    for snap in RetrievalSnapshot.objects.select_related('run').filter(version__contract=docs[name]):
        if not snap.run:
            continue
        tree = snap.run.structure
        old = tree.get('knowledge_graph', {})
        new = publish_document_references(enrich_document_relations(tree, old, request_model=infer_reference_entities))
        a, b = refs(old), refs(new)
        total += 1
        if a.keys() != b.keys():
            changed[name] = dict(version=snap.version_id, plus=[[*k, b[k]['from_quote']] for k in sorted(b.keys() - a.keys())],
                                 minus=[[*k, a[k]['from_quote']] for k in sorted(a.keys() - b.keys())])
        print(f'{name} v{snap.version_id}: {len(a)} -> {len(b)} (+{len(b.keys() - a.keys())} -{len(a.keys() - b.keys())})', flush=True)
out = Path('research_evaluation_20261030/runs/MMLB_relink_dry_20261213.json')
out.write_text(json.dumps(dict(documents=total, changed=changed), ensure_ascii=False, indent=1), encoding='utf-8')
print(f'{len(changed)}/{total} documents change ->', out)
