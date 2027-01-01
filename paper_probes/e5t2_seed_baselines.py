"""E5T2 retrieved mode, system-level comparison: graph/scope expansion is a Pods feature, so baselines A/B/C get only the
retrieval seeds (production_source.expansion_reason == 'query_match'); D = Full Pods with all retrieved sources
(seeds + section_context + neo4j_source_relation) and source links (fullpods_<model>/, e5t2_fullpods_rerun.py).
Same prompt (SYSTEM), schema and grader (flash-lite, E5T2 grade prompt) as e5t2_run.

  cd MultiModelAndExtract && GEMINI_API_KEYS=<paid> GEMINI_API_KEY=<paid> GEMINI_GRADER_MODEL=gemini-3.5-flash-lite \
  python -X utf8 ../paper_journal/probes/e5t2_seed_baselines.py gemini-3.5-flash-lite
"""
import concurrent.futures as cf
import csv
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5t2_run as t2
from evaluation.exp_protocol import exact_mcnemar
from evaluation.runners.e5_unseen_tables import build_e5_prompt
from evaluation.runners.e6_generate_gemini import _call_gemini, _simplified_answer_schema

MODEL = sys.argv[1]
OUT = t2.T2/(f'seedbase_{MODEL}' + os.environ.get('E5T2_OUT_SUFFIX', ''))   # suffix: partial rerun dir (merged in build_final_results)
OUT.mkdir(exist_ok=True)
CONFIGS = ('E5-A', 'E5-B', 'E5-C')

qs = list(csv.DictReader((t2.FROZEN/'E5_questions.csv').open(encoding='utf-8-sig')))
ONLY = set(filter(None, os.environ.get('E5T2_ONLY', '').split(',')))   # rerun just these questions
qs = [q for q in qs if not ONLY or q['question_id'] in ONLY]
gold = {r['question_id']: r for r in map(json.loads, (t2.FROZEN/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
raw_path = OUT/'raw.jsonl'
done = {(r['config_id'], r['question_id']): r for r in (map(json.loads, raw_path.open(encoding='utf-8')) if raw_path.exists() else [])
        if r['ok']}


def seeds(qid):
    return [i for i in gold[qid]['retrieved_evidence'] if (i.get('production_source') or {}).get('expansion_reason') == 'query_match']


tasks = [(q, mid) for q in qs for mid in CONFIGS if (mid, q['question_id']) not in done]
print(f'{MODEL}: {len(tasks)} calls ({len(done)} done)', flush=True)


def one(task):
    q, mid = task
    items = seeds(q['question_id'])
    chat = build_e5_prompt(q['question'], items, mid)
    chat[0]['content'] = t2.SYSTEM
    res = _call_gemini(os.environ['GEMINI_API_KEY'], chat, response_format=_simplified_answer_schema(), model=MODEL)
    try:
        ans = json.loads(res.get('raw') or '').get('answer', '')
    except Exception:
        ans = res.get('raw') or ''
    return dict(question_id=q['question_id'], evidence_mode='retrieved', config_id=mid, ok=bool(res.get('ok')),
                error=res.get('error'), final_answer=ans, prompt_tokens=res.get('prompt_tokens'), n_sources=len(items))


with cf.ThreadPoolExecutor(int(os.environ.get('E5T2_WORKERS', 8))) as pool, raw_path.open('a', encoding='utf-8') as f:
    for r in pool.map(one, tasks):
        f.write(json.dumps(r, ensure_ascii=False)+'\n'); f.flush()
        if r['ok']:
            done[(r['config_id'], r['question_id'])] = r
print('generated ok', len(done), '/', len(qs)*len(CONFIGS), flush=True)

rows = list(done.values())
graded = {(r['config_id'], r['question_id']): r['grade'] for r in t2.grade(qs, rows, OUT)}
if ONLY:
    sys.exit()   # partial rerun: summary after merging
full_dir = t2.T2/f'fullpods_{MODEL}'
full_raw = {r['question_id']: r for r in map(json.loads, (full_dir/'raw.jsonl').open(encoding='utf-8')) if r['ok']}
full_g = json.loads((full_dir/'blind_grades.json').read_text(encoding='utf-8'))
ids = [q['question_id'] for q in qs]
d_ok = [(full_g.get(f"{i}||{(full_raw[i]['final_answer'] or '').strip()}") or {}).get('label') == 'correct' for i in ids]
res = dict(model=MODEL, n=len(ids), D_full_acc=round(sum(d_ok)/len(ids), 4),
           D_full_tokens=round(sum(full_raw[i]['prompt_tokens'] or 0 for i in ids)/len(ids), 1),
           questions_with_no_seed=sum(not seeds(i) for i in ids))
for mid in CONFIGS:
    ok = [graded.get((mid, i)) == 'correct' for i in ids]
    mc = exact_mcnemar(d_ok, ok)
    res[f'{mid}_seed'] = dict(acc=round(sum(ok)/len(ids), 4),
                              tokens=round(sum((done[(mid, i)]['prompt_tokens'] or 0) for i in ids if (mid, i) in done)/len(ids), 1),
                              D_full_only=mc['a_only'], base_only=mc['b_only'], p=round(mc['p_value'], 4))
(OUT/'summary.json').write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
