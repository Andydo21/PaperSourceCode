"""E5T2: rerun D (Pods) and C (Markdown+breadcrumb) with gemini-3.5-flash on the questions where D and C differed under
flash-lite, to see whether the ±/μ garbling and the MLH errors are a flash-lite issue. Same prompt, evidence and
grader (flash-lite, E5T2 grade prompt) as run_gemini. Exploratory, 10 questions; not a result.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5t2_flash_probe.py
"""
import csv
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5t2_run as t2
from evaluation.runners.e5_unseen_tables import build_e5_prompt
from evaluation.runners.e6_generate_gemini import _call_gemini, _simplified_answer_schema

MODEL = 'gemini-3.5-flash'
PAIRS = [('gold', q) for q in ('E5T2_001', 'E5T2_010', 'E5T2_096')] + \
        [('retrieved', q) for q in ('E5T2_001', 'E5T2_030', 'E5T2_033', 'E5T2_068', 'E5T2_071', 'E5T2_089', 'E5T2_095')]
OUT = t2.T2/'probe_flash_20261211'

OUT.mkdir(exist_ok=True)
qs = list(csv.DictReader((t2.FROZEN/'E5_questions.csv').open(encoding='utf-8-sig')))
q_by = {q['question_id']: q for q in qs}
gold = {r['question_id']: r for r in map(json.loads, (t2.FROZEN/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
old = {(r['evidence_mode'], r['config_id'], r['question_id']): r
       for r in map(json.loads, (t2.T2/'run_gemini'/'E5_raw_results.jsonl').open(encoding='utf-8'))}
raw_path = OUT/'raw.jsonl'
rows = {(r['evidence_mode'], r['config_id'], r['question_id']): r
        for r in (map(json.loads, raw_path.open(encoding='utf-8')) if raw_path.exists() else []) if r['ok']}
with raw_path.open('a', encoding='utf-8') as f:
    for mode, qid in PAIRS:
        for mid in ('E5-D', 'E5-C'):
            if (mode, mid, qid) in rows:
                continue
            ev = gold[qid]
            items = ev['gold_evidence'] if mode == 'gold' else ev['retrieved_evidence']
            chat = build_e5_prompt(q_by[qid]['question'], items, mid)
            chat[0]['content'] = t2.SYSTEM
            res = _call_gemini(os.environ['GEMINI_API_KEY'], chat, response_format=_simplified_answer_schema(), model=MODEL)
            try:
                ans = json.loads(res.get('raw') or '').get('answer', '')
            except Exception:
                ans = res.get('raw') or ''
            r = dict(evidence_mode=mode, config_id=mid, question_id=qid, ok=bool(res.get('ok')), error=res.get('error'),
                     final_answer=ans, prompt_tokens=res.get('prompt_tokens'))
            f.write(json.dumps(r, ensure_ascii=False)+'\n'); f.flush()
            rows[(mode, mid, qid)] = r
            print(mode, mid, qid, r['ok'], ans[:90].replace('\n', ' '), flush=True)

graded = t2.grade(qs, list(rows.values()), OUT)   # flash-lite grader, same prompt as run_gemini
new = {(r['evidence_mode'], r['config_id'], r['question_id']): r['grade'] for r in graded}
print('\nmode       question   D lite -> flash | C lite -> flash')
for mode, qid in PAIRS:
    d, c = (mode, 'E5-D', qid), (mode, 'E5-C', qid)
    print(f"{mode:9}  {qid}  {old[d]['grade']:>8} -> {new.get(d)!s:8} | {old[c]['grade']:>8} -> {new.get(c)!s}")
