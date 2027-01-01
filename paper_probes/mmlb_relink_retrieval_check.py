"""Does the 2026-12-13 relink of NIKE/COSTCO (v210/v215) change what MMLongBench-Doc retrieves? For the 13 questions whose
stored context holds a source block of a new link (mmlb_relink_dry.py), re-run retrieve_hybrid with the cached planner
queries (no generator call) under each retrieving arm, and write the chunk ids. Run once before and once after
mmlb_relink_references.py --apply, then compare the two files (and the stored retrieved_*.jsonl).

  cd MultiModelAndExtract && . ../paper_journal/probes/e5t2_env.sh && $PY -X utf8 ../paper_journal/probes/mmlb_relink_retrieval_check.py <tag>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import pilot_components as components  # sets up Django
from extraction.services.document_structure_service import structure_for_version
from question_answering.repositories import contract_repository
from question_answering.services import contract_search_service
from webapp.models import Contract

RUNS = Path('research_evaluation_20261030/runs')
QIDS = ['M081', 'M114', 'M116', 'M117', 'M118', 'M119', 'M120', 'M121', 'M122', 'M123', 'M124', 'M125', 'M126']
SOURCES = [('MMLB_v2_img', 'full'), ('MMLB_v2_img', 'no_graph'), ('MMLB_v2_img', 'no_plan'), ('MMLB_gemini35_img', 'full')]
tag = sys.argv[1]
questions = {f'M{n:03d}': json.loads(l) for n, l in enumerate((RUNS.parent / 'benchmark/mmlongbench_doc/subset_questions.jsonl').open(encoding='utf-8'))}
docs = {c.title: c for c in Contract.objects.filter(company__company_name='MMLongBench (local)')}
out, trees = {}, {}
for run, arm in SOURCES:
    stored = {r['qid']: r for r in map(json.loads, (RUNS / run / f'retrieved_{arm}.jsonl').open(encoding='utf-8'))}
    for qid in QIDS:
        q, contract = questions[qid], docs[questions[qid]['doc_id']]
        version = contract_repository.contract_version(contract, None)
        if version.pk not in trees:
            trees[version.pk] = structure_for_version(version, contract_repository.version_sources(version), contract.title)
        raw = (stored[qid].get('coverage') or {}).get('retrieval_questions') or []
        queries = [x.get('query') if isinstance(x, dict) else str(x) for x in raw]
        queries = [x for x in queries if x]
        with components.arm(arm):
            citations, _ = (contract_search_service.retrieve_hybrid(q['question'], json.loads(json.dumps(trees[version.pk])), version, queries=queries)
                            if queries else contract_search_service.retrieve_hybrid(q['question'], json.loads(json.dumps(trees[version.pk])), version))
        ids = [c['chunk_id'] for c in citations]
        old = [c['chunk_id'] for c in stored[qid]['citations']]
        out[f'{run}|{arm}|{qid}'] = ids
        print(run, arm, qid, 'same as stored' if ids == old else f'differs from stored (+{len(set(ids) - set(old))} -{len(set(old) - set(ids))})', flush=True)
path = RUNS / f'MMLB_relink_retrieval_{tag}.json'
path.write_text(json.dumps(out, indent=1), encoding='utf-8')
print('->', path)
