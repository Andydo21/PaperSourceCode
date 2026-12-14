"""R3: adaptive scope-aware expansion (G4) inside the end-to-end pipeline, against the two E3 arms.

  F  HEP with the current expansion: the production main flow's sources (typed one-hop gates), as Pods (E3 arm F).
  B  flat-chunk RAG at the same evidence budget (E3 arm B).
  G  HEP with G4: the same production seeds (sources with expansion_reason query_match), expanded by G4 instead of the
     typed gates, under F's evidence-token budget for that question, serialized as Pods.
Same 50 frozen questions, same generator (Qwen2.5-VL-7B-AWQ, temperature 0), same prompt and answer schema as E3.
F and B answers are the E3 ones; only G is generated here. All three arms are graded in one shuffled blind pass by the
E6 Gemini grader prompt, so the arms share one grader.

  python -X utf8 -m evaluation.runners.r3_g4_end_to_end build [--live-reranker]   # evidence, recall, tokens, expansion ms
  python -X utf8 -m evaluation.runners.r3_g4_end_to_end generate                  # needs VLLM_BASE_URL (Kaggle gateway)
  python -X utf8 -m evaluation.runners.r3_g4_end_to_end grade                     # needs GEMINI_API_KEY
  python -X utf8 -m evaluation.runners.r3_g4_end_to_end score
"""
import argparse
import concurrent.futures as cf
import json
import random
import statistics
import time

from ..ablation_adapters import messages
from ..exp_protocol import bootstrap_ci, exact_mcnemar
from .e3_flat_baseline import EVAL, FROZEN, OUT as E3_OUT, full_system_evidence, jsonl, n_tokens, write_csv, write_jsonl
from .e6_adaptive_graph import AdaptiveGraphIndex, _live_rerank_scores, expand_e6
from .pilot_run import CONFIG, Frozen, count_tokens, generate

OUT = EVAL/'runs'/'R3'
ARMS = ('F', 'B', 'G')


def evidence_tokens(question, items):
    """The E3 budget measure: tokens of the evidence messages, system prompt excluded."""
    return n_tokens('\n\n'.join(m['content'] for m in messages(question, items, 'E')[1:]))


def mainflow():
    last = {}
    for row in jsonl(EVAL/'mainflow_20261030'/'answers_images_off.jsonl'):
        last[row['question_id']] = row
    return last


def build(args):
    fz = Frozen(FROZEN)
    graphs = {g['version_id']: AdaptiveGraphIndex(g) for g in json.loads((fz.path/'graphs.json').read_text(encoding='utf-8'))}
    by_key = {(str(n['version']), n['production_source']['chunk_id']): eid
              for eid, n in fz.nodes.items() if n.get('production_source')}
    flows, full = mainflow(), full_system_evidence(fz)
    e3 = {r['question_id']: r for r in jsonl(E3_OUT/'evidence.jsonl')}
    rows = []
    for q in fz.questions:
        qid, question = q['question_id'], q['question']
        budget = e3[qid]['budget_tokens']
        seed_sources = [s for s in flows[qid]['sources'] if s['expansion_reason'] == 'query_match']
        seeds = [by_key[k] for k in ((str(s['version_id']), s['chunk_id']) for s in seed_sources) if k in by_key]
        seeds = list(dict.fromkeys(s for s in seeds if fz.nodes[s]['version'] in graphs))
        # Seeds outside the frozen graphs (distractor regions) go in as F sent them, without expansion.
        extra = [n for n in full[qid] if n['evidence_id'] not in fz.nodes]
        extra = [n for n in extra if any(s['chunk_id'] == n['evidence_id'].split(':', 2)[-1] for s in seed_sources)]
        # shortcut: the extra seeds' tokens are taken off G4's budget separately; joint counting differs by a few tokens.
        reserve = evidence_tokens(question, extra) if extra else 0
        t0 = time.perf_counter()
        selected, trace = expand_e6(
            fz, graphs, seeds, 'G4', question, fz.retrieval['questions'][qid]['ranked'],
            g4_config=dict(budget_tokens=budget-reserve),
            token_counter=lambda chat: n_tokens('\n\n'.join(m['content'] for m in chat[1:])),
            reranker_fn=_live_rerank_scores if args.live_reranker else None,
        )
        expansion_ms = round((time.perf_counter()-t0)*1000, 1)
        items = [fz.nodes[i] for i in selected]+extra
        gold = set(fz.as_gold(q['gold_evidence_ids']))
        row = dict(question_id=qid, budget_tokens=budget, seeds=len(seeds)+len(extra),
                   evidence_ids=[i['evidence_id'] for i in items], sources=len(items),
                   evidence_tokens=evidence_tokens(question, items), expansion_ms=expansion_ms,
                   required_evidence_recall=len(gold & set(fz.as_gold([i['evidence_id'] for i in items])))/len(gold),
                   admitted={k: sum(1 for t in trace if t['accepted'] and t['edge'] == k)
                             for k in sorted({t['edge'] for t in trace if t['accepted']})})
        assert row['evidence_tokens'] <= budget+16, (qid, row['evidence_tokens'], budget)
        rows.append(row)
        print(qid, 'budget', budget, 'F', len(full[qid]), 'G', len(items), 'recall', round(row['required_evidence_recall'], 3))
    OUT.mkdir(parents=True, exist_ok=True)
    write_jsonl(OUT/'R3_evidence.jsonl', rows)
    (OUT/'manifest.json').write_text(json.dumps(dict(
        reranker='live_bge_reranker_v2_m3' if args.live_reranker else 'cached_retrieval_bge_reranker_v2_m3',
        budget='E3 F evidence tokens per question', seeds='mainflow answers_images_off query_match sources',
        generator=CONFIG['generator']['model'], grader='gemini-3.5-flash-lite, E6 blind prompt'), indent=1), encoding='utf-8')


