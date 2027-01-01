"""E5 TEST split (40 questions) with a Gemini generator, specified configuration (2026-12-11):
- gold mode: all four formats get the gold region (as e5_run_test_qwen.py);
- retrieved mode: E5-D = Full Pods (production render, all retrieved sources + graph links), E5-A/B/C = seeds only
  (same as e5_retrieved_rerun_qwen.py).
Same system prompt as the Qwen test run; Gemini with _simplified_answer_schema (as E5T2 Gemini runs).
Grader: gemini-3.5-flash-lite with the E5 grade prompt (independent Claude grading is a separate step).
Output: runs/E5/test_gemini_<model>/{raw.jsonl, blind_grades.json, summary.json}.

  cd MultiModelAndExtract && DB_HOST=127.0.0.1 DB_PORT=55443 NEO4J_URI=bolt://127.0.0.1:7698 \
  GEMINI_API_KEY=<paid> GEMINI_API_KEYS=<paid> python -X utf8 -u ../paper_journal/probes/e5_test_gemini.py gemini-3.5-flash-lite
"""
import concurrent.futures as cf
import csv
import json
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5_run_test_qwen  # noqa: F401  (Django setup)
from evaluation.exp_protocol import EVAL_DIR, exact_mcnemar
from evaluation.runners.e5_unseen_tables import build_e5_prompt
from evaluation.runners.e6_generate_gemini import _call_gemini, _simplified_answer_schema
from extraction.models import RetrievalSnapshot
from extraction.services.document_graph_service import read_context_graph
from question_answering.services.knowledge_answer_service import answer_source_pods, bind_graph_context, render_source_pods

MODEL = sys.argv[1]
E5 = EVAL_DIR/'runs'/'E5'
OUT = E5/(f'test_gemini_{MODEL}' + os.environ.get('E5_OUT_SUFFIX', ''))   # _ocrfix: 2026-12-13 rerun
OUT.mkdir(exist_ok=True)
CFG = ('E5-A', 'E5-B', 'E5-C', 'E5-D')
SYSTEM = ('Answer every supported part of the question directly and concisely in English, using only the supplied evidence. '
          'Keep subject, attribute, value, unit, and condition together. Cite evidence IDs. '
          'State when evidence is insufficient. Return JSON with answer and claims; '
          'each claim has subject, attribute, value, condition and evidence_ids.')   # = e5_run_test_qwen.py
snaps = {}


def snap(v):
    if v not in snaps:
        snaps[v] = RetrievalSnapshot.objects.select_related('run').get(version_id=v)
    return snaps[v]


def full_pods(question, items):
    sources = [i['production_source'] for i in items]
    contexts = [read_context_graph(snap(v).run, snap(v).tree, [s for s in sources if s['version_id'] == v])
                for v in sorted({s['version_id'] for s in sources})]
    pods = answer_source_pods(sources, bind_graph_context(contexts, sources, query=question))
    return render_source_pods(pods), len(pods['source_links'])


qs = [r for r in csv.DictReader((E5/'E5_questions.csv').open(encoding='utf-8-sig')) if r['split'] == 'test']
gold = {r['question_id']: r for r in map(json.loads, (E5/os.environ.get('E5_GOLD_FILE', 'E5_gold_evidence.jsonl')).open(encoding='utf-8'))}
raw_path = OUT/'raw.jsonl'
done = {(r['evidence_mode'], r['config_id'], r['question_id']): r
        for r in (map(json.loads, raw_path.open(encoding='utf-8')) if raw_path.exists() else []) if r['ok']}
tasks = []
for q in qs:
    g = gold[q['question_id']]
    for mode in ('gold', 'retrieved'):
        for mid in CFG:
            if (mode, mid, q['question_id']) in done:
                continue
            links = None
            if mode == 'gold':
                use = g['gold_evidence']
                chat = build_e5_prompt(q['question'], use, mid)
            else:
                items = g['retrieved_evidence']
                use = items if mid == 'E5-D' else [i for i in items if (i.get('production_source') or {}).get('expansion_reason') == 'query_match']
                chat = build_e5_prompt(q['question'], use, mid)
                if mid == 'E5-D':
                    body, links = full_pods(q['question'], items)
                    chat[-1]['content'] = chat[-1]['content'].split('EVIDENCE', 1)[0] + 'EVIDENCE\n' + body
            chat[0]['content'] = SYSTEM
            tasks.append((q, mode, mid, chat, [x['evidence_id'] for x in use], links))
print(f'{MODEL}: {len(tasks)} calls ({len(done)} done)', flush=True)


