"""E6 answer-level generation on DENSO 50 using primary generator Qwen2.5-VL-7B-Instruct-AWQ (vLLM).

Reads exact live-reranker evidence lists from runs/E6/E6_protocol_log.jsonl,
deduplicates identical (question_id, evidence_ids) prompts across G0-G4 (temp=0),
calls VLLM_BASE_URL with strict answer_schema(evidence_ids), saves resume-safe
E6_qwen7b_cache.jsonl and 20-field E6_answers_qwen7b.jsonl.
"""
import concurrent.futures as cf
import json
import os
from pathlib import Path
import time

import requests

from ..ablation_adapters import messages
from ..exp_protocol import EVAL_DIR, get_git_commit, make_log_record, validate_log_record
from .pilot_run import Frozen, answer_schema


def _load_env():
    env_path = EVAL_DIR.parent / '.env'
    if env_path.exists():
        for line in env_path.read_text(encoding='utf-8').splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def _call_qwen(base_url, model_id, chat, evidence_ids, max_tokens=2048):
    headers = {'Content-Type': 'application/json', 'ngrok-skip-browser-warning': '1'}
    body = dict(
        model=model_id,
        messages=chat,
        temperature=0.0,
        max_tokens=max_tokens,
        seed=0,
        response_format=answer_schema(evidence_ids),
    )
    for attempt in range(4):
        t0 = time.perf_counter()
        try:
            resp = requests.post(
                f'{base_url.rstrip("/")}/chat/completions',
                headers=headers,
                json=body,
                timeout=300,
            )
            if resp.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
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
            if attempt == 3:
                return dict(ok=False, error=f'{type(exc).__name__}: {str(exc)[:200]}',
                            raw=None, prompt_tokens=0, output_tokens=0, latency_ms=0.0, finish_reason='error')
            time.sleep(2 ** attempt)
    return dict(ok=False, error='ExhaustedRetries', raw=None, prompt_tokens=0, output_tokens=0, latency_ms=0.0, finish_reason='error')


def run_e6_qwen(out_dir=None, workers=4):
    _load_env()
    base_url = os.environ['VLLM_BASE_URL']
    model_id = os.environ.get('QWEN_MODEL_ID', 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ')

    out_dir = Path(out_dir or (EVAL_DIR / 'runs' / 'E6'))
    fz = Frozen(EVAL_DIR / 'frozen_20261030')
    q_by_id = {q['question_id']: q for q in fz.questions}
    proto_rows = [json.loads(l) for l in (out_dir / 'E6_protocol_log.jsonl').open(encoding='utf-8') if l.strip()]

    cache_path = out_dir / 'E6_qwen7b_cache.jsonl'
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

    print(f'E6 Qwen 7B generation: {len(unique_tasks)} remaining unique prompts ({len(cache)} cached)', flush=True)

    def _work(task):
        qid, ev_ids = task
        q = q_by_id[qid]
        chat = messages(q['question'], [fz.nodes[i] for i in ev_ids], 'E')
        res = _call_qwen(base_url, model_id, chat, ev_ids)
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
                if idx % 20 == 0 or idx == len(unique_tasks):
                    print(f'  qwen generated {idx}/{len(unique_tasks)} (ok={rec.get("ok")})', flush=True)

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
            model_id=model_id,
            model_revision='vllm-temp0',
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

    with (out_dir / 'E6_answers_qwen7b.jsonl').open('w', encoding='utf-8') as f:
        for r in full_rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    ok_cnt = sum(1 for r in full_rows if r['error_type'] is None)
    print(f'E6 Qwen 7B complete: {ok_cnt}/{len(full_rows)} rows ok', flush=True)


if __name__ == '__main__':
    run_e6_qwen()
