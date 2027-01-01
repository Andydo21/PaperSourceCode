"""Render the E5T2 Full Pods evidence (same full_pods as e5t2_fullpods_rerun.py) for every question in gold and
retrieved mode from the live graph; write {qid:mode: [body, links]} to the given JSON. Run before and after
e5t2_relink_references.py --apply to find the prompts that changed.

  cd MultiModelAndExtract && DB_HOST=127.0.0.1 DB_PORT=55443 NEO4J_URI=bolt://127.0.0.1:7698 \
  python -X utf8 ../paper_journal/probes/e5t2_render_fullpods.py <out.json>
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5t2_run as t2   # sets up Django
from extraction.models import RetrievalSnapshot
from extraction.services.document_graph_service import read_context_graph
from question_answering.services.knowledge_answer_service import answer_source_pods, bind_graph_context, render_source_pods

snaps = {}


def snap(v):
    if v not in snaps:
        snaps[v] = RetrievalSnapshot.objects.select_related('run').get(version_id=v)
    return snaps[v]


def full_pods(question, items):
    sources = [i['production_source'] for i in items]
    contexts = [read_context_graph(snap(v).run, snap(v).tree, [s for s in sources if s['version_id'] == v])
                for v in sorted({s['version_id'] for s in sources})]
    pods = answer_source_pods(sources, bind_graph_context(contexts, sources, query=question))
    return render_source_pods(pods), len(pods['source_links'])


qs = list(csv.DictReader((t2.FROZEN/'E5_questions.csv').open(encoding='utf-8-sig')))
gold = {r['question_id']: r for r in map(json.loads, (t2.FROZEN/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
out = {f"{q['question_id']}:{m}": full_pods(q['question'], gold[q['question_id']][f'{m}_evidence'])
       for q in qs for m in ('gold', 'retrieved')}
Path(sys.argv[1]).write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
print(len(out), 'rendered;', sum(1 for b, l in out.values() if l), 'with links')
