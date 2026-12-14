"""Build the production graph context (read_context_graph + bind_graph_context, as pilot_freeze.production_pods does
for DENSO/E1) for every E5 / E5T2 question and evidence mode, so E5-D can be rendered as Full Pods WITH source links.
E5 and E5T2 originally passed graph=None (links=[] on every item). Read-only on Postgres/Neo4j.

Writes <frozen>/E5_graph_context.json: {"QID:mode": {"graph": ..., "links": n}} and prints link counts.

  cd MultiModelAndExtract && set -a && . ./.env && set +a && \
  DB_HOST=127.0.0.1 DB_PORT=55443 NEO4J_URI=bolt://127.0.0.1:7698 python -X utf8 ../paper_journal/probes/e5_graph_context.py
  (MMAE postgres/neo4j started on alternate ports because Contract Guard holds 55432/7688)
"""
import json
import os
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()

from extraction.models import RetrievalSnapshot
from extraction.services.document_graph_service import read_context_graph
from question_answering.services.knowledge_answer_service import answer_source_pods, bind_graph_context

RUNS = Path('research_evaluation_20261030/runs')
SETS = {'E5': RUNS/'E5', 'E5T2': RUNS/'E5T2'/'frozen_20261128'}
snaps = {}


def snap(v):
    if v not in snaps:
        snaps[v] = RetrievalSnapshot.objects.select_related('run').get(version_id=v)
    return snaps[v]


def context(question, items):
    sources = [i['production_source'] for i in items]
    contexts = [read_context_graph(snap(v).run, snap(v).tree, [s for s in sources if s['version_id'] == v])
                for v in sorted({s['version_id'] for s in sources})]
    graph = bind_graph_context(contexts, sources, query=question)
    return graph, len(answer_source_pods(sources, graph)['source_links'])


for name, folder in SETS.items():
    out = {}
    stats = Counter()
    import csv
    questions = {r['question_id']: r['question'] for r in csv.DictReader((folder/'E5_questions.csv').open(encoding='utf-8-sig'))}
    for row in map(json.loads, (folder/'E5_gold_evidence.jsonl').open(encoding='utf-8')):
        q = questions[row['question_id']]
        for mode, key in (('gold', 'gold_evidence'), ('retrieved', 'retrieved_evidence')):
            items = row.get(key) or []
            if not items or not all(i.get('production_source') for i in items):
                stats[f'{mode}_skipped'] += 1
                continue
            graph, n = context(q, items)
            out[f"{row['question_id']}:{mode}"] = dict(graph=graph, links=n)
            stats[f'{mode}_questions'] += 1
            stats[f'{mode}_with_links'] += n > 0
            stats[f'{mode}_links_total'] += n
    (folder/'E5_graph_context.json').write_text(json.dumps(out, ensure_ascii=False, default=str), encoding='utf-8')
    print(name, dict(stats), flush=True)
