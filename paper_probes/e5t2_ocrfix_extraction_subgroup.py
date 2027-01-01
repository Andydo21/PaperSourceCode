"""E5T2 after the OCR amendment: accuracy on the pre-registered extraction_failed subgroup vs the rest, final labels
(build_final_results) and protocol-grader labels; also which of them belong to the 10 OCR-fixed gold questions."""
import sys, json
sys.path.insert(0, r'D:/Django_project/Contract_DL/MultiModelAndExtract/research_evaluation_20261030/runs/E5T2/final_results_20261212')
import build_final_results as b
ef = {r['question_id'] for r in map(json.loads, open(b.E5T2 / 'run_qwen/E5_raw_results.jsonl', encoding='utf-8')) if r.get('extraction_failed')}
fixed = {r['question_id'] for r in map(json.loads, open(b.E5T2 / 'frozen_20261213/changed_pairs.json', encoding='utf-8'))} if False else None
print('extraction_failed', len(ef), sorted(ef))
for name in b.SETS:
    s = b.load_set(name); ok = s['correct']; qs = s['qids']
    for g, gq in (('failed', [q for q in qs if q in ef]), ('rest', [q for q in qs if q not in ef])):
        print(f"{name:24}{g:7}n={len(gq):2}", ' '.join(f"{f[-1]}={sum(ok[(f, q)] for q in gq)}" for f in b.FMTS),
              'DvC', f"{sum(ok[('E5-D',q)] and not ok[('E5-C',q)] for q in gq)}/{sum(ok[('E5-C',q)] and not ok[('E5-D',q)] for q in gq)}")
