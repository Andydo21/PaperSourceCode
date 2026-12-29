"""Answers and grades for arm G (seeds + G4, Full Pods) on E5 test and E5T2; compares with the stored D and C answers.
Plan: runs/G4_E5_E5T2_20261227/PLAN.md. Resumable; one folder per generator.

  cd MultiModelAndExtract && . <probes>/e5t2_env.sh && GEMINI_GRADER_MODEL=gemini-3.5-flash-lite GEMINI_API_KEYS=... GEMINI_API_KEY=... \
  $PY -X utf8 <probes>/e5_e5t2_g4_answers.py gemini-3.5-flash-lite
"""
import concurrent.futures as cf
import csv
import json
import os
import re
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5t2_run as t2
from evaluation.exp_protocol import EVAL_DIR, exact_mcnemar
from evaluation.runners.e5_unseen_tables import build_e5_prompt
from evaluation.runners.e6_generate_gemini import _call_gemini, _simplified_answer_schema
from evaluation.runners.e6_generate_qwen import _call_qwen
from extraction.models import RetrievalSnapshot
from extraction.services.document_graph_service import read_context_graph
from question_answering.services.knowledge_answer_service import answer_source_pods, bind_graph_context, render_source_pods

MODEL = sys.argv[1]
QWEN = MODEL.startswith('Qwen/')
RUNS = EVAL_DIR/'runs'
BASE = RUNS/'G4_E5_E5T2_20261227'
OUT = BASE/MODEL.split('/')[-1]
OUT.mkdir(exist_ok=True)
QS = {q['question_id']: q for f in (RUNS/'E5'/'E5_questions.csv', t2.FROZEN/'E5_questions.csv')
      for q in csv.DictReader(f.open(encoding='utf-8-sig')) if q['split'] == 'test'}
EVID = [json.loads(l) for l in (BASE/'evidence.jsonl').open(encoding='utf-8')]
snaps = {}


def snap(v):
    if v not in snaps:
        snaps[v] = RetrievalSnapshot.objects.select_related('run').get(version_id=v)
    return snaps[v]


def full_pods(question, items):   # = e5t2_fullpods_rerun.py
    # live graph leaves carry upload fields the frozen records lack; dropping them renders both under the same source header
    drop = ('original_name', 'contract_id', 'source_url', 'version_number', 'source_location')
    sources = [dict({k: v for k, v in i['production_source'].items() if k not in drop}, run_id=int(i['evidence_id'].split(':')[2][1:])) for i in items]
    contexts = [read_context_graph(snap(v).run, snap(v).tree, [s for s in sources if s['version_id'] == v])
                for v in sorted({s['version_id'] for s in sources})]
    pods = answer_source_pods(sources, bind_graph_context(contexts, sources, query=question))
    return render_source_pods(pods), len(pods['source_links'])


def answer_field(raw):
    try:
        return json.loads(raw).get('answer', '')
    except Exception:
        m = re.search(r'"answer"\s*:\s*"((?:[^"\\]|\\.)*)"', raw)
        return json.loads(f'"{m.group(1)}"') if m else raw


raw_path = OUT/'raw.jsonl'
done = {r['question_id']: r for r in (map(json.loads, raw_path.open(encoding='utf-8')) if raw_path.exists() else []) if r['ok']}
tasks = []
for r in EVID:
    if r['question_id'] in done:
        continue
    q, items = QS[r['question_id']], r['G_items']
    body, links = full_pods(q['question'], items)
    chat = build_e5_prompt(q['question'], items, 'E5-D')
    chat[0]['content'] = t2.SYSTEM
    chat[-1]['content'] = chat[-1]['content'].split('EVIDENCE', 1)[0] + 'EVIDENCE\n' + body
    tasks.append((r, chat, links))
for r, chat, _ in tasks:   # one source header per document, whether a region is frozen or live
    heads = set(re.findall(r'\| (Document/version[^\n]*)', chat[-1]['content']))
    assert len(heads) == len({i['production_source']['version_id'] for i in r['G_items']}), (r['question_id'], heads)
print(f'{MODEL}: {len(tasks)} calls ({len(done)} done)', flush=True)
if '--dry' in sys.argv:
    print(tasks[45][1][-1]['content'][:1800]); sys.exit()