def run_generation(args):
    from .common import Gateway
    fz = Frozen(FROZEN)
    questions = {q['question_id']: q for q in fz.questions}
    full = full_system_evidence(fz)
    extra = {n['evidence_id']: n for items in full.values() for n in items}
    gateway = Gateway(CONFIG['generator'])
    gateway.health()
    path = OUT/'answers.jsonl'
    done = {r['question_id'] for r in jsonl(path) if r.get('status') == 'completed_pending_review'} if path.exists() else set()
    work = []
    for row in jsonl(OUT/'R3_evidence.jsonl'):
        if row['question_id'] in done:
            continue
        items = [fz.nodes.get(i) or extra[i] for i in row['evidence_ids']]
        chat = messages(questions[row['question_id']]['question'], items, 'E')
        out = dict(experiment='R3', question_id=row['question_id'], arm='G', variant='E', prompt=chat,
                   evidence_ids=row['evidence_ids'], selected_evidence_ids=row['evidence_ids'],
                   budget_tokens=row['budget_tokens'], evidence_tokens=row['evidence_tokens'],
                   preflight_input_tokens=count_tokens(chat))
        work.append((chat, row['evidence_ids'], out))
    print('to generate', len(work))
    with cf.ThreadPoolExecutor(args.workers) as pool, path.open('a', encoding='utf-8') as handle:
        for result in pool.map(lambda w: generate(gateway, w[0], w[1], 0, w[2]), work):
            result.pop('prompt', None)
            result.get('request', {}).pop('messages', None)
            handle.write(json.dumps(result, ensure_ascii=False)+'\n')
            handle.flush()
            print(result['question_id'], result['status'])


def answers():
    """(question_id, arm) -> answer row, F and B from E3, G from R3."""
    out = {}
    for path in (E3_OUT/'answers.jsonl', OUT/'answers.jsonl'):
        for r in jsonl(path) if path.exists() else []:
            if r.get('status') == 'completed_pending_review':
                out[(r['question_id'], r['arm'])] = r
    return out


def answer_text(row):
    return ((row or {}).get('parsed_output') or {}).get('answer', '').strip()


def grade(args):
    import os
    from . import e6_generate_gemini as e6g
    e6g._load_env()
    import itertools, threading
    keys = [k.strip() for k in (os.environ.get('GEMINI_API_KEYS') or os.environ.get('GEMINI_API_KEY') or '').split(',') if k.strip()]
    if not keys:
        raise RuntimeError('GEMINI_API_KEYS / GEMINI_API_KEY not set')
    rotation, lock = itertools.cycle(keys), threading.Lock()
    questions = {q['question_id']: q for q in Frozen(FROZEN).questions}
    path = OUT/'R3_blind_grades.json'
    cache = {k: v for k, v in (json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}).items()
             if v.get('rationale') != 'parse_error'}
    todo = sorted({f'{qid}||{answer_text(r)}' for (qid, _), r in answers().items() if answer_text(r)} - set(cache))
    random.Random(20261206).shuffle(todo)   # arm order hidden from the grader
    schema = dict(type='json_schema', json_schema=dict(name='blind_grade', strict=True, schema=dict(
        type='object', additionalProperties=False, required=['label', 'leaked_claims', 'rationale'],
        properties=dict(label=dict(type='string', enum=['correct', 'partial', 'wrong', 'no_answer']),
                        leaked_claims=dict(type='integer'), rationale=dict(type='string')))))

    def one(ak):
        qid, ans = ak.split('||', 1)
        q = questions[qid]
        prompt = (   # the E6 grader prompt, unchanged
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
        with lock:
            key = next(rotation)   # spread requests over all keys to stay under each key's per-minute limit
        res = e6g._call_gemini(key, [dict(role='system', content='You are a strict blind technical QA grader. Return JSON only.'),
                                     dict(role='user', content=prompt)], response_format=schema, max_tokens=300)
        try:
            return ak, json.loads(res['raw'])
        except Exception:
            return ak, dict(label='no_answer', leaked_claims=0, rationale='parse_error')

    print('to grade', len(todo), 'cached', len(cache), 'keys', len(keys))
    with cf.ThreadPoolExecutor(args.workers) as pool:
        for n, (ak, verdict) in enumerate(pool.map(one, todo), 1):
            if verdict.get('rationale') != 'parse_error':
                cache[ak] = verdict
            if n % 10 == 0 or n == len(todo):
                path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding='utf-8')
                print('graded', n, '/', len(todo), 'ok', len(cache), flush=True)


