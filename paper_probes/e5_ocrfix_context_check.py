"""E5 OCR fix (2026-12-13): which of the 10 test questions on v226/228/231 see a fixed table in their prompt context?
Only the 6 fixed blocks and RELATED links touching them changed, so a context changed iff it contains a fixed block:
A/B/C via the seeds, D via the Full Pods render (retrieved sources + graph links, as e5_retrieved_rerun_qwen.py).
Old = frozen retrieved_evidence, new = retrieval_after_ocrfix_20261213.jsonl."""
import json, os, sys
sys.path.insert(0, os.getcwd())
from evaluation.runners import e5_run_test_qwen  # noqa: F401  (Django setup)
from extraction.models import RetrievalSnapshot
from extraction.services.document_graph_service import read_context_graph
from question_answering.services.knowledge_answer_service import answer_source_pods, bind_graph_context, render_source_pods
E5 = 'research_evaluation_20261030/runs/E5/'
FIXED = ('block:35421:', 'block:35479:', 'block:35487:', 'block:35600:', 'block:35606:', 'block:35608:')
import csv
qs = {r['question_id']: r['question'] for r in csv.DictReader(open(E5 + 'E5_questions.csv', encoding='utf-8-sig'))}
new = {r['question_id']: r['retrieved_evidence'] for r in map(json.loads, open(E5 + 'retrieval_after_ocrfix_20261213.jsonl', encoding='utf-8'))}
old = {g['question_id']: g['retrieved_evidence'] for g in map(json.loads, open(E5 + 'E5_gold_evidence.jsonl', encoding='utf-8')) if g['question_id'] in new}
hit = lambda s: [f for f in FIXED if f in s]
for q in sorted(new):
    items = new[q]
    sources = [i['production_source'] for i in items]
    v = sources[0]['version_id']; s = RetrievalSnapshot.objects.select_related('run').get(version_id=v)
    pods = answer_source_pods(sources, bind_graph_context([read_context_graph(s.run, s.tree, sources)], sources, query=qs[q]))
    body = render_source_pods(pods)
    seeds = [i for i in items if i['production_source'].get('expansion_reason') == 'query_match']
    print(q, 'ids_changed' if [i['evidence_id'] for i in items] != [i['evidence_id'] for i in old[q]] else 'ids_same',
          '| seeds fixed:', hit(json.dumps([i['evidence_id'] for i in seeds])),
          '| D render fixed:', hit(body + json.dumps(pods.get('source_links', []))), '| links', len(pods['source_links']), flush=True)