def one(task):
    r, chat, links = task
    res = (_call_qwen(os.environ['VLLM_BASE_URL'], MODEL, chat, r['G_ids']) if QWEN
           else _call_gemini(os.environ['GEMINI_API_KEY'], chat, response_format=_simplified_answer_schema(), model=MODEL))
    return dict(question_id=r['question_id'], set=r['set'], ok=bool(res.get('ok')), error=res.get('error'), links=links,
                final_answer=answer_field(res.get('raw') or ''), prompt_tokens=res.get('prompt_tokens'), same_evidence_as_D=set(r['G_ids']) == set(r['D_ids']))


with cf.ThreadPoolExecutor(4) as pool, raw_path.open('a', encoding='utf-8') as f:
    for rec in pool.map(one, tasks):
        f.write(json.dumps(rec, ensure_ascii=False)+'\n'); f.flush()
        if rec['ok']:
            done[rec['question_id']] = rec
print('generated ok', len(done), '/', len(EVID), flush=True)
graded = {r['question_id']: r for r in t2.grade(list(QS.values()), list(done.values()), OUT)}

# stored answers (label set L): E5 from the 13 Dec rerun, E5T2 from the final per-answer label file
e5dir = RUNS/'E5'/('retrieved_rerun_20261211_ocrfix' if QWEN else f'test_gemini_{MODEL}_ocrfix')
g5 = json.loads((e5dir/'blind_grades.json').read_text(encoding='utf-8'))
old = {}
for r in map(json.loads, (e5dir/'raw.jsonl').open(encoding='utf-8')):
    if r['evidence_mode'] == 'retrieved' and r['ok']:
        a = (r['final_answer'] or '').strip()
        old[(r['config_id'][-1], r['question_id'])] = dict(answer=a, label=(g5.get(f"{r['question_id']}||{a}") or {}).get('label', 'MISSING'), tokens=r['prompt_tokens'])
SET = 'Qwen Retrieved' if QWEN else {'gemini-3.5-flash-lite': 'Gemini Lite Retrieved', 'gemini-3.5-flash': 'Gemini Flash Retrieved'}[MODEL]
for r in csv.DictReader((t2.T2/'final_results_20261212'/'audit'/'E5T2_labels_per_answer.csv').open(encoding='utf-8-sig')):
    if r['set'] == SET:
        old[(r['format'][-1], r['question_id'])] = dict(answer=r['answer'].strip(), label=r['L'], tokens=None)

out, per_q = [], []
for name in ('E5', 'E5T2'):
    ids = [r['question_id'] for r in EVID if r['set'] == name and r['question_id'] in graded]
    ok = {'G': [graded[i]['grade'] == 'correct' for i in ids], **{a: [old[(a, i)]['label'] == 'correct' for i in ids] for a in 'DC'}}
    missing = sum(old[(a, i)]['label'] == 'MISSING' for a in 'DC' for i in ids)
    row = dict(set=name, model=MODEL, n=len(ids), missing_old_labels=missing, **{f'acc_{a}': f'{sum(v)}/{len(ids)}' for a, v in ok.items()},
               mean_prompt_tokens_G=round(st.mean(graded[i]['prompt_tokens'] or 0 for i in ids), 1),
               leaked_answers_G=sum(graded[i]['leaked_claims'] > 0 for i in ids))
    for a in 'DC':
        mc = exact_mcnemar(ok['G'], ok[a])
        row[f'G vs {a}'] = f"{mc['a_only']}/{mc['b_only']} p={mc['p_value']:.4f}"
    same = [i for i in ids if graded[i]['same_evidence_as_D']]
    row['same_evidence_as_D'] = len(same)
    row['label_changes_on_same_evidence'] = sum((graded[i]['grade'] == 'correct') != (old[('D', i)]['label'] == 'correct') for i in same)
    out.append(row)
    per_q += [dict(set=name, question_id=i, stratum=(QS[i].get('notes') or '').split('stratum=')[-1].split(';')[0] if name == 'E5T2' else '',
                   G=graded[i]['grade'], D=old[('D', i)]['label'], C=old[('C', i)]['label'], same_evidence=graded[i]['same_evidence_as_D'],
                   G_answer=graded[i]['final_answer'], D_answer=old[('D', i)]['answer']) for i in ids]
with (OUT/'per_question.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, list(per_q[0])); w.writeheader(); w.writerows(per_q)
(OUT/'summary.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(out, ensure_ascii=False, indent=2))
