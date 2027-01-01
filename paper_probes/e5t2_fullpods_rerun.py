"""E5T2 retrieved mode: rerun E5-D as real Full Pods (production answer_source_pods + render_source_pods, scope grouping
allowed, source links from the production graph context) instead of the canonical fallback / graph=None used before.
Same evidence set, prompt (SYSTEM) and answer schema as e5t2_run; grader flash-lite, E5T2 grade prompt.
Compares against E5-C/E5-D of run_gemini (flash-lite) and run_gemini-3.5-flash.

  cd MultiModelAndExtract && set -a && . ./.env && set +a && export GEMINI_API_KEYS=... GEMINI_API_KEY=... && \
  DB_HOST=127.0.0.1 DB_PORT=55443 NEO4J_URI=bolt://127.0.0.1:7698 \
  python -X utf8 ../paper_journal/probes/e5t2_fullpods_rerun.py gemini-3.5-flash-lite
"""
import concurrent.futures as cf
import csv
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5t2_run as t2   # sets up Django
from evaluation.exp_protocol import exact_mcnemar
from evaluation.runners.e5_unseen_tables import build_e5_prompt
from evaluation.runners.e6_generate_gemini import _call_gemini, _simplified_answer_schema
from evaluation.runners.e6_generate_qwen import _call_qwen
from extraction.models import RetrievalSnapshot
from extraction.services.document_graph_service import read_context_graph
from question_answering.services.knowledge_answer_service import answer_source_pods, bind_graph_context, render_source_pods

MODEL = sys.argv[1]   # gemini-3.5-flash-lite | gemini-3.5-flash | Qwen/Qwen2.5-VL-7B-Instruct-AWQ (needs VLLM_BASE_URL)
QWEN = MODEL.startswith('Qwen/')
OLD = {'gemini-3.5-flash-lite': 'run_gemini', 'gemini-3.5-flash': 'run_gemini-3.5-flash'}.get(MODEL, 'run_qwen')
MODE = os.environ.get('E5T2_MODE', 'retrieved')   # gold: same Full Pods render on the gold evidence
NAME = MODEL.split('/')[-1]
OUT = t2.T2/((f'fullpods_{NAME}' if MODE == 'retrieved' else f'fullpods_{MODE}_{NAME}') + os.environ.get('E5T2_OUT_SUFFIX', ''))
ONLY = set(filter(None, os.environ.get('E5T2_ONLY', '').split(',')))   # rerun just these questions (prompt changed)
OUT.mkdir(exist_ok=True)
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


qs = list(csv.DictReader((t2.FROZEN/'E5_questions.csv').open(encoding='utf-8-sig')))
if ONLY:
    qs = [q for q in qs if q['question_id'] in ONLY]
gold = {r['question_id']: r for r in map(json.loads, (t2.FROZEN/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
raw_path = OUT/'raw.jsonl'
done = {r['question_id']: r for r in (map(json.loads, raw_path.open(encoding='utf-8')) if raw_path.exists() else []) if r['ok']}
tasks = []
for q in qs:
    if q['question_id'] in done:
        continue
    items = gold[q['question_id']][f'{MODE}_evidence']
    body, links = full_pods(q['question'], items)
    chat = build_e5_prompt(q['question'], items, 'E5-D')   # same message layout; replace evidence with full pods
    chat[0]['content'] = t2.SYSTEM
    user = chat[-1]['content']
    head = user.split('EVIDENCE', 1)[0]
    chat[-1]['content'] = head + 'EVIDENCE\n' + body
    tasks.append((q, chat, links, [x['evidence_id'] for x in items]))
print(f'{MODEL}: {len(tasks)} calls ({len(done)} done)', flush=True)


def answer_field(raw):
    """The answer field of the JSON reply; a reply cut off inside `claims` still has a complete answer string."""
    try:
        return json.loads(raw).get('answer', '')
    except Exception:
        m = re.search(r'"answer"\s*:\s*"((?:[^"\\]|\\.)*)"', raw)
        return json.loads(f'"{m.group(1)}"') if m else raw


assert answer_field('{"answer":"4 ms","claims":[{"s') == '4 ms' and answer_field('plain') == 'plain'


def one(task):
    q, chat, links, ev_ids = task
    res = (_call_qwen(os.environ['VLLM_BASE_URL'], MODEL, chat, ev_ids) if QWEN   # same call as e5t2_run / corrected_qwen
           else _call_gemini(os.environ['GEMINI_API_KEY'], chat, response_format=_simplified_answer_schema(), model=MODEL))
    ans = answer_field(res.get('raw') or '')
    return dict(question_id=q['question_id'], evidence_mode=MODE, config_id='E5-D-full', ok=bool(res.get('ok')),
                error=res.get('error'), final_answer=ans, prompt_tokens=res.get('prompt_tokens'), links=links)


with cf.ThreadPoolExecutor(int(os.environ.get('E5T2_WORKERS', 4))) as pool, raw_path.open('a', encoding='utf-8') as f:
    for r in pool.map(one, tasks):
        f.write(json.dumps(r, ensure_ascii=False)+'\n'); f.flush()
        if r['ok']:
            done[r['question_id']] = r
print('generated ok', len(done), '/', len(qs), flush=True)

graded = {r['question_id']: r['grade'] for r in t2.grade(qs, list(done.values()), OUT)}
if ONLY:
    print(json.dumps(graded, indent=1)); sys.exit()   # partial rerun: merged with the full run in build_final_results
old = {(r['config_id'], r['question_id']): r for r in map(json.loads, (t2.T2/OLD/'E5_raw_results.jsonl').open(encoding='utf-8'))
       if r['evidence_mode'] == MODE}
ids = [q['question_id'] for q in qs]
full = [graded.get(i) == 'correct' for i in ids]
res = dict(model=MODEL, n=len(ids), missing=[i for i in ids if i not in graded],
           acc={'C': sum(old[('E5-C', i)]['grade'] == 'correct' for i in ids)/len(ids),
                'D_old': sum(old[('E5-D', i)]['grade'] == 'correct' for i in ids)/len(ids),
                'D_full': sum(full)/len(ids)},
           mean_tokens={'C': sum(old[('E5-C', i)]['prompt_tokens'] for i in ids)/len(ids),
                        'D_old': sum(old[('E5-D', i)]['prompt_tokens'] for i in ids)/len(ids),
                        'D_full': sum((done[i]['prompt_tokens'] or 0) for i in ids if i in done)/max(1, len(done))})
for base in ('E5-C', 'E5-D', 'E5-B', 'E5-A'):
    mc = exact_mcnemar(full, [old[(base, i)]['grade'] == 'correct' for i in ids])
    res[f'D_full vs {base}'] = f"{mc['a_only']}/{mc['b_only']} p={mc['p_value']:.4f}"
(OUT/'summary.json').write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
