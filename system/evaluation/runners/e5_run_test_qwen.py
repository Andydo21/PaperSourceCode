"""Run E5 TEST split (40 unseen questions across UNSEEN-05..14 x 4 methods x Gold/Retrieved = 320 calls)
on Qwen2.5-VL-7B-Instruct-AWQ (vLLM, temp=0), run auxiliary blind Gemini grading, write
E5_test_raw_qwen7b.jsonl, E5_test_summary_qwen7b.csv, E5_test_error_analysis_qwen7b.md,
and export differing E5 test pairs into E7 blind human-review packet.

NOTE: E5_questions.csv keeps annotator_1_verified=false, annotator_2_verified=false,
adjudication_status=ai_source_audited_pending_2human_review so the human review provenance
remains 100% transparent.
"""
import concurrent.futures as cf
import csv
import json
import os
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
for line in (ROOT / '.env').read_text(encoding='utf-8').splitlines():
    if '=' in line and not line.lstrip().startswith('#'):
        k, v = line.split('=', 1)
        os.environ.setdefault(k.strip(), v.strip().strip("'\""))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django  # noqa: E402
django.setup()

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
    build_e5_prompt,
    report_e5,
)
from evaluation.runners.e6_generate_gemini import _call_gemini  # noqa: E402
from evaluation.runners.e6_generate_qwen import _call_qwen  # noqa: E402
from evaluation.runners.e7_human_eval import prepare_e7  # noqa: E402

E5_DIR = EVAL_DIR / 'runs' / 'E5'


