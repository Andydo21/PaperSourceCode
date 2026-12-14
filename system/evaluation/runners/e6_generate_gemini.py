"""E6 answer-level generation & auxiliary blind grading on DENSO 50 using gemini-3.5-flash-lite.

Reads the exact live-reranker evidence lists from runs/E6/E6_protocol_log.jsonl,
deduplicates identical (question_id, evidence_ids) prompts across G0-G4 (temp=0
deterministic), generates structured JSON answers via Gemini's OpenAI-compatible
endpoint, runs an auxiliary blind Gemini grading pass (clearly tagged
`llm_blind_grade`, never replacing human E7), and exports differing G2/G3/G4
pairs for E7 human evaluation.
"""
import concurrent.futures as cf
import csv
import json
import os
from pathlib import Path
import random
import time

import requests

from ..ablation_adapters import messages
from ..exp_protocol import (
    EVAL_DIR,
    bootstrap_ci,
    exact_mcnemar,
    get_git_commit,
    make_log_record,
    validate_log_record,
)
from .pilot_run import Frozen

GEMINI_BASE_URL = 'https://generativelanguage.googleapis.com/v1beta/openai'
MODEL_ID = 'gemini-3.5-flash-lite'                       # grader model (unchanged across reruns)
GEN_MODEL = os.environ.get('GEMINI_GEN_MODEL', MODEL_ID)  # answer generator; rerun with a stronger model via env
GRADER_MODEL = os.environ.get('GEMINI_GRADER_MODEL', GEN_MODEL)  # default calls (graders) follow the generator
_KEYS, _KEY_POS = [], [0]


def _next_key(current):
    """On 429 move to the next key of GEMINI_API_KEYS (comma-separated); a single key stays as is."""
    if not _KEYS:
        _KEYS.extend(k.strip() for k in (os.environ.get('GEMINI_API_KEYS') or '').replace(';', ',').split(',') if k.strip())
    if not _KEYS:
        return current
    _KEY_POS[0] = (_KEY_POS[0] + 1) % len(_KEYS)
    return _KEYS[_KEY_POS[0]]


def _load_env():
    env_path = EVAL_DIR.parent / '.env'
    if env_path.exists():
        for line in env_path.read_text(encoding='utf-8').splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def _simplified_answer_schema():
    """Simplified strict JSON schema matching E3_gemini35 (avoids Gemini enum-state limit)."""
    claim = {
        'type': 'object',
        'additionalProperties': False,
        'required': ['subject', 'attribute', 'value', 'condition', 'evidence_ids'],
        'properties': {
            'subject': {'type': 'string'},
            'attribute': {'type': 'string'},
            'value': {'type': 'string'},
            'condition': {'type': 'string'},
            'evidence_ids': {'type': 'array', 'items': {'type': 'string'}},
        },
    }
    return {
        'type': 'json_schema',
        'json_schema': {
            'name': 'e6_answer',
            'strict': True,
            'schema': {
                'type': 'object',
                'additionalProperties': False,
                'required': ['answer', 'claims'],
                'properties': {
                    'answer': {'type': 'string'},
                    'claims': {'type': 'array', 'items': claim},
                },
            },
        },
    }


