"""MMLongBench-Doc subset (benchmark/mmlongbench_doc/subset_questions.jsonl) through the production single-document
flow, as in the benchmark protocol (each question is asked about its own document).

  answer   search_contract(generate=True) on the question's document, text-only generator input (no images), one
           ablation arm at a time (arms of pilot_components; no_plan patches the single-document planner too)
  extract  the official answer-extraction prompt (eval/prompt_for_answer_extraction.md), sent to the served generator
           (Qwen2.5-VL-7B) instead of GPT-4o: a disclosed deviation from the official protocol
  score    official scoring (evaluation/mmlongbench_score.py): accuracy and generalized F1, by evidence source and
           document type, plus the share of gold evidence pages present among the sources given to the generator

Run from MultiModelAndExtract after `. scratch/host.env.sh`, runtime and generator up:
  $PY -X utf8 -m evaluation.runners.mmlongbench_run answer OUT [--arm full] [--questions 0,1,2]
  $PY -X utf8 -m evaluation.runners.mmlongbench_run extract OUT [--arm full]
  $PY -X utf8 -m evaluation.runners.mmlongbench_run score OUT [--arm full]"""
import argparse
import ast
import copy
import json
import re
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from . import pilot_components as components  # sets up Django
from .common import Gateway
from django.contrib.auth import get_user_model
from django.db import close_old_connections
from extraction.services import contract_pipeline_service
from question_answering.repositories import knowledge_repository
from question_answering.services import contract_search_service
from webapp.models import Company, Contract
from ..mmlongbench_score import eval_acc_and_f1, eval_score

BASE = Path('research_evaluation_20261030/benchmark/mmlongbench_doc')
CONFIG = json.loads(Path('evaluation/config.json').read_text(encoding='utf-8'))
USER_ID = 1000001


def benchmark_user():
    company = Company.objects.get(company_name='MMLongBench (local)')
    user, created = get_user_model().objects.get_or_create(pk=USER_ID, defaults=dict(username='evaluation_mmlb', company=company))
    if created:
        user.set_unusable_password()
        user.save()
    return user


def questions():
    rows = [json.loads(l) for l in (BASE/'subset_questions.jsonl').open(encoding='utf-8')]
    return [dict(r, qid=f'M{n:03d}') for n, r in enumerate(rows)]


def contracts():
    ingested = json.loads(Path('scratch/ingest_benchmark.json').read_text(encoding='utf-8'))
    return {entry['file']: Contract.objects.get(contract_code=code) for code, entry in ingested.items()
            if entry.get('status') == 'COMPLETED'}


