"""Re-run retrieve_hybrid (as e5t2_gold.py: question, run.structure, version, top 12) for every E5T2 question and compare
with the frozen retrieved_evidence ids. Before the OCR fix this checks the environment reproduces 2026-11-28; after it,
it writes the new retrieved envelopes. argv[1] = output jsonl (optional)."""
import csv, json, os, sys
sys.path.insert(0, os.getcwd())
from evaluation.runners import e5t2_ingest as ing  # noqa: F401  (Django setup)
from evaluation.runners.e5_build_and_run_dev import _leaf_to_evidence_item
from extraction.models import RetrievalSnapshot
from extraction.services.contract_pipeline_service import retrieve_hybrid
# E5: REPRO_DIR=research_evaluation_20261030/runs/E5/ REPRO_ONLY=E5_031,E5_032,...
FZ = os.environ.get('REPRO_DIR', 'research_evaluation_20261030/runs/E5T2/frozen_20261128/')
ONLY = set(filter(None, os.environ.get('REPRO_ONLY', '').split(',')))
qs = {r['question_id']: r for r in csv.DictReader(open(FZ + 'E5_questions.csv', encoding='utf-8-sig'))}
G = [g for g in map(json.loads, open(FZ + 'E5_gold_evidence.jsonl', encoding='utf-8')) if not ONLY or g['question_id'] in ONLY]
# resumable (the Windows process can segfault after ~15 questions): questions already in the output are skipped
done = {json.loads(x)['question_id'] for x in open(sys.argv[1], encoding='utf-8')} if len(sys.argv) > 1 and os.path.exists(sys.argv[1]) else set()
out = open(sys.argv[1], 'a', encoding='utf-8') if len(sys.argv) > 1 else None
same = 0
for g in G:
    if g['question_id'] in done:
        continue
    v = int(g['gold_evidence'][0]['version'] if g['gold_evidence'] else g['retrieved_evidence'][0]['version'])
    run = RetrievalSnapshot.objects.select_related('run__version').get(version_id=v).run
    ret, _ = retrieve_hybrid(qs[g['question_id']]['question'], run.structure, run.version)
    items = [_leaf_to_evidence_item(l, run, g['document_id']) for l in ret[:12]]
    old = [e['evidence_id'] for e in g['retrieved_evidence']]; new = [e['evidence_id'] for e in items]
    same += old == new
    print(g['question_id'], 'v%d' % v, 'same' if old == new else f'DIFF old {len(old)} new {len(new)} overlap {len(set(old) & set(new))}', flush=True)
    if out: out.write(json.dumps(dict(question_id=g['question_id'], retrieved_evidence=items), ensure_ascii=False) + '\n')
print('identical', same, '/', len(G))