def _call_gemini(api_key, chat, response_format=None, max_tokens=2048, model=None):
    body = dict(model=model or GRADER_MODEL, messages=chat, temperature=0.0, max_tokens=max_tokens)
    if response_format is not None:
        body['response_format'] = response_format

    _next_key(None) if not _KEYS else None  # load the key list once
    tries = 5 + 2 * len(_KEYS)               # room to walk every key twice on 429
    for attempt in range(tries):
        t0 = time.perf_counter()
        try:
            resp = requests.post(
                f'{GEMINI_BASE_URL}/chat/completions',
                headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
                json=body,
                timeout=120,
            )
            if resp.status_code == 429:
                api_key = _next_key(api_key)
                time.sleep(2 + random.random())
                continue
            if resp.status_code in (500, 502, 503, 504):
                time.sleep(min(20, 2 ** min(attempt, 5) + random.random()))
                continue
            if resp.status_code == 400 and response_format is not None and 'states' in resp.text.lower():
                body['response_format'] = {'type': 'json_object'}
                continue
            resp.raise_for_status()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            data = resp.json()
            choice = data['choices'][0]
            content = choice['message'].get('content') or ''
            usage = data.get('usage') or {}
            return dict(
                ok=True,
                raw=content,
                prompt_tokens=usage.get('prompt_tokens') or 0,
                output_tokens=usage.get('completion_tokens') or 0,
                latency_ms=ms,
                finish_reason=choice.get('finish_reason'),
            )
        except Exception as exc:
            if attempt >= 4:
                return dict(ok=False, error=f'{type(exc).__name__}: {str(exc)[:200]}',
                            raw=None, prompt_tokens=0, output_tokens=0, latency_ms=0.0, finish_reason='error')
            time.sleep(min(15, 2 ** attempt))
    return dict(ok=False, error='ExhaustedRetries', raw=None, prompt_tokens=0, output_tokens=0, latency_ms=0.0, finish_reason='error')