def answer(out, arm, only, workers=3, images_mode='off'):
    user, docs = benchmark_user(), contracts()
    target = out/f'answers_{arm}.jsonl'
    done = {r['qid'] for r in map(json.loads, target.open(encoding='utf-8'))} if target.exists() else set()
    pending = [q for q in questions() if q['qid'] not in done and (not only or q['qid'] in only) and q['doc_id'] in docs]
    if not pending:
        return
    write_lock = threading.Lock()
    tree_lock = threading.Lock()
    tree_cache = {}
    planned_local = threading.local()

    orig_structure = contract_search_service.structure_for_version
    def cached_structure(version, sources, title):
        key = version.pk
        with tree_lock:
            cached = tree_cache.get(key)
        if cached is None:
            built = orig_structure(version, sources, title)
            with tree_lock:
                tree_cache[key] = built
                cached = built
        return copy.deepcopy(cached)

    def benchmark_reserve(u, query, version=None, generated=False, scope='version'):
        return knowledge_repository.create_search(u, query.strip(), version, generated, scope)

    # Reuse cached retrieval for generation-only arms (e.g. no_grid reuses full's citations/coverage).
    ret_source_arm = components.RETRIEVAL_OF.get(arm, arm)
    ret_cache_path = out/f'retrieved_{ret_source_arm}.jsonl'
    ret_cache = ({r['qid']: r for r in map(json.loads, ret_cache_path.open(encoding='utf-8'))}
                 if ret_cache_path.exists() else {})
    orig_retrieve = contract_search_service.retrieve_hybrid
    qid_local = threading.local()

    def cached_retrieve(query, tree, version, queries=None):
        qid = getattr(qid_local, 'qid', None)
        with tree_lock:
            hit = ret_cache.get(qid)
        if hit is not None:
            return copy.deepcopy(hit['citations']), copy.deepcopy(hit['coverage'])
        citations, coverage = (orig_retrieve(query, tree, version, queries=queries) if queries
                               else orig_retrieve(query, tree, version))
        if qid:
            entry = dict(qid=qid, citations=citations, coverage=coverage)
            with tree_lock:
                if qid not in ret_cache:
                    ret_cache[qid] = entry
                    with ret_cache_path.open('a', encoding='utf-8') as rs:
                        rs.write(json.dumps(entry, ensure_ascii=False) + '\n')
        return citations, coverage

    plan = contract_pipeline_service.plan_retrieval_questions
    def focused(query, plan=plan):
        qid = getattr(qid_local, 'qid', None)
        with tree_lock:
            hit = ret_cache.get(qid)
        if hit is not None:
            cov = hit.get('coverage') or {}
            raw_qs = cov.get('retrieval_questions') or []
            qs = [x.get('query') if isinstance(x, dict) else str(x) for x in raw_qs]
            qs = [q for q in qs if q] or [query]
            raw_intent = cov.get('query_intent')
            intent = dict(raw_intent) if isinstance(raw_intent, dict) else {}
            planned_local.scope = intent.get('scope') or (raw_intent if isinstance(raw_intent, str) else None)
            intent['scope'] = 'focused'
            return dict(status='cached', queries=qs, intent=intent)
        result = plan(query)
        planned_local.scope = (result.get('intent') or {}).get('scope')
        if isinstance(result.get('intent'), dict):
            result['intent']['scope'] = 'focused'
        return result

    with ExitStack() as stack:
        stack.enter_context(components.arm(arm))
        if images_mode == 'force':
            # Send retrieved figure/page images whenever present; Qwen 7B planner often under-predicts needs_images on charts.
            stack.enter_context(patch.object(contract_search_service, 'needs_source_images',
                                              lambda planning, citations: any(c.get('image_path') or c.get('page_image_path') for c in citations)))
        elif images_mode == 'auto':
            stack.enter_context(patch.object(contract_search_service, 'needs_source_images',
                                              components.mainflow.needs_images))
        else:
            stack.enter_context(patch.object(contract_search_service, 'needs_source_images', lambda *a, **k: False))
        stack.enter_context(patch.object(contract_search_service, 'reserve_search', benchmark_reserve))
        stack.enter_context(patch.object(contract_search_service, 'structure_for_version', cached_structure))
        stack.enter_context(patch.object(contract_search_service, 'retrieve_hybrid', cached_retrieve))
        if arm == 'no_plan':
            stack.enter_context(patch.object(contract_pipeline_service, 'plan_retrieval_questions',
                                              lambda query: dict(status='disabled', queries=[query])))
        else:
            stack.enter_context(patch.object(contract_pipeline_service, 'plan_retrieval_questions', focused))

        def run_one(q):
            close_old_connections()
            started = time.perf_counter()
            components.mainflow.local.responses = []
            components.mainflow.local.images = 'off' if images_mode == 'off' else 'on'
            components.mainflow.local.images_wanted = None
            planned_local.scope = None
            qid_local.qid = q['qid']
            try:
                result = contract_search_service.search_contract(user, docs[q['doc_id']].pk,
                                                                 dict(query=q['question'], generate=True))
                row = dict(status='completed', answer=result.get('answer_text') or result.get('answer'),
                           generation_status=result.get('generation_status'),
                           images_wanted=getattr(components.mainflow.local, 'images_wanted', None),
                           context_pages=sorted({c.get('page_number') for c in result.get('citations', [])
                                                 if isinstance(c.get('page_number'), int)}),
                           sources=len(result.get('citations', [])),
                           answer_source_ids=result.get('answer_source_ids', []))
            except Exception as error:
                row = dict(status='failed', error=f'{type(error).__name__}: {error}'[:400])
            row.update(qid=q['qid'], arm=arm, doc_id=q['doc_id'], planned_scope=planned_local.scope,
                       seconds=round(time.perf_counter()-started, 1))
            with write_lock:
                with target.open('a', encoding='utf-8') as stream:
                    stream.write(json.dumps(row, ensure_ascii=False)+'\n')
                print(q['qid'], arm, row['status'], row.get('generation_status'), row['seconds'], flush=True)
            close_old_connections()

        if workers <= 1:
            for q in pending:
                run_one(q)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for fut in as_completed([pool.submit(run_one, q) for q in pending]):
                    fut.result()


