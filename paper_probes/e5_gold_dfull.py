"""E5 TEST, gold mode, E5-D as Full Pods (2026-12-13; user rule: D is Full Pods in every mode and for every model).
Gold evidence of each question rendered with production answer_source_pods + render_source_pods and its graph context
(read_context_graph), as e5t2_fullpods_rerun.py E5T2_MODE=gold. A/B/C gold answers are not rerun. Same system prompt and
generator calls as the original runs (Qwen: _call_qwen temp 0; Gemini: _call_gemini + _simplified_answer_schema).
Evidence: E5_gold_evidence_ocrfix_20261213.jsonl (gold items are unchanged by the OCR fix).
Output: runs/E5/gold_dfull_20261213/<model>/raw.jsonl; compare.json lists answers that differ from the old gold D answer.

  cd MultiModelAndExtract && DB_HOST=127.0.0.1 DB_PORT=55443 NEO4J_URI=bolt://127.0.0.1:7698 GEMINI_API_KEY=... \
  python -X utf8 -u ../paper_journal/probes/e5_gold_dfull.py qwen|gemini-3.5-flash-lite|gemini-3.5-flash
"""
import concurrent.futures as cf, csv, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5_run_test_qwen  # noqa: F401  (loads .env with setdefault + Django)
from evaluation.exp_protocol import EVAL_DIR
from evaluation.runners.e5_unseen_tables import build_e5_prompt
from evaluation.runners.e6_generate_gemini import _call_gemini, _simplified_answer_schema
from evaluation.runners.e6_generate_qwen import _call_qwen
from extraction.models import RetrievalSnapshot
from extraction.services.document_graph_service import read_context_graph
from question_answering.services.knowledge_answer_service import answer_source_pods, bind_graph_context, render_source_pods

ARG = sys.argv[1]
QWEN = os.environ.get('QWEN_MODEL_ID', 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ')
MODEL = QWEN if ARG == 'qwen' else ARG
E5 = EVAL_DIR/'runs'/'E5'
OUT = E5/'gold_dfull_20261213'/ARG
OUT.mkdir(parents=True, exist_ok=True)
SYSTEM = ('Answer every supported part of the question directly and concisely in English, using only the supplied evidence. '
          'Keep subject, attribute, value, unit, and condition together. Cite evidence IDs. '
          'State when evidence is insufficient. Return JSON with answer and claims; '
          'each claim has subject, attribute, value, condition and evidence_ids.')   # = e5_run_test_qwen.py
snaps = {}


def snap(v):
    if v not in snaps:
        snaps[v] = RetrievalSnapshot.objects.select_related('run').get(version_id=v)
    return snaps[v]


def full_pods(question, items):   # = e5_test_gemini.py / e5_retrieved_rerun_qwen.py
    sources = [i['production_source'] for i in items]
    contexts = [read_context_graph(snap(v).run, snap(v).tree, [s for s in sources if s['version_id'] == v])
                for v in sorted({s['version_id'] for s in sources})]
    pods = answer_source_pods(sources, bind_graph_context(contexts, sources, query=question))
    return render_source_pods(pods), len(pods['source_links'])


qs = [r for r in csv.DictReader((E5/'E5_questions.csv').open(encoding='utf-8-sig')) if r['split'] == 'test']
gold = {r['question_id']: r for r in map(json.loads, (E5/'E5_gold_evidence_ocrfix_20261213.jsonl').open(encoding='utf-8'))}
raw_path = OUT/'raw.jsonl'
done = {r['question_id']: r for r in (map(json.loads, raw_path.open(encoding='utf-8')) if raw_path.exists() else []) if r['ok']}
tasks = []
for q in qs:
    if q['question_id'] in done:
        continue
    use = gold[q['question_id']]['gold_evidence']
    chat = build_e5_prompt(q['question'], use, 'E5-D')
    chat[0]['content'] = SYSTEM
    body, links = full_pods(q['question'], use)
    chat[-1]['content'] = chat[-1]['content'].split('EVIDENCE', 1)[0] + 'EVIDENCE\n' + body
    tasks.append((q, chat, [x['evidence_id'] for x in use], links))
print(f'{ARG}: {len(tasks)} calls ({len(done)} done)', flush=True)


def one(t):
    q, chat, ev_ids, links = t
    if ARG == 'qwen':
        res = _call_qwen(os.environ['VLLM_BASE_URL'], QWEN, chat, ev_ids)
    else:
        res = _call_gemini(os.environ['GEMINI_API_KEY'], chat, response_format=_simplified_answer_schema(), model=MODEL)
    try:
        parsed = json.loads(res.get('raw') or '')
    except Exception:
        parsed = {}
    return dict(question_id=q['question_id'], evidence_mode='gold', config_id='E5-D', ok=bool(res.get('ok')),
                error=res.get('error'), model_id=MODEL, evidence_ids=ev_ids, links=links,
                final_answer=parsed.get('answer', res.get('raw') or ''), raw_answer=res.get('raw'),
                prompt_tokens=res.get('prompt_tokens'), output_tokens=res.get('output_tokens'))


with cf.ThreadPoolExecutor(4) as pool, raw_path.open('a', encoding='utf-8') as f:
    for r in pool.map(one, tasks):
        f.write(json.dumps(r, ensure_ascii=False)+'\n'); f.flush()
        if r['ok']:
            done[r['question_id']] = r
print('generated ok', len(done), '/', len(qs), flush=True)

# old gold D answers: Qwen from the original test run, Gemini from test_gemini_<model>
old_path = E5/'E5_test_raw_qwen7b.jsonl' if ARG == 'qwen' else E5/f'test_gemini_{ARG}'/'raw.jsonl'
old = {r['question_id']: r for r in map(json.loads, old_path.open(encoding='utf-8'))
       if r['evidence_mode'] == 'gold' and r['config_id'] == 'E5-D'}
norm = lambda s: (s or '').strip()
diff = [dict(question_id=i, old=old[i]['final_answer'], new=done[i]['final_answer'], links=done[i]['links'])
        for i in sorted(done) if norm(done[i]['final_answer']) != norm(old[i]['final_answer'])]
n = len(done)
res = dict(model=MODEL, n=n, changed=len(diff), links_mean=round(sum(r['links'] or 0 for r in done.values())/n, 2),
           tokens_new=round(sum(r['prompt_tokens'] or 0 for r in done.values())/n, 1),
           tokens_old=round(sum(old[i].get('prompt_tokens') or 0 for i in done)/n, 1), diff=diff)
(OUT/'compare.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
print(json.dumps({k: v for k, v in res.items() if k != 'diff'}), flush=True)