def run_e6_generation(out_dir=None, workers=4):
    _load_env()
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        raise RuntimeError('GEMINI_API_KEY not set')

    out_dir = Path(out_dir or (EVAL_DIR / 'runs' / 'E6'))
    fz = Frozen(EVAL_DIR / 'frozen_20261030')
    q_by_id = {q['question_id']: q for q in fz.questions}
    proto_rows = [json.loads(l) for l in (out_dir / 'E6_protocol_log.jsonl').open(encoding='utf-8') if l.strip()]

    # Resume cache keyed by (question_id, tuple(evidence_ids))
    cache_path = out_dir / 'E6_gemini35_cache.jsonl'
    cache = {}
    if cache_path.exists():
        for line in cache_path.open(encoding='utf-8'):
            if line.strip():
                rec = json.loads(line)
                if rec.get('ok'):
                    cache[(rec['question_id'], tuple(rec['evidence_ids']))] = rec

    unique_tasks = []
    seen = set(cache.keys())
    for r in proto_rows:
        key = (r['question_id'], tuple(r['evidence_ids']))
        if key not in seen:
            seen.add(key)
            unique_tasks.append((r['question_id'], r['evidence_ids']))

    print(f'E6 Gemini generation: {len(unique_tasks)} remaining unique prompts ({len(cache)} cached)', flush=True)
    schema = _simplified_answer_schema()

    def _work(task):
        qid, ev_ids = task
        q = q_by_id[qid]
        chat = messages(q['question'], [fz.nodes[i] for i in ev_ids], 'E')
        res = _call_gemini(api_key, chat, response_format=schema, model=GEN_MODEL)
        parsed = {}
        if res.get('raw'):
            try:
                parsed = json.loads(res['raw'])
            except Exception:
                pass
        cites = sorted({eid for c in (parsed.get('claims') or []) for eid in (c.get('evidence_ids') or [])})
        return dict(
            question_id=qid,
            evidence_ids=ev_ids,
            final_answer=parsed.get('answer', res.get('raw') or ''),
            claims=parsed.get('claims') or [],
            citations=cites,
            **res,
        )

    if unique_tasks:
        with cf.ThreadPoolExecutor(max_workers=workers) as pool, cache_path.open('a', encoding='utf-8') as f:
            for idx, rec in enumerate(pool.map(_work, unique_tasks), 1):
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
                f.flush()
                if rec.get('ok'):
                    cache[(rec['question_id'], tuple(rec['evidence_ids']))] = rec
                if idx % 25 == 0 or idx == len(unique_tasks):
                    print(f'  generated {idx}/{len(unique_tasks)} (ok={rec.get("ok")})', flush=True)

    # Expand cached results to all 250 (config_id, question_id) rows
    git_commit = get_git_commit()
    full_rows = []
    for r in proto_rows:
        key = (r['question_id'], tuple(r['evidence_ids']))
        gen = cache.get(key) or {}
        full_rows.append(validate_log_record(make_log_record(
            experiment_id='E6',
            config_id=r['config_id'],
            question_id=r['question_id'],
            document_id=r['document_id'],
            corpus_snapshot=r['corpus_snapshot'],
            graph_snapshot=r['graph_snapshot'],
            git_commit=git_commit,
            model_id=GEN_MODEL,
            model_revision='openai-compat-temp0',
            seed=0,
            evidence_ids=r['evidence_ids'],
            prompt_tokens=gen.get('prompt_tokens') or r['prompt_tokens'],
            output_tokens=gen.get('output_tokens') or 0,
            raw_answer=gen.get('raw'),
            final_answer=gen.get('final_answer'),
            citations=gen.get('citations') or [],
            latency_ms=gen.get('latency_ms') or 0.0,
            gold_answer=r['gold_answer'],
            grade=None,
            error_type=None if gen.get('ok') else (gen.get('error') or 'generation_failed'),
            required_evidence_ids=r.get('required_evidence_ids'),
            required_evidence_recall=r.get('required_evidence_recall'),
            evidence_precision=r.get('evidence_precision'),
        )))

    # Auxiliary blind LLM grading on unique (question_id, final_answer) pairs (shuffled, config stripped)
    grade_cache_path = out_dir / 'E6_gemini35_blind_grades.json'
    raw_grade_cache = json.loads(grade_cache_path.read_text(encoding='utf-8')) if grade_cache_path.exists() else {}
    # Never reuse failed/rate-limited grading attempts
    grade_cache = {k: v for k, v in raw_grade_cache.items() if v.get('rationale') != 'parse_error'}
    unique_answers = []
    seen_ans = set(grade_cache.keys())
    for r in full_rows:
        ans = (r.get('final_answer') or '').strip()
        ak = f"{r['question_id']}||{ans}"
        if ans and ak not in seen_ans:
            seen_ans.add(ak)
            unique_answers.append((ak, r['question_id'], ans))

    random.Random(20261127).shuffle(unique_answers)
    print(f'E6 auxiliary blind grading: {len(unique_answers)} unique answers ({len(grade_cache)} cached)', flush=True)

    grade_schema = {
        'type': 'json_schema',
        'json_schema': {
            'name': 'blind_grade',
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
            'Grade the candidate answer strictly against the reference answer and gold tuples.\n'
            'Labels:\n'
            '- correct: every requested item matches the reference with right subject/value/condition.\n'
            '- partial: some requested items are right, but at least one requested item/condition is missing.\n'
            '- wrong: contradicts the reference or attaches a value to the wrong subject/model.\n'
            '- no_answer: refuses to answer or provides no substantive answer.\n'
            'Also count leaked_claims (integer: how many claims attach a value to the wrong subject/model/condition).\n\n'
            f'Question: {q["question"]}\n'
            f'Reference answer: {q["reference_answer"]}\n'
            f'Gold tuples: {json.dumps(q.get("ground_truth_tuples") or [], ensure_ascii=False)}\n'
            f'Candidate answer: {ans}\n'
        )
        res = _call_gemini(
            api_key,
            [dict(role='system', content='You are a strict blind technical QA grader. Return JSON only.'),
             dict(role='user', content=prompt)],
            response_format=grade_schema,
            max_tokens=300,
        )
        parsed = dict(label='no_answer', leaked_claims=0, rationale='parse_error')
        if res.get('ok') and res.get('raw'):
            try:
                parsed = json.loads(res['raw'])
            except Exception:
                pass
        return ak, parsed

    if unique_answers:
        with cf.ThreadPoolExecutor(max_workers=workers) as pool:
            for idx, (ak, verdict) in enumerate(pool.map(_grade, unique_answers), 1):
                if verdict.get('rationale') != 'parse_error':
                    grade_cache[ak] = verdict
                if idx % 25 == 0 or idx == len(unique_answers):
                    grade_cache_path.write_text(json.dumps(grade_cache, ensure_ascii=False, indent=2), encoding='utf-8')
                    print(f'  graded {idx}/{len(unique_answers)} (cached_ok={len(grade_cache)})', flush=True)
        grade_cache_path.write_text(json.dumps(grade_cache, ensure_ascii=False, indent=2), encoding='utf-8')

    # Attach auxiliary blind grades and write E6_answers_gemini35.jsonl
    for r in full_rows:
        ans = (r.get('final_answer') or '').strip()
        verdict = grade_cache.get(f"{r['question_id']}||{ans}") or dict(label='no_answer', leaked_claims=0, rationale='empty')
        r['grade'] = verdict['label']
        r['grade_source'] = 'auxiliary_llm_blind_gemini35_not_human'
        r['leaked_claims'] = int(verdict.get('leaked_claims') or 0)
        r['grade_rationale'] = verdict.get('rationale', '')

    with (out_dir / 'E6_answers_gemini35.jsonl').open('w', encoding='utf-8') as f:
        for r in full_rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

    # Update E6_summary_with_gemini35.csv & print summary
    by_cfg = {c: [r for r in full_rows if r['config_id'] == c] for c in ('G0', 'G1', 'G2', 'G3', 'G4')}
    g4_ok = [r['grade'] == 'correct' for r in by_cfg['G4']]
    summary = []
    for cid in ('G0', 'G1', 'G2', 'G3', 'G4'):
        rows = by_cfg[cid]
        ok = [1 if r['grade'] == 'correct' else 0 for r in rows]
        pc = [1 if r['grade'] in ('correct', 'partial') else 0 for r in rows]
        alr = [1 if (r.get('leaked_claims') or 0) > 0 else 0 for r in rows]
        ci = bootstrap_ci(ok)
        mc = exact_mcnemar(g4_ok, [bool(x) for x in ok]) if cid != 'G4' else dict(a_only=0, b_only=0, p_value=1.0)
        rec = sum(float(r['required_evidence_recall']) for r in rows) / len(rows)
        srcs = sum(len(r['evidence_ids']) for r in rows) / len(rows)
        toks = sum(int(r['prompt_tokens']) for r in rows) / len(rows)
        summary.append(dict(
            config_id=cid,
            n=len(rows),
            req_evidence_recall=round(rec, 4),
            mean_sources=round(srcs, 2),
            mean_prompt_tokens=round(toks, 1),
            llm_blind_strict_acc=round(ci['mean'], 4),
            acc_ci95_low=round(ci['low'], 4),
            acc_ci95_high=round(ci['high'], 4),
            llm_blind_partial_or_correct=round(sum(pc) / len(pc), 4),
            llm_blind_alr_q_share=round(sum(alr) / len(alr), 4),
            g4_vs_cfg_acc_wins=mc['a_only'],
            g4_vs_cfg_acc_losses=mc['b_only'],
            g4_vs_cfg_mcnemar_p=round(mc['p_value'], 4),
        ))
    with (out_dir / 'E6_summary_gemini35.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)

    for s in summary:
        print(
            f"{s['config_id']}: rec={s['req_evidence_recall']:.4f} srcs={s['mean_sources']:5.2f} "
            f"acc={s['llm_blind_strict_acc']:.4f} [{s['acc_ci95_low']:.4f},{s['acc_ci95_high']:.4f}] "
            f"P+C={s['llm_blind_partial_or_correct']:.4f} ALR={s['llm_blind_alr_q_share']:.4f} "
            f"G4_vs={s['g4_vs_cfg_acc_wins']}-{s['g4_vs_cfg_acc_losses']} (p={s['g4_vs_cfg_mcnemar_p']:.4f})",
            flush=True,
        )
    return summary


if __name__ == '__main__':
    run_e6_generation(workers=2)
