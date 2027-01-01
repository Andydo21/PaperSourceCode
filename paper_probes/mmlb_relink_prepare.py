"""Prepare MMLongBench-Doc reruns after the 2026-12-13 relink of NIKE/COSTCO (v210/v215, mmlb_relink_references.py).
For every (run, retrieval arm, question) whose retrieval changed (MMLB_relink_retrieval_{before,after}.json), re-run
retrieve_hybrid with the stored planner queries and write the new citations into a copy of the run folder
(<run>_relink20261213); the changed questions are removed from that copy's answers/extracted/scores of every arm that
reads this retrieval, so `mmlongbench_run.py answer/extract/score --questions ...` regenerates only them.
RAG_TEXT_DEVICE=cpu (the GPU path crashes while parking models; CPU reproduced all 52 stored retrievals exactly).

  cd MultiModelAndExtract && . ../paper_journal/probes/e5t2_env.sh && RAG_TEXT_DEVICE=cpu $PY -X utf8 ../paper_journal/probes/mmlb_relink_prepare.py
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import pilot_components as components  # sets up Django
from extraction.services.document_structure_service import structure_for_version
from question_answering.repositories import contract_repository
from question_answering.services import contract_search_service
from webapp.models import Contract

RUNS = Path('research_evaluation_20261030/runs')
before = json.loads((RUNS / 'MMLB_relink_retrieval_before.json').read_text(encoding='utf-8'))
after = json.loads((RUNS / 'MMLB_relink_retrieval_after.json').read_text(encoding='utf-8'))
changed = [k.split('|') for k in before if before[k] != after[k]]
# arms that read each retrieval file (no_grid reuses full's, RETRIEVAL_OF); MMLB_v2_auto_img and MMLB_v2_img_gemext use
# MMLB_v2_img's retrieval (identical cached retrieval; gemext = the same answers re-extracted by Gemini)
READERS = {('MMLB_v2_img', 'full'): [('MMLB_v2_img', 'full'), ('MMLB_v2_img', 'no_grid'), ('MMLB_v2_auto_img', 'full'), ('MMLB_v2_img_gemext', 'full')],
           ('MMLB_v2_img', 'no_plan'): [('MMLB_v2_img', 'no_plan')],
           ('MMLB_gemini35_img', 'full'): [('MMLB_gemini35_img', 'full'), ('MMLB_gemini35_img', 'no_grid')]}
questions = {f'M{n:03d}': json.loads(l) for n, l in enumerate((RUNS.parent / 'benchmark/mmlongbench_doc/subset_questions.jsonl').open(encoding='utf-8'))}
docs = {c.title: c for c in Contract.objects.filter(company__company_name='MMLongBench (local)')}
trees, plan = {}, {}
for run, arm, qid in changed:
    stored = {r['qid']: r for r in map(json.loads, (RUNS / run / f'retrieved_{arm}.jsonl').open(encoding='utf-8'))}[qid]
    contract = docs[questions[qid]['doc_id']]
    version = contract_repository.contract_version(contract, None)
    if version.pk not in trees:
        trees[version.pk] = structure_for_version(version, contract_repository.version_sources(version), contract.title)
    raw = (stored.get('coverage') or {}).get('retrieval_questions') or []
    queries = [x for x in (y.get('query') if isinstance(y, dict) else str(y) for y in raw) if x]
    with components.arm(arm):
        tree = json.loads(json.dumps(trees[version.pk]))
        citations, coverage = (contract_search_service.retrieve_hybrid(questions[qid]['question'], tree, version, queries=queries)
                               if queries else contract_search_service.retrieve_hybrid(questions[qid]['question'], tree, version))
    assert [c['chunk_id'] for c in citations] == after[f'{run}|{arm}|{qid}'], (run, arm, qid)
    plan.setdefault((run, arm), {})[qid] = dict(qid=qid, citations=citations, coverage={**(stored.get('coverage') or {}), **coverage})
    print(run, arm, qid, 'new citations ready', flush=True)

copied = set()
for (run, arm), entries in plan.items():
    for reader_run, reader_arm in READERS[(run, arm)]:
        dst = RUNS / f'{reader_run}_relink20261213'
        if reader_run not in copied:
            if dst.exists():
                shutil.rmtree(dst)   # generated copy only
            shutil.copytree(RUNS / reader_run, dst)
            copied.add(reader_run)
        if reader_run == run or reader_run == 'MMLB_v2_auto_img':
            path = dst / f'retrieved_{arm}.jsonl'
            if path.exists():
                rows = [json.loads(l) for l in path.open(encoding='utf-8')]
                path.write_text(''.join(json.dumps(entries.get(r['qid'], r), ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
        for kind in ('answers', 'extracted', 'scores'):
            path = dst / f'{kind}_{reader_arm}.jsonl'
            if path.exists():   # gemext answers are refilled later from MMLB_v2_img_relink20261213
                rows = [l for l in path.open(encoding='utf-8') if json.loads(l)['qid'] not in entries]
                path.write_text(''.join(rows), encoding='utf-8')
        print('prepared', dst.name, reader_arm, sorted(entries), flush=True)
