"""E5-T2 run on the frozen set: E5-A/B/C/D x gold/retrieved, same prompt, generator call and blind grader as the
E5 test run (e5_run_test_qwen.py), then the pre-registered analysis (PROTOCOL.md): D vs C and D vs B, gold mode,
exact McNemar + Holm over these 2; per stratum and without the extraction-failed subgroup as secondary.

  python -m evaluation.runners.e5t2_run qwen   [--modes gold retrieved]
  python -m evaluation.runners.e5t2_run gemini [--modes gold]
"""
import argparse
import concurrent.futures as cf
import csv
import hashlib
import json
import os
import random
from pathlib import Path

from evaluation.runners import e5_run_test_qwen as t  # loads .env + Django exactly as the E5 test run
from evaluation.exp_protocol import count_chat_tokens, exact_mcnemar, get_git_commit, make_log_record, validate_log_record
from evaluation.metrics import evidence_metrics
from evaluation.runners.e5_unseen_tables import E5_METHODS, build_e5_prompt, report_e5
from evaluation.runners.e6_generate_gemini import GEN_MODEL as GEMINI_MODEL, _call_gemini, _simplified_answer_schema
from evaluation.runners.e6_generate_qwen import _call_qwen

T2 = t.EVAL_DIR / 'runs' / 'E5T2'
FROZEN = T2 / 'frozen_20261128'
SYSTEM = ('Answer every supported part of the question directly and concisely in English, using only the supplied evidence. '
          'Keep subject, attribute, value, unit, and condition together. Cite evidence IDs. '
          'State when evidence is insufficient. Return JSON with answer and claims; '
          'each claim has subject, attribute, value, condition and evidence_ids.')
# PROTOCOL: pipeline extraction failures (gold region right, pipeline output lacks the answer)
EXTRACTION_FAILED = {'T2D_008', 'T2D_009', 'T2D_022', 'T2D_040', 'T2D_041', 'T2D_043', 'T2D_044', 'T2D_045',
                     'T2D_104', 'T2D_105', 'T2D_110', 'T2D_111'}
GRADE_SCHEMA = {'type': 'json_schema', 'json_schema': {'name': 'e5_grade', 'strict': True, 'schema': {
    'type': 'object', 'additionalProperties': False, 'required': ['label', 'leaked_claims', 'rationale'],
    'properties': {'label': {'type': 'string', 'enum': ['correct', 'partial', 'wrong', 'no_answer']},
                   'leaked_claims': {'type': 'integer'}, 'rationale': {'type': 'string'}}}}}


def _check_freeze():
    for line in (FROZEN / 'SHA256SUMS').read_text().splitlines():
        h, name = line.split(' *')
        assert hashlib.sha256((FROZEN / name).read_bytes()).hexdigest() == h, f'frozen file changed: {name}'


def _meta(q):
    draft, stratum = q['notes'].split(';')[0].strip(), q['notes'].split('stratum=')[1].split(';')[0]
    return draft, stratum


