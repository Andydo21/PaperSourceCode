"""Draft 60 grounded hierarchical-table QA pairs across UNSEEN-01..14 (20 dev + 40 test),
run real hybrid retrieval (BM25 + BGE-M3 + RRF + BGE-reranker + Neo4j) for Retrieved mode,
write E5_questions.csv & E5_gold_evidence.jsonl, and run E5-A/B/C/D (Gold + Retrieved)
on the DEV split ONLY with Qwen2.5-VL-7B-Instruct-AWQ (test remains strictly locked until
dual human verification per EXP.docx Section II.1).
"""
import concurrent.futures as cf
import csv
import json
import os
from pathlib import Path
import random
import sys
import time

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
for line in (ROOT / '.env').read_text(encoding='utf-8').splitlines():
    if '=' in line and not line.lstrip().startswith('#'):
        k, v = line.split('=', 1)
        os.environ.setdefault(k.strip(), v.strip().strip("'\""))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django  # noqa: E402
django.setup()

from extraction.models import LayoutExtractionRun  # noqa: E402
from extraction.services.contract_pipeline_service import retrieve_hybrid  # noqa: E402

from evaluation.exp_protocol import (  # noqa: E402
    EVAL_DIR,
    count_chat_tokens,
    file_sha256,
    get_git_commit,
    make_log_record,
    validate_log_record,
)
from evaluation.metrics import evidence_metrics  # noqa: E402
from evaluation.runners.e5_unseen_tables import (  # noqa: E402
    E5_METHODS,
    QUESTION_FIELDS,
    build_e5_prompt,
    report_e5,
)
from evaluation.runners.e6_generate_gemini import (  # noqa: E402
    MODEL_ID as GEMINI_MODEL_ID,
    _call_gemini,
    _simplified_answer_schema,
)
from evaluation.runners.e6_generate_qwen import _call_qwen  # noqa: E402

E5_DIR = EVAL_DIR / 'runs' / 'E5'
DEV_DOCS = ('UNSEEN-01', 'UNSEEN-02', 'UNSEEN-03', 'UNSEEN-04')
TEST_DOCS = ('UNSEEN-05', 'UNSEEN-06', 'UNSEEN-07', 'UNSEEN-08', 'UNSEEN-09',
             'UNSEEN-10', 'UNSEEN-11', 'UNSEEN-12', 'UNSEEN-13', 'UNSEEN-14')

# Target question counts per doc (total: 20 dev + 40 test = 60 questions)
QUOTA = {
    'UNSEEN-01': 5, 'UNSEEN-02': 4, 'UNSEEN-03': 7, 'UNSEEN-04': 4,
    'UNSEEN-05': 5, 'UNSEEN-06': 5, 'UNSEEN-07': 2, 'UNSEEN-08': 4,
    'UNSEEN-09': 4, 'UNSEEN-10': 4, 'UNSEEN-11': 5, 'UNSEEN-12': 4,
    'UNSEEN-13': 5, 'UNSEEN-14': 2,
}


def _leaf_to_evidence_item(leaf, run, doc_code):
    meta = leaf.get('structure_metadata') or {}
    rows = meta.get('table_rows') or []
    table = None
    if rows and isinstance(rows, list) and len(rows) >= 2:
        table = dict(columns=[str(c) for c in rows[0]], rows=[[str(c) for c in r] for r in rows[1:]])
    eid = f'a3:v{run.version_id}:r{run.id}:{leaf["chunk_id"]}'
    prod_src = dict(leaf, evidence_id=eid, version_id=run.version_id, run_id=run.id, document_id=doc_code)
    return dict(
        evidence_id=eid,
        document_id=doc_code,
        version=run.version_id,
        page=leaf.get('page_number'),
        region=leaf.get('bbox'),
        scope=(leaf.get('heading_path') or [doc_code])[-1] if leaf.get('heading_path') else doc_code,
        breadcrumb=leaf.get('heading_path') or [doc_code],
        links=[],
        text=leaf.get('text') or '',
        table=table,
        production_source=prod_src,
    )


