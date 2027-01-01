"""E5 TEST split, retrieved mode, rerun to match the spec (2026-12-11 correction, not tuning):
- E5-D = Full Hierarchical Evidence Pods: production answer_source_pods + render_source_pods over ALL retrieved sources
  (seeds + section_context + neo4j_source_relation), source links from the production graph (read_context_graph).
- E5-A/B/C = only the retrieval seeds (production_source.expansion_reason == 'query_match'); expansion is a Pods feature.
Same 40 test questions, frozen retrieved evidence, system prompt, Qwen settings (_call_qwen, temp 0) and grader
(gemini-3.5-flash-lite, same grade prompt/schema as e5_run_test_qwen.py). Answers identical to an old answer reuse its
cached grade. Old run: runs/E5/E5_test_raw_qwen7b.jsonl. Output: runs/E5/retrieved_rerun_20261211/.

  cd MultiModelAndExtract && DB_HOST=127.0.0.1 DB_PORT=55443 NEO4J_URI=bolt://127.0.0.1:7698 \
  GEMINI_API_KEY=<paid> GEMINI_API_KEYS=<paid> python -X utf8 -u ../paper_journal/probes/e5_retrieved_rerun_qwen.py
"""
import concurrent.futures as cf
import csv
import json
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5_run_test_qwen as base   # loads .env (setdefault) + Django
from evaluation.exp_protocol import EVAL_DIR, exact_mcnemar
from evaluation.runners.e5_unseen_tables import build_e5_prompt
from evaluation.runners.e6_generate_gemini import _call_gemini
from evaluation.runners.e6_generate_qwen import _call_qwen
from extraction.models import RetrievalSnapshot
from extraction.services.document_graph_service import read_context_graph
from question_answering.services.knowledge_answer_service import answer_source_pods, bind_graph_context, render_source_pods

