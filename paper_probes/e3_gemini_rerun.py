"""Rerun E3 Gemini arm (F = Pods, B = flat chunks) with a stronger generator, same evidence/prompt/schema as E3_gemini35.

The original E3_gemini35 generator script is not in the repo; this rebuilds it from e3_flat_baseline (same evidence,
same `messages` prompt) and e6_generate_gemini (same simplified JSON schema, OpenAI-compatible endpoint).
Grading: blind, shuffled, E6/R3 grader prompt, grader gemini-4-neon (E3 Gemini was graded by a Neon subagent).
Resumable: rerun to retry failed generations / grades.

  cd MultiModelAndExtract && GEMINI_GEN_MODEL=gemini-3.5-flash python -X utf8 ../paper_journal/probes/e3_gemini_rerun.py
"""
import concurrent.futures as cf
import json
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e3_flat_baseline as e3
from evaluation.runners import e6_generate_gemini as g
from evaluation.ablation_adapters import messages
from evaluation.exp_protocol import exact_mcnemar
from evaluation.runners.pilot_run import Frozen

GRADER = os.environ.get('E3_GRADER_MODEL', 'gemini-4-neon')
OUT = e3.EVAL/'runs'/f'E3_{g.GEN_MODEL}'


def generate(frozen, workers):
    qs = {q['question_id']: q for q in frozen.questions}
    chunks = {c['id']: c for c in e3.jsonl(e3.OUT/'chunks.jsonl')}
    full = e3.full_system_evidence(frozen)
    path = OUT/'answers.jsonl'
    done = {(r['question_id'], r['arm']): r for r in (e3.jsonl(path) if path.exists() else [])
            if r['status'] == 'completed_pending_review'}
    work = [(row, arm) for row in e3.jsonl(e3.OUT/'evidence.jsonl') for arm in ('F', 'B')
            if (row['question_id'], arm) not in done]
    print(f'generate {len(work)} ({len(done)} done) with {g.GEN_MODEL}', flush=True)

    def one(task):
        row, arm = task
        items, variant = e3.arm_items(frozen, row, arm, chunks, full)
        ids = [i['evidence_id'] for i in items]
        res = g._call_gemini(os.environ['GEMINI_API_KEY'], messages(qs[row['question_id']]['question'], items, variant),
                             response_format=g._simplified_answer_schema(), model=g.GEN_MODEL)
        try:
            parsed = json.loads(res.get('raw') or '')
        except Exception:
            parsed = None
        ok = res.get('ok') and isinstance(parsed, dict)
        return dict(experiment=OUT.name, question_id=row['question_id'], arm=arm, variant=variant, model=g.GEN_MODEL,
                    evidence_ids=ids, selected_evidence_ids=ids, budget_tokens=row['budget_tokens'],
                    status='completed_pending_review' if ok else 'failed', error=None if ok else (res.get('error') or 'unparsable_json'),
                    generation_http_ms=res.get('latency_ms'), input_tokens=res.get('prompt_tokens'),
                    output_tokens=res.get('output_tokens'), finish_reason=res.get('finish_reason'), output=res.get('raw'),
                    parsed_output=parsed if ok else None,
                    cited_evidence_ids=[e for c in ((parsed or {}).get('claims') or []) for e in (c.get('evidence_ids') or [])])

    with cf.ThreadPoolExecutor(workers) as pool, path.open('a', encoding='utf-8') as f:
        for rec in pool.map(one, work):
            f.write(json.dumps(rec, ensure_ascii=False)+'\n'); f.flush()
            if rec['status'] == 'completed_pending_review':
                done[(rec['question_id'], rec['arm'])] = rec
            print(rec['question_id'], rec['arm'], rec['status'], rec['error'] or '', flush=True)
    return done


def grade(frozen, answers, workers):
    qs = {q['question_id']: q for q in frozen.questions}
    path = OUT/'blind_grades.json'
    cache = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    todo = sorted({f"{q}||{a['parsed_output'].get('answer', '').strip()}" for (q, _), a in answers.items()} - set(cache))
    random.Random(20261211).shuffle(todo)   # arm hidden from the grader
    print(f'grade {len(todo)} ({len(cache)} cached) with {GRADER}', flush=True)
    if todo and not g._call_gemini(os.environ['GEMINI_API_KEY'], [dict(role='user', content='OK')], max_tokens=5, model=GRADER)['ok']:
        print(f'{GRADER} unavailable (quota) on every key: grading left pending, rerun later', flush=True)
        return cache

    def one(ak):
        qid, ans = ak.split('||', 1)
        q = qs[qid]
        prompt = (   # the E6/R3 grader prompt, unchanged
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
            f'Candidate answer: {ans}\n')
        schema = dict(type='json_schema', json_schema=dict(name='blind_grade', strict=True, schema=dict(
            type='object', additionalProperties=False, required=['label', 'leaked_claims', 'rationale'],
            properties=dict(label=dict(type='string', enum=['correct', 'partial', 'wrong', 'no_answer']),
                            leaked_claims=dict(type='integer'), rationale=dict(type='string')))))
        res = g._call_gemini(os.environ['GEMINI_API_KEY'],
                             [dict(role='system', content='You are a strict blind technical QA grader. Return JSON only.'),
                              dict(role='user', content=prompt)], response_format=schema, max_tokens=300, model=GRADER)
        try:
            return ak, json.loads(res['raw'])
        except Exception:
            return ak, None

    with cf.ThreadPoolExecutor(workers) as pool:
        for i, (ak, v) in enumerate(pool.map(one, todo), 1):
            if v:
                cache[ak] = v
            if i % 10 == 0 or i == len(todo):
                path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding='utf-8')
                print(f'  graded {i}/{len(todo)}', flush=True)
    return cache


def summarize(frozen, answers, grades):
    qids = [q['question_id'] for q in frozen.questions]
    label = {(q, arm): (grades.get(f"{q}||{answers[(q, arm)]['parsed_output'].get('answer', '').strip()}") or {}).get('label')
             if (q, arm) in answers else None for q in qids for arm in 'FB'}
    missing = [k for k, v in label.items() if v is None]
    f_ok, b_ok = [label[(q, 'F')] == 'correct' for q in qids], [label[(q, 'B')] == 'correct' for q in qids]
    mc = exact_mcnemar(f_ok, b_ok)
    s = dict(generator=g.GEN_MODEL, grader=GRADER, n=len(qids), F_strict=sum(f_ok)/len(qids), B_strict=sum(b_ok)/len(qids),
             F_only=mc['a_only'], B_only=mc['b_only'], p=round(mc['p_value'], 4), ungraded_or_failed=missing)
    (OUT/'summary.json').write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(s, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    g._load_env()
    assert not g.GEN_MODEL.endswith('-lite'), 'set GEMINI_GEN_MODEL to the stronger generator'
    OUT.mkdir(exist_ok=True)
    fz = Frozen(e3.FROZEN)
    ans = generate(fz, workers=3)
    summarize(fz, ans, grade(fz, ans, workers=2))