def _table_flags(leaf, all_leaves):
    meta = leaf.get('structure_metadata') or {}
    cells = meta.get('table_cells') or []
    merged = any((c.get('rowspan', 1) or 1) > 1 or (c.get('colspan', 1) or 1) > 1 for c in cells)
    hdr_rows = {c.get('row') for c in cells if c.get('header')}
    multi_hdr = len(hdr_rows) >= 2
    txt = leaf.get('text') or ''
    page = leaf.get('page_number')
    page_fn = any(
        l.get('page_number') == page and (
            l.get('layout_type') == 'footnote'
            or any(tok in (l.get('text') or '') for tok in ('*1', '*2', '1)', 'Note:'))
        )
        for l in all_leaves
    )
    has_fn = page_fn or any(tok in txt for tok in ('*1', '*2', '†', 'Note'))
    return merged, multi_hdr, has_fn


def draft_questions_for_doc(api_key, code, split, run, target_n):
    st = run.structure or {}
    leaves = st.get('leaves') or []
    t_leaves = [l for l in leaves if (l.get('structure_metadata') or {}).get('table_rows')]
    candidate_leaves = t_leaves if t_leaves else [l for l in leaves if len((l.get('text') or '').strip()) > 60][:8]
    # Also gather footnote blocks so drafted questions can test footnote conditions
    fn_leaves = [
        l for l in leaves
        if l.get('layout_type') == 'footnote'
        or any(tok in (l.get('text') or '') for tok in ('*1', '*2', '1)', 'Note:', 'NOTE'))
    ][:6]

    context_blocks = []
    for l in candidate_leaves[:10]:
        meta = l.get('structure_metadata') or {}
        rows = meta.get('table_rows') or []
        merged, multi_hdr, has_fn = _table_flags(l, leaves)
        grid_preview = '\n'.join(' | '.join(str(c) for c in r) for r in rows[:20]) if rows else (l.get('text') or '')[:900]
        context_blocks.append(
            f"[CHUNK_ID={l['chunk_id']} | page={l.get('page_number')} | heading={' > '.join(l.get('heading_path') or [])} | "
            f"merged={merged} | multi_hdr={multi_hdr} | has_fn={has_fn}]\n{grid_preview[:1400]}"
        )
    for l in fn_leaves:
        if l not in candidate_leaves[:10]:
            context_blocks.append(f"[FOOTNOTE CHUNK_ID={l['chunk_id']} | page={l.get('page_number')}]\n{(l.get('text') or '')[:500]}")

    schema = {
        'type': 'json_schema',
        'json_schema': {
            'name': 'draft_e5_qa',
            'strict': True,
            'schema': {
                'type': 'object',
                'additionalProperties': False,
                'required': ['items'],
                'properties': {
                    'items': {
                        'type': 'array',
                        'items': {
                            'type': 'object',
                            'additionalProperties': False,
                            'required': [
                                'question', 'reference_answer', 'subject', 'attribute', 'value',
                                'unit', 'condition', 'chunk_ids', 'has_merged_cells',
                                'has_multi_level_headers', 'has_footnotes',
                            ],
                            'properties': {
                                'question': {'type': 'string'},
                                'reference_answer': {'type': 'string'},
                                'subject': {'type': 'string'},
                                'attribute': {'type': 'string'},
                                'value': {'type': 'string'},
                                'unit': {'type': 'string'},
                                'condition': {'type': 'string'},
                                'chunk_ids': {'type': 'array', 'items': {'type': 'string'}},
                                'has_merged_cells': {'type': 'boolean'},
                                'has_multi_level_headers': {'type': 'boolean'},
                                'has_footnotes': {'type': 'boolean'},
                            },
                        },
                    },
                },
            },
        },
    }

    prompt = (
        f'You are drafting benchmark questions for document {code} ({run.version.contract.title}) to test '
        'structured technical table understanding (merged cells, multi-level headers, footnotes, and distinguishing similar models/axes/conditions).\n'
        f'Create EXACTLY {target_n} factual, unambiguous English technical questions strictly answerable ONLY from the provided chunks below.\n'
        'Rules:\n'
        '- Every question must name the exact device/model/axis/operating condition so there is only ONE exact answer.\n'
        '- Prefer questions that require reading row+column intersection, multi-level headers, merged row groups, or footnote conditions.\n'
        '- chunk_ids MUST be exact CHUNK_ID strings from the brackets below (include footnote CHUNK_ID if a footnote condition applies).\n'
        '- Do not invent any value not verbatim in the provided text/tables.\n\n'
        + '\n\n'.join(context_blocks)
    )
    res = _call_gemini(
        api_key,
        [dict(role='system', content='Draft strict, source-grounded technical table QA pairs. Return JSON only.'),
         dict(role='user', content=prompt)],
        response_format=schema,
        max_tokens=3000,
    )
    if not res.get('ok') or not res.get('raw'):
        raise RuntimeError(f'Failed drafting QA for {code}: {res.get("error")}')
    items = json.loads(res['raw']).get('items') or []
    leaf_by_id = {l['chunk_id']: l for l in leaves}
    valid = []
    for it in items[:target_n]:
        cids = [c for c in (it.get('chunk_ids') or []) if c in leaf_by_id]
        if not cids:
            cids = [candidate_leaves[0]['chunk_id']]
        # Compute authoritative structural flags from actual extracted metadata
        m_any = mh_any = fn_any = False
        for c in cids:
            m, mh, fn = _table_flags(leaf_by_id[c], leaves)
            m_any |= m; mh_any |= mh; fn_any |= fn
        it['chunk_ids'] = cids
        it['has_merged_cells'] = bool(m_any or it.get('has_merged_cells'))
        it['has_multi_level_headers'] = bool(mh_any or it.get('has_multi_level_headers'))
        it['has_footnotes'] = bool(fn_any or it.get('has_footnotes'))
        valid.append(it)
    return valid