def score(args):
    fz = Frozen(FROZEN)
    questions = [q['question_id'] for q in fz.questions]
    grades = json.loads((OUT/'R3_blind_grades.json').read_text(encoding='utf-8')) if (OUT/'R3_blind_grades.json').exists() else {}
    ans = answers()
    e3 = {(r['question_id'], r['arm']): r for r in __import__('csv').DictReader(open(E3_OUT/'E3_per_question.csv', encoding='utf-8-sig'))}
    g_ev = {r['question_id']: r for r in jsonl(OUT/'R3_evidence.jsonl')}
    flows = mainflow()
    per_q = []
    for qid in questions:
        for arm in ARMS:
            a = ans.get((qid, arm))
            # A failed generation (3 E3 F rows) counts as not correct, as in E3/E7.
            v = grades.get(f'{qid}||{answer_text(a)}') if a else (dict(label='generation_failed', leaked_claims=0) if grades else None)
            ids = (a or {}).get('evidence_ids') or []
            per_q.append(dict(
                question_id=qid, arm=arm,
                required_evidence_recall=g_ev[qid]['required_evidence_recall'] if arm == 'G' else float(e3[(qid, arm)]['required_evidence_recall']),
                sources=len(g_ev[qid]['evidence_ids']) if arm == 'G' else (len(ids) if a else None),
                evidence_tokens=g_ev[qid]['evidence_tokens'] if arm == 'G' else (a or {}).get('evidence_tokens'),
                prompt_tokens=(a or {}).get('input_tokens'),
                expansion_ms=g_ev[qid]['expansion_ms'] if arm == 'G' else
                    (flows[qid]['stage_timings_ms'].get('source_and_graph_expansion') if arm == 'F' else None),
                generation_ms=(a or {}).get('generation_http_ms'),
                label=(v or {}).get('label'), leaked=(v or {}).get('leaked_claims')))
    write_csv(OUT/'R3_per_question.csv', per_q)
    by = {arm: [r for r in per_q if r['arm'] == arm] for arm in ARMS}
    summary = []
    for arm in ARMS:
        rows = by[arm]
        graded = [r for r in rows if r['label']]
        ok = [r['label'] == 'correct' for r in graded]
        ci = bootstrap_ci(ok)
        out = dict(arm=arm, n=len(rows), n_graded=len(graded),
                   strict_acc=round(ci['mean'], 3) if graded else None,
                   ci95_low=round(ci['low'], 3) if graded else None, ci95_high=round(ci['high'], 3) if graded else None,
                   alr=round(statistics.mean((r['leaked'] or 0) > 0 for r in graded), 3) if graded else None)
        for key in ('required_evidence_recall', 'sources', 'evidence_tokens', 'prompt_tokens', 'expansion_ms', 'generation_ms'):
            vals = [float(r[key]) for r in rows if r[key] is not None]
            out[key] = round(statistics.mean(vals), 3) if vals else None
            out[key+'_median'] = round(statistics.median(vals), 3) if vals else None
        summary.append(out)
    for a, b in (('G', 'F'), ('G', 'B'), ('F', 'B')):
        pairs = [(x['label'] == 'correct', y['label'] == 'correct') for x, y in zip(by[a], by[b]) if x['label'] and y['label']]
        if pairs:
            t = exact_mcnemar([p[0] for p in pairs], [p[1] for p in pairs])
            summary.append(dict(arm=f'{a} vs {b}', n=len(pairs), n_graded=len(pairs),
                                strict_acc=f"{t['a_only']}/{t['b_only']}", ci95_low=None, ci95_high=None,
                                alr=f"p={t['p_value']:.4f}"))
        rec = [(x['required_evidence_recall'], y['required_evidence_recall']) for x, y in zip(by[a], by[b])]
        summary.append(dict(arm=f'{a} vs {b} recall', n=len(rec), n_graded=None,
                            strict_acc=f"{sum(x > y for x, y in rec)}/{sum(y > x for x, y in rec)}", alr=None))
    write_csv(OUT/'R3_summary.csv', summary)
    for row in summary:
        print(row)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('step', choices=('build', 'generate', 'grade', 'score'))
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--live-reranker', action='store_true')
    args = parser.parse_args()
    dict(build=build, generate=run_generation, grade=grade, score=score)[args.step](args)


if __name__ == '__main__':
    main()