def generate(gen, modes, out):
    qs = list(csv.DictReader((FROZEN / 'E5_questions.csv').open(encoding='utf-8-sig')))
    gold = {r['question_id']: r for r in map(json.loads, (FROZEN / 'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
    raw_path = out / 'raw_generations.jsonl'
    done = {}
    if raw_path.exists():
        for rec in map(json.loads, raw_path.open(encoding='utf-8')):
            if rec.get('error_type') is None:
                done[(rec['question_id'], rec['config_id'], rec['evidence_mode'])] = rec
    model = os.environ.get('QWEN_MODEL_ID', 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ') if gen == 'qwen' else GEMINI_MODEL
    git, corpus = get_git_commit(), hashlib.sha256((FROZEN / 'E5_gold_evidence.jsonl').read_bytes()).hexdigest()[:12]
    tasks = [(q, m, mid) for q in qs for m in modes for mid, _, _ in E5_METHODS if (q['question_id'], mid, m) not in done]
    print(f'{gen}: {len(tasks)} calls ({len(done)} cached)', flush=True)

    def one(task):
        q, mode, mid = task
        ev = gold[q['question_id']]
        items = ev['gold_evidence'] if mode == 'gold' else ev['retrieved_evidence']
        ids, req = [x['evidence_id'] for x in items], ev['required_evidence_ids']
        chat = build_e5_prompt(q['question'], items, mid)
        chat[0]['content'] = SYSTEM
        res = (_call_qwen(os.environ['VLLM_BASE_URL'], model, chat, ids) if gen == 'qwen'
               else _call_gemini(os.environ['GEMINI_API_KEY'], chat, response_format=_simplified_answer_schema(), model=model))
        try:
            parsed = json.loads(res.get('raw') or '')
        except Exception:
            parsed = {}
        rec = validate_log_record(make_log_record(
            experiment_id='E5T2', config_id=mid, question_id=q['question_id'], document_id=q['document_id'],
            corpus_snapshot=corpus, graph_snapshot=ev.get('graph_snapshot', 'none'), git_commit=git, model_id=model,
            model_revision=f'{gen}-temp0-e5t2', seed=0, evidence_ids=ids,
            prompt_tokens=res.get('prompt_tokens') or count_chat_tokens(chat), output_tokens=res.get('output_tokens') or 0,
            raw_answer=res.get('raw'), final_answer=parsed.get('answer', res.get('raw') or ''),
            citations=sorted({e for c in (parsed.get('claims') or []) for e in (c.get('evidence_ids') or [])}),
            latency_ms=res.get('latency_ms') or 0.0, gold_answer=q['reference_answer'], grade=None,
            error_type=None if res.get('ok') else (res.get('error') or 'generation_failed'), evidence_mode=mode,
            split='test', question=q['question'], required_evidence_ids=req,
            required_evidence_recall=evidence_metrics(ids, req, req, max(1, len(ids)))['required_evidence_recall'],
            has_merged_cells=q['has_merged_cells'] == 'true', has_multi_level_headers=q['has_multi_level_headers'] == 'true',
            has_footnotes=q['has_footnotes'] == 'true', gold_review_status=q.get('adjudication_status')))
        rec['draft_id'], rec['stratum'] = _meta(q)
        rec['extraction_failed'] = rec['draft_id'] in EXTRACTION_FAILED
        return rec

    with cf.ThreadPoolExecutor(max_workers=int(os.environ.get('E5T2_WORKERS', 4))) as pool, raw_path.open('a', encoding='utf-8') as f:
        for i, rec in enumerate(pool.map(one, tasks), 1):
            f.write(json.dumps(rec, ensure_ascii=False) + '\n'); f.flush()
            done[(rec['question_id'], rec['config_id'], rec['evidence_mode'])] = rec
            if i % 20 == 0 or i == len(tasks):
                print(f'  {i}/{len(tasks)} ok={rec["error_type"] is None}', flush=True)
    return qs, [done[k] for k in sorted(done) if k[2] in modes]


def grade(qs, rows, out):
    """Blind auxiliary grade, prompt identical to the E5 test run; final grades come from the two-human E7 pass."""
    q_by = {q['question_id']: q for q in qs}
    path = out / 'blind_grades.json'
    gc = {k: v for k, v in (json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}).items()
          if v.get('rationale') != 'parse_error'}
    uniq = sorted({(r['question_id'], (r.get('final_answer') or '').strip()) for r in rows if (r.get('final_answer') or '').strip()})
    uniq = [(f'{qid}||{a}', qid, a) for qid, a in uniq if f'{qid}||{a}' not in gc]
    random.Random(20261127).shuffle(uniq)
    print(f'grading {len(uniq)} unique answers ({len(gc)} cached)', flush=True)

    def g(item):
        ak, qid, ans = item
        q = q_by[qid]
        prompt = (
            'Grade candidate answer strictly against the gold answer and structured tuple.\n'
            'Labels: correct (exact match of subject/attribute/value/unit/condition), partial (missing part/condition), '
            'wrong (wrong value or wrong subject/model), no_answer (refusal/empty).\n'
            'Count leaked_claims (claims attaching a value to the wrong subject/model/axis/condition).\n\n'
            f'Question: {q["question"]}\n'
            f'Gold answer: {q["reference_answer"]}\n'
            f'Gold tuple: subject={q["subject"]}, attribute={q["attribute"]}, value={q["value"]} {q["unit"]}, condition={q["condition"]}\n'
            f'Candidate answer: {ans}\n')
        res = _call_gemini(os.environ['GEMINI_API_KEY'], [dict(role='system', content='Strict blind technical QA grader. Return JSON only.'),
                                                          dict(role='user', content=prompt)], response_format=GRADE_SCHEMA, max_tokens=250)
        try:
            return ak, json.loads(res['raw'])
        except Exception:
            return ak, None

    with cf.ThreadPoolExecutor(max_workers=2) as pool:
        for i, (ak, v) in enumerate(pool.map(g, uniq), 1):
            if v:
                gc[ak] = v
            if i % 20 == 0 or i == len(uniq):
                path.write_text(json.dumps(gc, ensure_ascii=False, indent=2), encoding='utf-8')
                print(f'  graded {i}/{len(uniq)}', flush=True)
    for r in rows:
        v = gc.get(f"{r['question_id']}||{(r.get('final_answer') or '').strip()}") or dict(label='no_answer', leaked_claims=0, rationale='empty_or_ungraded')
        r.update(grade=v['label'], leaked_claims=int(v.get('leaked_claims') or 0), grade_rationale=v.get('rationale', ''),
                 grade_source='auxiliary_llm_blind_gemini35_pending_2human_review')
    return rows


def analyse(rows, out):
    by = {(r['evidence_mode'], r['config_id'], r['question_id']): r for r in rows}
    subsets = {'all': lambda r: True, 'no_extraction_failed': lambda r: not r['extraction_failed'],
               **{f'stratum={s}': (lambda s: lambda r: r['stratum'] == s)(s) for s in ('MLH', 'FN', 'MC', 'heading_scope')}}
    res = []
    for mode in sorted({r['evidence_mode'] for r in rows}):
        for name, keep in subsets.items():
            qids = sorted({r['question_id'] for r in rows if r['evidence_mode'] == mode and keep(r)})
            acc = {mid: sum(by.get((mode, mid, q), {}).get('grade') == 'correct' for q in qids) for mid, _, _ in E5_METHODS}
            for base in ('E5-C', 'E5-B', 'E5-A'):
                mc = exact_mcnemar([by.get((mode, 'E5-D', q), {}).get('grade') == 'correct' for q in qids],
                                   [by.get((mode, base, q), {}).get('grade') == 'correct' for q in qids])
                res.append(dict(mode=mode, subset=name, n=len(qids), comparison=f'E5-D vs {base}', d_correct=acc['E5-D'],
                                base_correct=acc[base], d_only=mc['a_only'], base_only=mc['b_only'], p=round(mc['p_value'], 4),
                                primary=mode == 'gold' and name == 'all' and base in ('E5-C', 'E5-B')))
    prim = sorted((r for r in res if r['primary']), key=lambda r: r['p'])  # Holm over the 2 pre-registered tests
    for i, r in enumerate(prim):
        r['p_holm'] = round(min(1.0, max(x['p'] * (len(prim) - j) for j, x in enumerate(prim[:i + 1]))), 4)
    with (out / 'E5T2_tests.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(list(res[0]) + ['p_holm'])))
        w.writeheader(); w.writerows(res)
    for r in res:
        if r['subset'] in ('all', 'no_extraction_failed'):
            print(r, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('gen', choices=('qwen', 'gemini'))
    ap.add_argument('--modes', nargs='+', default=['gold', 'retrieved'], choices=('gold', 'retrieved'))
    a = ap.parse_args()
    _check_freeze()
    out = T2 / (f'run_{a.gen}' if a.gen == 'qwen' or GEMINI_MODEL.endswith('-lite') else f'run_{GEMINI_MODEL}')
    out.mkdir(exist_ok=True)
    qs, rows = generate(a.gen, a.modes, out)
    rows = grade(qs, rows, out)
    with (out / 'E5_raw_results.jsonl').open('w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    report_e5(out)
    analyse(rows, out)


if __name__ == '__main__':
    main()