def extract(out, arm, workers=6):
    import os
    prompt = (BASE/'official_eval/prompt_for_answer_extraction.md').read_text(encoding='utf-8')
    model_id = os.environ.get('QWEN_MODEL_ID') or CONFIG['generator']['model']
    gateway = Gateway(CONFIG['generator'])
    by_id = {q['qid']: q for q in questions()}
    target = out/f'extracted_{arm}.jsonl'
    done = {r['qid'] for r in map(json.loads, target.open(encoding='utf-8'))} if target.exists() else set()
    rows = [r for r in map(json.loads, (out/f'answers_{arm}.jsonl').open(encoding='utf-8')) if r['qid'] not in done]
    write_lock = threading.Lock()

    def run_one(row):
        analysis = row.get('answer') if row['status'] == 'completed' else ''
        qa_text = '\n\nQuestion:{}\nAnalysis:{}\n'.format(by_id[row['qid']]['question'], analysis)
        msgs = ([dict(role='user', content=prompt + qa_text)] if 'gemini' in model_id.lower()
                else [dict(role='user', content=prompt), dict(role='assistant', content=qa_text)])
        body = dict(model=model_id, temperature=0.0, top_p=1, max_tokens=256, messages=msgs)
        text = 'Failed'
        for attempt in range(6):
            try:
                response, _ = gateway.generate(body)
                text = response['choices'][0]['message']['content']
                break
            except Exception as exc:
                resp = getattr(exc, 'response', None)
                if resp is not None and resp.status_code in (429, 503) and attempt < 5:
                    time.sleep(15 * (attempt + 1) if resp.status_code == 429 else 2 ** (attempt + 1))
                    continue
                break
        found = re.search(r'Extracted answer:\s*(.*?)\s*(?:\n|$)', text)
        record = dict(qid=row['qid'], arm=arm, extraction=text, pred=found.group(1).strip() if found else text.strip())
        with write_lock:
            with target.open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(record, ensure_ascii=False)+'\n')

    if workers <= 1:
        for r in rows:
            run_one(r)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for fut in as_completed([pool.submit(run_one, r) for r in rows]):
                fut.result()


def score(out, arm):
    by_id = {q['qid']: q for q in questions()}
    answers = {r['qid']: r for r in map(json.loads, (out/f'answers_{arm}.jsonl').open(encoding='utf-8'))}
    samples = []
    for record in map(json.loads, (out/f'extracted_{arm}.jsonl').open(encoding='utf-8')):
        q = by_id[record['qid']]
        sample = dict(qid=q['qid'], answer=q['answer'], pred=record['pred'],
                      score=eval_score(q['answer'], record['pred'], q['answer_format']),
                      sources=ast.literal_eval(q['evidence_sources']), doc_type=q['doc_type'])
        pages = ast.literal_eval(q['evidence_pages'])
        context = set(answers[q['qid']].get('context_pages', []))
        sample['evidence_page_recall'] = sum(p in context for p in pages)/len(pages) if pages else None
        samples.append(sample)
    groups = defaultdict(list)
    for s in samples:
        groups['all'].append(s)
        for source in s['sources'] or ['(none)']:
            groups['source: '+source].append(s)
        groups['type: '+s['doc_type']].append(s)
    summary = {}
    for name, group in sorted(groups.items()):
        acc, f1 = eval_acc_and_f1(group)
        recalls = [s['evidence_page_recall'] for s in group if s['evidence_page_recall'] is not None]
        summary[name] = dict(n=len(group), accuracy=round(acc, 4), f1=round(f1, 4),
                             evidence_page_recall=round(sum(recalls)/len(recalls), 4) if recalls else None)
    (out/f'scores_{arm}.jsonl').write_text(''.join(json.dumps(s, ensure_ascii=False)+'\n' for s in samples), encoding='utf-8')
    (out/f'summary_{arm}.json').write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding='utf-8')
    for name, values in summary.items():
        print(f'{name:45} {values}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('step', choices=('answer', 'extract', 'score'))
    parser.add_argument('out')
    parser.add_argument('--arm', default='full', choices=components.ARMS)
    parser.add_argument('--questions', default='')
    parser.add_argument('--workers', type=int, default=0, help='Parallel workers (default: 3 for answer, 6 for extract)')
    parser.add_argument('--images', action='store_true', help='Force VLM image input whenever any source has an image (alias for --images-mode force)')
    parser.add_argument('--images-mode', default='', choices=('', 'off', 'auto', 'force'),
                        help='Image gating mode: off (text-only), auto (production selective needs_source_images), force (always attach)')
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.step == 'answer':
        mode = args.images_mode or ('force' if args.images else 'off')
        answer(out, args.arm, set(filter(None, args.questions.split(','))), workers=args.workers or 3, images_mode=mode)
    elif args.step == 'extract':
        extract(out, args.arm, workers=args.workers or 6)
    else:
        score(out, args.arm)


if __name__ == '__main__':
    main()
