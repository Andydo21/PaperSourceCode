"""E5 gold: is the Full Pods prompt for E5-D (production render + graph context) the same text as the old gold E5-D prompt
(build_e5_prompt, canonical, graph=None)? No model call."""
import csv, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5_run_test_qwen  # noqa: F401
from evaluation.runners.e5_unseen_tables import build_e5_prompt
sys.argv = [sys.argv[0], 'qwen']
import importlib.util
E5 = Path('research_evaluation_20261030/runs/E5')
spec = importlib.util.spec_from_file_location('g', '../paper_journal/probes/e5_gold_dfull.py')
src = open('../paper_journal/probes/e5_gold_dfull.py', encoding='utf-8').read().split("qs = [r for r")[0]
ns = {}; exec(compile(src, 'e5_gold_dfull_head', 'exec'), ns)
qs = [r for r in csv.DictReader((E5/'E5_questions.csv').open(encoding='utf-8-sig')) if r['split'] == 'test']
gold = {r['question_id']: r for r in map(json.loads, (E5/'E5_gold_evidence_ocrfix_20261213.jsonl').open(encoding='utf-8'))}
same = 0
for q in qs:
    use = gold[q['question_id']]['gold_evidence']
    old = build_e5_prompt(q['question'], use, 'E5-D')[-1]['content']
    body, links = ns['full_pods'](q['question'], use)
    new = old.split('EVIDENCE', 1)[0] + 'EVIDENCE\n' + body
    same += old == new
    if old != new: print(q['question_id'], 'DIFF links', links, len(old), len(new))
print('identical prompts', same, '/', len(qs))