E5 = EVAL_DIR/'runs'/'E5'
OUT = E5/('retrieved_rerun_20261211' + os.environ.get('E5_OUT_SUFFIX', ''))   # _ocrfix: 2026-12-13 rerun
OUT.mkdir(exist_ok=True)
URL, QWEN = os.environ['VLLM_BASE_URL'], os.environ.get('QWEN_MODEL_ID', 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ')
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


def seeds(items):
    return [i for i in items if (i.get('production_source') or {}).get('expansion_reason') == 'query_match']


qs = [r for r in csv.DictReader((E5/'E5_questions.csv').open(encoding='utf-8-sig')) if r['split'] == 'test']
gold = {r['question_id']: r for r in map(json.loads, (E5/os.environ.get('E5_GOLD_FILE', 'E5_gold_evidence.jsonl')).open(encoding='utf-8'))}
raw_path = OUT/'raw.jsonl'
done = {(r['config_id'], r['question_id']): r for r in (map(json.loads, raw_path.open(encoding='utf-8')) if raw_path.exists() else [])
        if r['ok']}

tasks = []
for q in qs:
    items = gold[q['question_id']]['retrieved_evidence']
    for mid in ('E5-A', 'E5-B', 'E5-C', 'E5-D'):
        if (mid, q['question_id']) in done:
            continue
        use = items if mid == 'E5-D' else seeds(items)
        chat = build_e5_prompt(q['question'], use, mid)
        chat[0]['content'] = SYSTEM
        links = None
        if mid == 'E5-D':
            body, links = full_pods(q['question'], items)
            chat[-1]['content'] = chat[-1]['content'].split('EVIDENCE', 1)[0] + 'EVIDENCE\n' + body
        tasks.append((q, mid, chat, [x['evidence_id'] for x in use], links))
print(f'Qwen: {len(tasks)} calls ({len(done)} done)', flush=True)


def one(task):
    q, mid, chat, ev_ids, links = task
    res = _call_qwen(URL, QWEN, chat, ev_ids)
    try:
        parsed = json.loads(res.get('raw') or '')
    except Exception:
        parsed = {}
    return dict(question_id=q['question_id'], config_id=mid, evidence_mode='retrieved', ok=bool(res.get('ok')),
                error=res.get('error'), model_id=QWEN, evidence_ids=ev_ids, links=links,
                final_answer=parsed.get('answer', res.get('raw') or ''), raw_answer=res.get('raw'),
                citations=sorted({e for c in (parsed.get('claims') or []) for e in (c.get('evidence_ids') or [])}),
                prompt_tokens=res.get('prompt_tokens'), output_tokens=res.get('output_tokens'), latency_ms=res.get('latency_ms'))


with cf.ThreadPoolExecutor(4) as pool, raw_path.open('a', encoding='utf-8') as f:
    for n, r in enumerate(pool.map(one, tasks), 1):
        f.write(json.dumps(r, ensure_ascii=False)+'\n'); f.flush()
        if r['ok']:
            done[(r['config_id'], r['question_id'])] = r
        if n % 20 == 0:
            print(f'  {n}/{len(tasks)}', flush=True)
print('generated ok', len(done), '/', len(qs)*4, flush=True)

# grading: same prompt/schema/model as e5_run_test_qwen.py; reuse old cache for identical answers
old_gc = json.loads((E5/'E5_test_blind_grades.json').read_text(encoding='utf-8'))
gc_path = OUT/'blind_grades.json'
gc = json.loads(gc_path.read_text(encoding='utf-8')) if gc_path.exists() else {}
qb = {q['question_id']: q for q in qs}
schema = {'type': 'json_schema', 'json_schema': {'name': 'e5_grade', 'strict': True, 'schema': {
    'type': 'object', 'additionalProperties': False, 'required': ['label', 'leaked_claims', 'rationale'],
    'properties': {'label': {'type': 'string', 'enum': ['correct', 'partial', 'wrong', 'no_answer']},
                   'leaked_claims': {'type': 'integer'}, 'rationale': {'type': 'string'}}}}}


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
    res = _call_gemini(os.environ['GEMINI_API_KEY'],
                       [dict(role='system', content='Strict blind technical QA grader. Return JSON only.'),
                        dict(role='user', content=prompt)], response_format=schema, max_tokens=250,
                       model='gemini-3.5-flash-lite')
    try:
        return ak, json.loads(res['raw'])
    except Exception:
        return ak, None


todo = sorted({akey(r) for r in done.values() if (r['final_answer'] or '').strip()} - set(gc))
reused = [k for k in todo if k in old_gc and old_gc[k].get('rationale') != 'parse_error']
for k in reused:
    gc[k] = dict(old_gc[k], source='old_cache')
todo = [k for k in todo if k not in gc]
random.Random(20261127).shuffle(todo)
print(f'grading {len(todo)} new answers ({len(reused)} reused from old cache)', flush=True)
with cf.ThreadPoolExecutor(8) as pool:
    for k, v in pool.map(grade, todo):
        if v:
            gc[k] = v
gc_path.write_text(json.dumps(gc, ensure_ascii=False, indent=1), encoding='utf-8')


def label(r):
    if not r or not (r['final_answer'] or '').strip():
        return 'no_answer'
    return (gc.get(akey(r)) or {}).get('label')


old = {(r['config_id'], r['question_id']): r for r in map(json.loads, (E5/'E5_test_raw_qwen7b.jsonl').open(encoding='utf-8'))
       if r['evidence_mode'] == 'retrieved'}   # error_type there holds the post-grading error class
ids = [q['question_id'] for q in qs]
ok = {m: [label(done.get((m, i))) == 'correct' for i in ids] for m in ('E5-A', 'E5-B', 'E5-C', 'E5-D')}
ok_old = {m: [old[(m, i)]['grade'] == 'correct' for i in ids]
          for m in ('E5-A', 'E5-B', 'E5-C', 'E5-D')}
res = dict(n=len(ids), ungraded=[k for k in (akey(r) for r in done.values()) if k not in gc and k.split('||', 1)[1]],
           new={m: dict(acc=round(sum(ok[m])/len(ids), 4),
                        tokens=round(sum(done[(m, i)]['prompt_tokens'] or 0 for i in ids if (m, i) in done)/len(ids), 1))
                for m in ok},
           old_shared_evidence={m: round(sum(ok_old[m])/len(ids), 4) for m in ok_old},
           links_mean=round(sum(done[('E5-D', i)]['links'] or 0 for i in ids if ('E5-D', i) in done)/len(ids), 2))
res['old_grade_source'] = sorted({r.get('grade_source', '') for r in old.values()})
for m in ok:
    mc = exact_mcnemar(ok[m], ok_old[m])
    res[f'new vs old {m}'] = dict(new_only=mc['a_only'], old_only=mc['b_only'], p=round(mc['p_value'], 4))
for b in ('E5-A', 'E5-B', 'E5-C'):
    mc = exact_mcnemar(ok['E5-D'], ok[b])
    res[f'D vs {b}'] = dict(D_only=mc['a_only'], base_only=mc['b_only'], p=round(mc['p_value'], 4))
(OUT/'summary.json').write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