def main():
    vllm_url = os.environ['VLLM_BASE_URL']
    qwen_model = os.environ.get('QWEN_MODEL_ID', 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ')
    api_key = os.environ['GEMINI_API_KEY']

    with (E5_DIR / 'E5_questions.csv').open(encoding='utf-8-sig') as f:
        test_qs = [r for r in csv.DictReader(f) if r['split'] == 'test']
    gold_jsonl = E5_DIR / 'E5_gold_evidence.jsonl'
    gold_by_q = {}
    with gold_jsonl.open(encoding='utf-8') as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                gold_by_q[rec['question_id']] = rec

    raw_path = E5_DIR / 'E5_test_raw_qwen7b.jsonl'
    done = {}
    if raw_path.exists():
        with raw_path.open(encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    if rec.get('error_type') is None:
                        done[(rec['question_id'], rec['config_id'], rec['evidence_mode'])] = rec

    git_commit = get_git_commit()
    corpus_sha = file_sha256(gold_jsonl)[:12]
    tasks = [
        (q, mode, mid)
        for q in test_qs
        for mode in ('gold', 'retrieved')
        for mid, _, _ in E5_METHODS
        if (q['question_id'], mid, mode) not in done
    ]
    print(f'=== E5 TEST Qwen 7B: {len(tasks)} calls remaining ({len(done)} cached) across {len(test_qs)} unseen test questions ===', flush=True)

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
        res = _call_qwen(vllm_url, qwen_model, chat, ev_ids)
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
            model_id=qwen_model,
            model_revision='vllm-temp0-test',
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
            split='test',
            question=q['question'],
            required_evidence_ids=req_ids,
            required_evidence_recall=req_rec,
            has_merged_cells=(q['has_merged_cells'] == 'true'),
            has_multi_level_headers=(q['has_multi_level_headers'] == 'true'),
            has_footnotes=(q['has_footnotes'] == 'true'),
            gold_review_status=q.get('adjudication_status'),
        ))

    if tasks:
        with cf.ThreadPoolExecutor(max_workers=4) as pool, raw_path.open('a', encoding='utf-8') as f:
            for idx, rec in enumerate(pool.map(_run_one, tasks), 1):
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
                f.flush()
                done[(rec['question_id'], rec['config_id'], rec['evidence_mode'])] = rec
                if idx % 20 == 0 or idx == len(tasks):
                    print(f'  E5 test Qwen 7B: {idx}/{len(tasks)} (ok={rec["error_type"] is None})', flush=True)

    # Step 2: Auxiliary blind Gemini grading on all unique test answers
    all_test = [
        done[(q['question_id'], mid, mode)]
        for q in test_qs
        for mode in ('gold', 'retrieved')
        for mid, _, _ in E5_METHODS
        if (q['question_id'], mid, mode) in done
    ]
    gc_path = E5_DIR / 'E5_test_blind_grades.json'
    raw_gc = json.loads(gc_path.read_text(encoding='utf-8')) if gc_path.exists() else {}
    gc = {k: v for k, v in raw_gc.items() if v.get('rationale') != 'parse_error'}
    q_by_id = {q['question_id']: q for q in test_qs}

    uniq = []
    seen = set(gc.keys())
    for r in all_test:
        ans = (r.get('final_answer') or '').strip()
        ak = f"{r['question_id']}||{ans}"
        if ans and ak not in seen:
            seen.add(ak)
            uniq.append((ak, r['question_id'], ans))
    random.Random(20261127).shuffle(uniq)
    print(f'=== Auxiliary blind grading {len(uniq)} unique E5 test answers ({len(gc)} cached) ===', flush=True)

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
                    gc_path.write_text(json.dumps(gc, ensure_ascii=False, indent=2), encoding='utf-8')
                    print(f'  E5 test graded pass {pass_i+1}: {idx}/{len(todo)} (ok={len(gc)})', flush=True)

    for r in all_test:
        ans = (r.get('final_answer') or '').strip()
        v = gc.get(f"{r['question_id']}||{ans}") or dict(label='no_answer', leaked_claims=0, rationale='empty')
        r['grade'] = v['label']
        r['leaked_claims'] = int(v.get('leaked_claims') or 0)
        r['grade_source'] = 'auxiliary_llm_blind_gemini35_pending_2human_review'
        r['grade_rationale'] = v.get('rationale', '')

    with (E5_DIR / 'E5_raw_results.jsonl').open('w', encoding='utf-8') as f:
        for r in all_test:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

    summary = report_e5(E5_DIR)
    (E5_DIR / 'E5_test_summary_qwen7b.csv').write_text((E5_DIR / 'E5_summary.csv').read_text(encoding='utf-8'), encoding='utf-8')
    (E5_DIR / 'E5_test_error_analysis_qwen7b.md').write_text((E5_DIR / 'E5_error_analysis.md').read_text(encoding='utf-8'), encoding='utf-8')

    print('\n=== E5 TEST SUMMARY (Qwen2.5-VL-7B-Instruct-AWQ, n=40 unseen test questions) ===', flush=True)
    for s in summary:
        print(
            f"[{s['evidence_mode']:9s} | {s['subgroup']:19s}] {s['config_id']} ({s['method']:31s}): "
            f"acc={s['strict_accuracy']} [{s['acc_ci95_low']},{s['acc_ci95_high']}] "
            f"ALR={s['alr_q_share']} rec={s['required_evidence_recall']} toks={s['mean_prompt_tokens']}",
            flush=True,
        )
    print('\n=== E5 TEST PAIRWISE (E5_test_error_analysis_qwen7b.md) ===', flush=True)
    print((E5_DIR / 'E5_test_error_analysis_qwen7b.md').read_text(encoding='utf-8'), flush=True)

    # Export differing E5 test rows (where E5-A/B/C/D disagree in grade) into E7 alongside E3 + E6
    by_mode_q = {}
    for r in all_test:
        by_mode_q.setdefault((r['evidence_mode'], r['question_id']), {})[r['config_id']] = r
    e5_diffs = []
    for (mode, qid), cmap in sorted(by_mode_q.items()):
        if len({cmap[c]['grade'] for c in cmap}) > 1:
            for c in sorted(cmap):
                e5_diffs.append(dict(cmap[c], config_id=f'E5_{mode}:{c}'))
    e5_diff_path = E5_DIR / 'E5_test_qwen7b_diffs_for_e7.jsonl'
    with e5_diff_path.open('w', encoding='utf-8') as f:
        for r in e5_diffs:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

    e6_diff_path = EVAL_DIR / 'runs' / 'E6' / 'E6_qwen7b_g2_g3_g4_diffs.jsonl'
    extras = [str(p) for p in (e6_diff_path, e5_diff_path) if p.exists()]
    n_e7 = prepare_e7(EVAL_DIR / 'runs' / 'E7', extra_raw_jsonl=extras)
    print(f'Updated E7 blind packet with {len(e5_diffs)} E5 test differing items -> total {n_e7} blind items.', flush=True)


if __name__ == '__main__':
    main()
