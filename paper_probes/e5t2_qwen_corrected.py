"""E5T2 retrieved mode with Qwen 7B, corrected setup (same as the Gemini fullpods_/seedbase_ runs):
D = Full Pods (production render, all retrieved sources + graph source links); A/B/C = retrieval seeds only.
Same SYSTEM prompt (e5t2_run.SYSTEM), _call_qwen (temp 0) and grader (t2.grade: flash-lite, E5T2 prompt) as before.
Output: runs/E5T2/corrected_qwen/{raw.jsonl, blind_grades.json, summary.json}.

  cd MultiModelAndExtract && DB_HOST=127.0.0.1 DB_PORT=55443 NEO4J_URI=bolt://127.0.0.1:7698 VLLM_BASE_URL=<ngrok>/v1 \
  GEMINI_API_KEY=<paid> GEMINI_API_KEYS=<paid> python -X utf8 -u ../paper_journal/probes/e5t2_qwen_corrected.py
"""
import concurrent.futures as cf
import csv
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5t2_run as t2   # loads .env + Django
from evaluation.exp_protocol import exact_mcnemar
from evaluation.runners.e5_unseen_tables import build_e5_prompt
from evaluation.runners.e6_generate_qwen import _call_qwen
from extraction.models import RetrievalSnapshot
from extraction.services.document_graph_service import read_context_graph
from question_answering.services.knowledge_answer_service import answer_source_pods, bind_graph_context, render_source_pods

# EXPLORATORY (tuned on test): PROMPT=v2 tries a stricter instruction for Qwen; same for all four configs.
SYSTEM_V2 = ('Answer in English using only the supplied evidence. The question may have several parts: answer every part. '
             'For each value, locate the exact table cell by matching the full row label AND the full column header path '
             '(parent header + sub-header); do not take a value from a neighbouring row or column. '
             'Always give the unit, and include every condition, footnote or note that applies to the value '
             '(footnote markers such as *, **, 1) refer to notes below the table). '
             'Cite evidence IDs. State when evidence is insufficient. Return JSON with answer and claims; '
             'each claim has subject, attribute, value, condition and evidence_ids.')
PROMPT = os.environ.get('PROMPT', 'v1')
SYSTEM = SYSTEM_V2 if PROMPT == 'v2' else t2.SYSTEM
OUT = t2.T2/(('corrected_qwen' if PROMPT == 'v1' else f'corrected_qwen_prompt_{PROMPT}') + os.environ.get('E5T2_OUT_SUFFIX', ''))   # suffix: partial rerun dir
OUT.mkdir(exist_ok=True)
URL, QWEN = os.environ['VLLM_BASE_URL'], os.environ.get('QWEN_MODEL_ID', 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ')
CONFIGS = ('E5-A', 'E5-B', 'E5-C', 'E5-D')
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
ONLY = set(filter(None, os.environ.get('E5T2_ONLY', '').split(',')))   # rerun just these questions
qs = [q for q in qs if not ONLY or q['question_id'] in ONLY]
if ONLY:
    CONFIGS = ('E5-A', 'E5-B', 'E5-C')   # partial rerun: D comes from Full Pods only (e5t2_fullpods_rerun.py)
gold = {r['question_id']: r for r in map(json.loads, (t2.FROZEN/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
raw_path = OUT/'raw.jsonl'
done = {(r['config_id'], r['question_id']): r for r in (map(json.loads, raw_path.open(encoding='utf-8')) if raw_path.exists() else [])
        if r['ok']}

tasks = []
for q in qs:
    items = gold[q['question_id']]['retrieved_evidence']
    for mid in CONFIGS:
        if (mid, q['question_id']) in done:
            continue
        use = items if mid == 'E5-D' else [i for i in items if (i.get('production_source') or {}).get('expansion_reason') == 'query_match']
        chat = build_e5_prompt(q['question'], use, mid)
        chat[0]['content'] = SYSTEM
        links = None
        if mid == 'E5-D':
            body, links = full_pods(q['question'], items)
            chat[-1]['content'] = chat[-1]['content'].split('EVIDENCE', 1)[0] + 'EVIDENCE\n' + body
        tasks.append((q, mid, chat, [x['evidence_id'] for x in use], links))
print(f'Qwen E5T2: {len(tasks)} calls ({len(done)} done)', flush=True)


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
                prompt_tokens=res.get('prompt_tokens'), output_tokens=res.get('output_tokens'), latency_ms=res.get('latency_ms'))


with cf.ThreadPoolExecutor(4) as pool, raw_path.open('a', encoding='utf-8') as f:
    for n, r in enumerate(pool.map(one, tasks), 1):
        f.write(json.dumps(r, ensure_ascii=False)+'\n'); f.flush()
        if r['ok']:
            done[(r['config_id'], r['question_id'])] = r
        if n % 25 == 0:
            print(f'  {n}/{len(tasks)}', flush=True)
print('generated ok', len(done), '/', len(qs)*4, flush=True)

rows = [dict(r) for r in done.values()]
t2.grade(qs, rows, OUT)
if ONLY:
    sys.exit()   # partial rerun: summary after merging
lab = {(r['config_id'], r['question_id']): r['grade'] for r in rows}
ids = [q['question_id'] for q in qs]
ok = {m: [lab.get((m, i)) == 'correct' for i in ids] for m in CONFIGS}
res = dict(n=len(ids), missing=[f'{m}|{i}' for m in CONFIGS for i in ids if (m, i) not in done],
           acc={m: round(sum(ok[m])/len(ids), 4) for m in CONFIGS},
           tokens={m: round(sum(done[(m, i)]['prompt_tokens'] or 0 for i in ids if (m, i) in done)/len(ids), 1) for m in CONFIGS})
for b in ('E5-A', 'E5-B', 'E5-C'):
    mc = exact_mcnemar(ok['E5-D'], ok[b])
    res[f'D vs {b}'] = dict(D_only=mc['a_only'], base_only=mc['b_only'], p=round(mc['p_value'], 4))
strata = {f: [q['question_id'] for q in qs if q[f] == 'true'] for f in ('has_multi_level_headers', 'has_footnotes', 'has_merged_cells')}
res['by_stratum'] = {s: {m: f"{sum(lab.get((m, i)) == 'correct' for i in v)}/{len(v)}" for m in CONFIGS} for s, v in strata.items()}
(OUT/'summary.json').write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