def one(t):
    q, mode, mid, chat, ev_ids, links = t
    res = _call_gemini(os.environ['GEMINI_API_KEY'], chat, response_format=_simplified_answer_schema(), model=MODEL)
    try:
        parsed = json.loads(res.get('raw') or '')
    except Exception:
        parsed = {}
    return dict(question_id=q['question_id'], evidence_mode=mode, config_id=mid, ok=bool(res.get('ok')), error=res.get('error'),
                model_id=MODEL, evidence_ids=ev_ids, links=links, final_answer=parsed.get('answer', res.get('raw') or ''),
                raw_answer=res.get('raw'), prompt_tokens=res.get('prompt_tokens'))


with cf.ThreadPoolExecutor(8) as pool, raw_path.open('a', encoding='utf-8') as f:
    for n, r in enumerate(pool.map(one, tasks), 1):
        f.write(json.dumps(r, ensure_ascii=False)+'\n'); f.flush()
        if r['ok']:
            done[(r['evidence_mode'], r['config_id'], r['question_id'])] = r
        if n % 40 == 0:
            print(f'  {n}/{len(tasks)}', flush=True)
print('generated ok', len(done), '/', len(qs)*8, flush=True)

# grading: flash-lite, E5 grade prompt/schema (= e5_run_test_qwen.py)
qb = {q['question_id']: q for q in qs}
schema = {'type': 'json_schema', 'json_schema': {'name': 'e5_grade', 'strict': True, 'schema': {
    'type': 'object', 'additionalProperties': False, 'required': ['label', 'leaked_claims', 'rationale'],
    'properties': {'label': {'type': 'string', 'enum': ['correct', 'partial', 'wrong', 'no_answer']},
                   'leaked_claims': {'type': 'integer'}, 'rationale': {'type': 'string'}}}}}
gc_path = OUT/'blind_grades.json'
gc = json.loads(gc_path.read_text(encoding='utf-8')) if gc_path.exists() else {}


def akey(r):
    return f"{r['question_id']}||{(r['final_answer'] or '').strip()}"


def grade(ak):
    qid, ans = ak.split('||', 1)
    q = qb[qid]
    prompt = ('Grade candidate answer strictly against the gold answer and structured tuple.\n'
              'Labels: correct (exact match of subject/attribute/value/unit/condition), partial (missing part/condition), '
              'wrong (wrong value or wrong subject/model), no_answer (refusal/empty).\n'
              'Count leaked_claims (claims attaching a value to the wrong subject/model/axis/condition).\n\n'
              f'Question: {q["question"]}\n'
              f'Gold answer: {q["reference_answer"]}\n'
              f'Gold tuple: subject={q["subject"]}, attribute={q["attribute"]}, value={q["value"]} {q["unit"]}, condition={q["condition"]}\n'
              f'Candidate answer: {ans}\n')
    res = _call_gemini(os.environ['GEMINI_API_KEY'], [dict(role='system', content='Strict blind technical QA grader. Return JSON only.'),
                                                      dict(role='user', content=prompt)],
                       response_format=schema, max_tokens=250, model='gemini-3.5-flash-lite')
    try:
        return ak, json.loads(res['raw'])
    except Exception:
        return ak, None


todo = sorted({akey(r) for r in done.values() if (r['final_answer'] or '').strip()} - set(gc))
random.Random(20261127).shuffle(todo)
print(f'grading {len(todo)} answers', flush=True)
with cf.ThreadPoolExecutor(8) as pool:
    for k, v in pool.map(grade, todo):
        if v:
            gc[k] = v
gc_path.write_text(json.dumps(gc, ensure_ascii=False, indent=1), encoding='utf-8')
ids = [q['question_id'] for q in qs]
res = dict(model=MODEL, n=len(ids))
for mode in ('gold', 'retrieved'):
    ok = {m: [((gc.get(akey(done[(mode, m, i)])) or {}).get('label') == 'correct') if (mode, m, i) in done else False for i in ids] for m in CFG}
    res[mode] = dict(acc={m: round(sum(ok[m])/len(ids), 4) for m in CFG},
                     tokens={m: round(sum(done[(mode, m, i)]['prompt_tokens'] or 0 for i in ids if (mode, m, i) in done)/len(ids), 1) for m in CFG})
    for b in ('E5-A', 'E5-B', 'E5-C'):
        mc = exact_mcnemar(ok['E5-D'], ok[b])
        res[mode][f'D vs {b}'] = dict(D_only=mc['a_only'], base_only=mc['b_only'], p=round(mc['p_value'], 4))
(OUT/'summary.json').write_text(json.dumps(res, indent=2), encoding='utf-8')
print(json.dumps(res, indent=2), flush=True)