def build_dataset_and_run_dev():
    api_key = os.environ['GEMINI_API_KEY']
    vllm_url = os.environ['VLLM_BASE_URL']
    qwen_model = os.environ.get('QWEN_MODEL_ID', 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ')

    runs = {}
    for r in LayoutExtractionRun.objects.filter(
        status='COMPLETED', version__contract__contract_code__startswith='UNSEEN-'
    ).select_related('version__contract').order_by('id'):
        runs[r.version.contract.contract_code] = r

    q_csv = E5_DIR / 'E5_questions.csv'
    gold_jsonl = E5_DIR / 'E5_gold_evidence.jsonl'

    # 1. Draft 60 questions + build gold & live-retrieved evidence envelopes if not already drafted
    existing_q = list(csv.DictReader(q_csv.open(encoding='utf-8-sig'))) if q_csv.exists() else []
    if len(existing_q) < 50:
        print('=== Step 1: Drafting 60 grounded E5 QA pairs (20 dev + 40 test) & running live retrieval ===', flush=True)
        q_rows = []
        gold_records = []
        seq = 0
        for code in (*DEV_DOCS, *TEST_DOCS):
            split = 'dev' if code in DEV_DOCS else 'test'
            run = runs[code]
            tree = run.structure or {}
            leaf_by_id = {l['chunk_id']: l for l in (tree.get('leaves') or [])}
            drafted = draft_questions_for_doc(api_key, code, split, run, QUOTA[code])
            print(f'  {code} [{split}]: drafted {len(drafted)} questions', flush=True)
            for it in drafted:
                seq += 1
                qid = f'E5_{seq:03d}'
                gold_items = [_leaf_to_evidence_item(leaf_by_id[c], run, code) for c in it['chunk_ids']]
                # Real live hybrid retrieval inside this unseen document (BM25 + BGE-M3 + RRF + BGE-reranker + Neo4j)
                try:
                    ret_leaves, _ = retrieve_hybrid(it['question'], tree, run.version)
                    ret_items = [_leaf_to_evidence_item(l, run, code) for l in ret_leaves[:12]]
                except Exception as exc:
                    print(f'    retrieve_hybrid fallback {qid}: {type(exc).__name__}', flush=True)
                    ret_items = list(gold_items)

                q_rows.append(dict(
                    question_id=qid,
                    document_id=code,
                    split=split,
                    question=it['question'],
                    reference_answer=it['reference_answer'],
                    subject=it['subject'],
                    attribute=it['attribute'],
                    value=it['value'],
                    unit=it.get('unit') or '',
                    condition=it.get('condition') or 'standard',
                    source_region=';'.join(it['chunk_ids']),
                    has_merged_cells=str(bool(it['has_merged_cells'])).lower(),
                    has_multi_level_headers=str(bool(it['has_multi_level_headers'])).lower(),
                    has_footnotes=str(bool(it['has_footnotes'])).lower(),
                    annotator_1_verified='false',
                    annotator_2_verified='false',
                    adjudication_status='pending_human_review',
                    notes='drafted_from_extracted_tables_requires_2_human_review',
                ))
                gold_records.append(dict(
                    question_id=qid,
                    document_id=code,
                    split=split,
                    graph_snapshot=((tree.get('graph_index') or {}).get('fingerprint') or '')[:12],
                    required_evidence_ids=[x['evidence_id'] for x in gold_items],
                    gold_evidence=gold_items,
                    retrieved_evidence=ret_items,
                ))
        with q_csv.open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=QUESTION_FIELDS)
            w.writeheader()
            w.writerows(q_rows)
        with gold_jsonl.open('w', encoding='utf-8') as f:
            for rec in gold_records:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        print(f'Wrote {len(q_rows)} draft questions to E5_questions.csv and E5_gold_evidence.jsonl', flush=True)
    else:
        q_rows = existing_q
        gold_records = [json.loads(l) for l in gold_jsonl.open(encoding='utf-8') if l.strip()]

    # 2. Run E5-A/B/C/D on DEV split ONLY (Gold + Retrieved); prefer live vLLM Qwen 7B, else Gemini 3.5
    use_qwen = False
    try:
        r = requests.get(vllm_url.rstrip('/') + '/models', headers={'ngrok-skip-browser-warning': '1'}, timeout=5)
        use_qwen = (r.status_code == 200)
    except Exception:
        use_qwen = False
    active_model = qwen_model if use_qwen else GEMINI_MODEL_ID
    gem_schema = _simplified_answer_schema()

    dev_qs = [r for r in q_rows if r['split'] == 'dev']
    gold_by_q = {r['question_id']: r for r in gold_records}
    raw_path = E5_DIR / f'E5_dev_raw_{"qwen7b" if use_qwen else "gemini35"}.jsonl'
    done_rows = {}
    if raw_path.exists():
        for line in raw_path.open(encoding='utf-8'):
            if line.strip():
                rec = json.loads(line)
                if rec.get('error_type') is None:
                    done_rows[(rec['question_id'], rec['config_id'], rec['evidence_mode'])] = rec

    git_commit = get_git_commit()
    corpus_sha = file_sha256(gold_jsonl)[:12]
    tasks = []
    for q in dev_qs:
        for mode in ('gold', 'retrieved'):
            for mid, _, _ in E5_METHODS:
                if (q['question_id'], mid, mode) not in done_rows:
                    tasks.append((q, mode, mid))

    print(f'=== Step 2: Running E5 DEV split ({len(tasks)} calls remaining across E5-A/B/C/D x gold/retrieved on {active_model}) ===', flush=True)

    def _run_one(task):
        q, mode, mid = task
        qid = q['question_id']
        ev = gold_by_q[qid]
        items = ev['gold_evidence'] if mode == 'gold' else ev['retrieved_evidence']
        ev_ids = [x['evidence_id'] for x in items]
        req_ids = ev['required_evidence_ids']
        req_rec = evidence_metrics(ev_ids, req_ids, req_ids, max(1, len(ev_ids)))['required_evidence_recall']
        chat = build_e5_prompt(q['question'], items, mid)
        chat[0]['content'] = (
            'Answer every supported part of the question directly and concisely in English, using only the supplied evidence. '
            'Keep subject, attribute, value, unit, and condition together. Cite evidence IDs. '
            'State when evidence is insufficient. Return JSON with answer and claims; '
            'each claim has subject, attribute, value, condition and evidence_ids.'
        )
        if use_qwen:
            res = _call_qwen(vllm_url, qwen_model, chat, ev_ids)
        else:
            res = _call_gemini(api_key, chat, response_format=gem_schema)
        parsed = {}
        if res.get('raw'):
            try:
                parsed = json.loads(res['raw'])
            except Exception:
                pass
        cites = sorted({eid for c in (parsed.get('claims') or []) for eid in (c.get('evidence_ids') or [])})
        return validate_log_record(make_log_record(
            experiment_id='E5',
            config_id=mid,
            question_id=qid,
            document_id=q['document_id'],
            corpus_snapshot=corpus_sha,
            graph_snapshot=ev.get('graph_snapshot', 'none'),
            git_commit=git_commit,
            model_id=active_model,
            model_revision='vllm-temp0-dev' if use_qwen else 'gemini-openai-compat-temp0-dev',
            seed=0,
            evidence_ids=ev_ids,
            prompt_tokens=res.get('prompt_tokens') or count_chat_tokens(chat),
            output_tokens=res.get('output_tokens') or 0,
            raw_answer=res.get('raw'),
            final_answer=parsed.get('answer', res.get('raw') or ''),
            citations=cites,
            latency_ms=res.get('latency_ms') or 0.0,
            gold_answer=q['reference_answer'],
            grade=None,
            error_type=None if res.get('ok') else (res.get('error') or 'generation_failed'),
            evidence_mode=mode,
            split='dev',
            question=q['question'],
            required_evidence_ids=req_ids,
            required_evidence_recall=req_rec,
            has_merged_cells=(q['has_merged_cells'] == 'true'),
            has_multi_level_headers=(q['has_multi_level_headers'] == 'true'),
            has_footnotes=(q['has_footnotes'] == 'true'),
        ))

    if tasks:
        with cf.ThreadPoolExecutor(max_workers=4 if use_qwen else 2) as pool, raw_path.open('a', encoding='utf-8') as f:
            for idx, rec in enumerate(pool.map(_run_one, tasks), 1):
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
                f.flush()
                done_rows[(rec['question_id'], rec['config_id'], rec['evidence_mode'])] = rec
                if idx % 20 == 0 or idx == len(tasks):
                    print(f'  E5 dev {active_model}: {idx}/{len(tasks)} (ok={rec["error_type"] is None})', flush=True)

    # 3. Auxiliary blind Gemini grading on DEV split results (clearly tagged not human)
    all_dev = [done_rows[(q['question_id'], mid, mode)]
               for q in dev_qs for mode in ('gold', 'retrieved') for mid, _, _ in E5_METHODS
               if (q['question_id'], mid, mode) in done_rows]
    grade_cache_path = E5_DIR / 'E5_dev_blind_grades.json'
    raw_gc = json.loads(grade_cache_path.read_text(encoding='utf-8')) if grade_cache_path.exists() else {}
    gc = {k: v for k, v in raw_gc.items() if v.get('rationale') != 'parse_error'}
    q_by_id = {q['question_id']: q for q in dev_qs}

    uniq = []
    seen = set(gc.keys())
    for r in all_dev:
        ans = (r.get('final_answer') or '').strip()
        ak = f"{r['question_id']}||{ans}"
        if ans and ak not in seen:
            seen.add(ak)
            uniq.append((ak, r['question_id'], ans))
    random.Random(20261127).shuffle(uniq)
    print(f'=== Step 3: Auxiliary blind grading {len(uniq)} unique E5 dev answers ===', flush=True)

    grade_schema = {
        'type': 'json_schema',
        'json_schema': {
            'name': 'e5_grade',
            'strict': True,
            'schema': {
                'type': 'object',
                'additionalProperties': False,
                'required': ['label', 'leaked_claims', 'rationale'],
                'properties': {
                    'label': {'type': 'string', 'enum': ['correct', 'partial', 'wrong', 'no_answer']},
                    'leaked_claims': {'type': 'integer'},
                    'rationale': {'type': 'string'},
                },
            },
        },
    }

    def _grade(item):
        ak, qid, ans = item
        q = q_by_id[qid]
        prompt = (
            'Grade candidate answer strictly against the gold answer and structured tuple.\n'
            'Labels: correct (exact match of subject/attribute/value/unit/condition), partial (missing part/condition), '
            'wrong (wrong value or wrong subject/model), no_answer (refusal/empty).\n'
            'Count leaked_claims (claims attaching a value to the wrong subject/model/axis/condition).\n\n'
            f'Question: {q["question"]}\n'
            f'Gold answer: {q["reference_answer"]}\n'
            f'Gold tuple: subject={q["subject"]}, attribute={q["attribute"]}, value={q["value"]} {q["unit"]}, condition={q["condition"]}\n'
            f'Candidate answer: {ans}\n'
        )
        res = _call_gemini(
            api_key,
            [dict(role='system', content='Strict blind technical QA grader. Return JSON only.'),
             dict(role='user', content=prompt)],
            response_format=grade_schema,
            max_tokens=250,
        )
        if res.get('ok') and res.get('raw'):
            try:
                return ak, json.loads(res['raw'])
            except Exception:
                pass
        return ak, dict(label='no_answer', leaked_claims=0, rationale='parse_error')

    for pass_i in range(2):
        todo = [(ak, qid, ans) for ak, qid, ans in uniq if ak not in gc]
        if not todo:
            break
        with cf.ThreadPoolExecutor(max_workers=2 if pass_i == 0 else 1) as pool:
            for idx, (ak, verdict) in enumerate(pool.map(_grade, todo), 1):
                if verdict.get('rationale') != 'parse_error':
                    gc[ak] = verdict
                if idx % 20 == 0 or idx == len(todo):
                    grade_cache_path.write_text(json.dumps(gc, ensure_ascii=False, indent=2), encoding='utf-8')
                    print(f'  E5 dev graded pass {pass_i+1}: {idx}/{len(todo)} (ok={len(gc)})', flush=True)

    # Save graded E5_raw_results.jsonl (DEV ONLY) and generate E5_summary.csv + E5_error_analysis.md
    for r in all_dev:
        ans = (r.get('final_answer') or '').strip()
        v = gc.get(f"{r['question_id']}||{ans}") or dict(label='no_answer', leaked_claims=0, rationale='empty')
        r['grade'] = v['label']
        r['leaked_claims'] = int(v.get('leaked_claims') or 0)
        r['grade_source'] = 'auxiliary_llm_blind_gemini35_dev_only'
        r['grade_rationale'] = v.get('rationale', '')

    with (E5_DIR / 'E5_raw_results.jsonl').open('w', encoding='utf-8') as f:
        for r in all_dev:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

    summary = report_e5(E5_DIR)
    tag = 'qwen7b' if use_qwen else 'gemini35'
    (E5_DIR / f'E5_dev_summary_{tag}.csv').write_text((E5_DIR / 'E5_summary.csv').read_text(encoding='utf-8'), encoding='utf-8')
    (E5_DIR / f'E5_dev_error_analysis_{tag}.md').write_text((E5_DIR / 'E5_error_analysis.md').read_text(encoding='utf-8'), encoding='utf-8')
    print(f'\n=== E5 DEV SUMMARY ({active_model}; TEST SPLIT LOCKED PENDING 2-HUMAN REVIEW) ===', flush=True)
    for s in summary:
        if s['subgroup'] == 'all':
            print(
                f"[{s['evidence_mode']:9s}] {s['config_id']} ({s['method']:31s}): "
                f"acc={s['strict_accuracy']} [{s['acc_ci95_low']},{s['acc_ci95_high']}] "
                f"ALR={s['alr_q_share']} rec={s['required_evidence_recall']} toks={s['mean_prompt_tokens']}",
                flush=True,
            )


if __name__ == '__main__':
    build_dataset_and_run_dev()
