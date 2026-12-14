"""Re-score the E5 test run with the adjudicated human labels (An + reviewer2) and the reviewed gold.

Writes runs/E5/human_grading_20261128/scored/: E5_raw_results.jsonl (human grades attached), E5_summary.csv and
E5_error_analysis.md via the existing report_e5, plus E5_paired_per_question.csv and E5_rescore_report.md.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5_human_rescore.py
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(r'D:\Django_project\Contract_DL\MultiModelAndExtract')
sys.path.insert(0, str(ROOT))
from evaluation.runners.e5_unseen_tables import report_e5, E5_METHODS  # noqa: E402

E5 = ROOT / 'research_evaluation_20261030/runs/E5'
H = E5 / 'human_grading_20261128'
OUT = H / 'scored'
L = ['correct', 'partial', 'wrong', 'no_answer']


def sheet(p):
    return {r['blind_id']: r for r in csv.DictReader(p.open(encoding='utf-8-sig'))}


A = sheet(H / 'returned/E5_test_grading_annotator_1_An_normalized.csv')
B = sheet(H / 'returned/E5_test_grading_annotator_2_reviewer2.csv')
ADJ = sheet(H / 'E5_test_adjudication.csv')
final = {}
for i, a in A.items():
    b = B[i]
    if i in ADJ:
        final[i] = (ADJ[i]['final_label'], int(ADJ[i]['final_leaked_claims']), 'adjudicated')
    else:
        assert a['label'] == b['label'] and (int(a['leaked_claims']) > 0) == (int(b['leaked_claims']) > 0), i
        final[i] = (a['label'], int(a['leaked_claims']), 'agreed')
key = {(a['question_id'], a['candidate_answer'].strip()): i for i, a in A.items()}

gem = json.loads((E5 / 'E5_test_blind_grades.json').read_text(encoding='utf-8'))
rows = [json.loads(l) for l in (E5 / 'E5_test_raw_qwen7b.jsonl').open(encoding='utf-8')]
hg, gg = [], []
for r in rows:
    k = (r['question_id'], (r.get('final_answer') or '').strip())
    i = key[k]
    lab, leak, how = final[i]
    r.update(ai_grade_gemini=r.get('grade'), ai_leaked_gemini=r.get('leaked_claims'), grade=lab, leaked_claims=leak,
             grade_rationale='', grade_source=f'human_2_annotators_{how}', human_blind_id=i,
             gold_review_status='human_reviewed_consensus_20261128')
    hg.append(lab)
    gg.append(r['ai_grade_gemini'])
assert len(rows) == 320
OUT.mkdir(exist_ok=True)
with (OUT / 'E5_raw_results.jsonl').open('w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
report_e5(OUT)

# per-question paired table D vs A/B/C, by mode
by = defaultdict(dict)
for r in rows:
    by[(r['evidence_mode'], r['config_id'])][r['question_id']] = r
pq = []
for mode in ('gold', 'retrieved'):
    for q in sorted(by[(mode, 'E5-D')]):
        d = by[(mode, 'E5-D')][q]
        row = dict(evidence_mode=mode, question_id=q, merged=d['has_merged_cells'], multi_level=d['has_multi_level_headers'],
                   footnotes=d['has_footnotes'], D=d['grade'])
        for b in ('E5-A', 'E5-B', 'E5-C'):
            x = by[(mode, b)][q]['grade']
            row[b[-1]] = x
            row[f'D_vs_{b[-1]}'] = 'tie' if (d['grade'] == 'correct') == (x == 'correct') else ('D_win' if d['grade'] == 'correct' else 'D_loss')
        pq.append(row)
with (OUT / 'E5_paired_per_question.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, list(pq[0]))
    w.writeheader()
    w.writerows(pq)

# human vs Gemini on the 320 rows
po = sum(x == y for x, y in zip(hg, gg)) / len(hg)
ch, cg = Counter(hg), Counter(gg)
pe = sum(ch[c] * cg[c] for c in L) / len(hg) ** 2
k = (po - pe) / (1 - pe)
bh = [x == 'correct' for x in hg]; bg = [x == 'correct' for x in gg]
pob = sum(x == y for x, y in zip(bh, bg)) / len(bh)
peb = (sum(bh) * sum(bg) + (len(bh) - sum(bh)) * (len(bg) - sum(bg))) / len(bh) ** 2
print(f'human vs Gemini (320 rows): 4-label agree {po:.3f} kappa {k:.3f}; correct-vs-not agree {pob:.3f} kappa {(pob - peb) / (1 - peb):.3f}')
print(f'final labels source: {Counter(v[2] for v in final.values())}')
for mode in ('gold', 'retrieved'):
    for b in 'ABC':
        c = Counter(r[f'D_vs_{b}'] for r in pq if r['evidence_mode'] == mode)
        print(mode, f'D vs {b}', dict(c))
