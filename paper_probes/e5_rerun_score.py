"""Score the corrected E5 retrieved run with human labels in the same format as human_grading_20261128/scored:
gold-mode rows copied unchanged; retrieved rows replaced by the rerun (labels_final_human.json; leaked_claims from the
human label of the identical answer text, 0 for the 9 newly graded answers as both annotators gave 0).
Writes retrieved_rerun_20261211/scored/{E5_raw_results.jsonl, E5_summary.csv, E5_error_analysis.md}.

  cd MultiModelAndExtract && DB_HOST=127.0.0.1 DB_PORT=55443 python -X utf8 ../paper_journal/probes/e5_rerun_score.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5_run_test_qwen  # noqa: F401  (Django setup)
from evaluation.metrics import evidence_metrics
from evaluation.runners.e5_unseen_tables import report_e5

E5 = Path('research_evaluation_20261030/runs/E5')
RUN = E5/'retrieved_rerun_20261211'
OUT = RUN/'scored'
OUT.mkdir(exist_ok=True)
old = [json.loads(l) for l in (E5/'human_grading_20261128/scored/E5_raw_results.jsonl').open(encoding='utf-8')]
human = {(r['question_id'], (r.get('final_answer') or '').strip()): r for r in old}
tmpl = {r['question_id']: r for r in old if r['evidence_mode'] == 'retrieved'}
lab = json.loads((RUN/'labels_final_human.json').read_text(encoding='utf-8'))
gold = {g['question_id']: g for g in map(json.loads, (E5/'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
rows = [r for r in old if r['evidence_mode'] == 'gold']
for x in map(json.loads, (RUN/'raw.jsonl').open(encoding='utf-8')):
    qid, ans = x['question_id'], (x['final_answer'] or '').strip()
    h = human.get((qid, ans))
    req = gold[qid]['required_evidence_ids']
    r = dict(tmpl[qid])  # question metadata and flags
    r.update(config_id=x['config_id'], evidence_ids=x['evidence_ids'], final_answer=x['final_answer'], raw_answer=x['raw_answer'],
             citations=x['citations'], prompt_tokens=x['prompt_tokens'], output_tokens=x['output_tokens'],
             latency_ms=x['latency_ms'], grade=lab[f"{x['config_id']}|{qid}"][0],
             leaked_claims=(h.get('leaked_claims') or 0) if h else 0,
             grade_source='human_reused_identical_text' if h else 'human_2_annotators_adjudicated_20261211',
             required_evidence_recall=evidence_metrics(x['evidence_ids'], req, req, max(1, len(x['evidence_ids'])))['required_evidence_recall'],
             cited_claims_total=0, unsupported_citations=0, model_revision='vllm-temp0-test-rerun20261211')
    rows.append(r)
assert len(rows) == 320
with (OUT/'E5_raw_results.jsonl').open('w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False)+'\n')
report_e5(OUT)
print((OUT/'E5_summary.csv').read_text(encoding='utf-8'))
