"""E5 gold: reviewer2's independent re-review (v6 final, 2026-11-29) vs An's review sheet.

v6 (returned/E5_gold_review_reviewer2_v6.csv): answer_correct = Correct/Partial/Wrong/No Answer, *_ok 1/0, needs_* 1/0.
Regraded with the page rubric (unit must be in the answer). Supersedes v1 (edits only), v2 (answers all 1)
v3 (every cell 1), v4 (= v6 except E5_024, E5_057) and v5 (sent by mistake); all kept for the record.
An: answer_correct in {correct, partial}; *_ok in {yes, no}.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5_gold_reviewer2_vs_an.py
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.exp_protocol import cohen_kappa  # noqa: E402

E5 = Path('research_evaluation_20261030/runs/E5')
K = E5 / 'reviewer2_rereview_20261129'
an = {r['question_id']: r for r in csv.DictReader((E5 / 'human_review_20261128/E5_review_annotator_1_Do_Dang_An.csv').open(encoding='utf-8-sig'))}
kh = {r['question_id']: r for r in csv.DictReader((K / 'returned/E5_gold_review_reviewer2_v6.csv').open(encoding='utf-8-sig'))}
assert set(kh) == set(an) and len(kh) == 60
FIELDS = ('subject', 'attribute', 'value', 'unit', 'condition', 'region')
for r in kh.values():
    assert all(r[f + '_ok'] in ('0', '1') for f in FIELDS) and r['answer_correct'] in ('Correct', 'Partial', 'Wrong', 'No Answer'), r['question_id']
# reviewer2 also fixed some tuple cells in place (keeping *_ok = 1); an in-place fix means he judged the cell wrong.
T = {r['question_id']: r for r in csv.DictReader((K / 'E5_gold_review_reviewer2_BLANK.csv').open(encoding='utf-8-sig'))}
norm = lambda v: '' if v in ('None', 'NaN') else v.replace('\t', '\\t')  # template has a literal TAB where the source had '\theta'
EDITED = {q: {f for f in FIELDS[:5] if norm(T[q][f]) != norm(kh[q][f])} for q in kh}
k_bad = lambda q, f: kh[q][f + '_ok'] == '0' or f in EDITED[q]
qs = sorted(an)
L = ['# E5 gold: An vs reviewer2 (reviewer2 independent re-review v6 final, 2026-11-29)', '',
     'reviewer2 field = wrong if *_ok = 0 or he edited that cell in place (edited: ' + str({q: sorted(v) for q, v in EDITED.items() if v}) + ').', '',
     '| item | An: not ok | reviewer2: not ok | both | agreement | kappa |', '|---|---|---|---|---|---|']


def row(name, a, k):
    po = sum(x == y for x, y in zip(a, k)) / len(a)
    L.append(f'| {name} | {sum(a)} | {sum(k)} | {sum(x and y for x, y in zip(a, k))} | {po:.3f} | {cohen_kappa(a, k):.3f} |')


row('answer not Correct', [an[q]['answer_correct'] != 'correct' for q in qs], [kh[q]['answer_correct'] != 'Correct' for q in qs])
from collections import Counter
L.append(f"4-label: An {dict(Counter(an[q]['answer_correct'] for q in qs))} | reviewer2 {dict(Counter(kh[q]['answer_correct'] for q in qs))}; exact match {sum(an[q]['answer_correct'] == kh[q]['answer_correct'].lower() for q in qs)}/60")
for f in FIELDS:
    row(f'field {f}', [an[q][f + '_ok'] == 'no' for q in qs], [k_bad(q, f) for q in qs])
row('any field (per question)', [any(an[q][f + '_ok'] == 'no' for f in FIELDS) for q in qs],
    [any(k_bad(q, f) for f in FIELDS) for q in qs])
for n in ('needs_mc', 'needs_mlh', 'needs_fn', 'needs_none'):
    row(n, [an[q][n] == 'yes' for q in qs], [kh[q][n] == '1' for q in qs])
L += ['', 'Field disagreements:', '']
for q in qs:
    a = {f for f in FIELDS if an[q][f + '_ok'] == 'no'}
    k = {f for f in FIELDS if k_bad(q, f)}
    if a != k:
        L.append(f"- {q}: An {sorted(a) or '-'} | reviewer2 {sorted(k) or '-'} | reviewer2 note: {kh[q]['note']}")
L += ['', 'Answer disagreements:', '']
L += [f"- {q}: An {an[q]['answer_correct']} -> '{an[q]['corrected_answer']}' | reviewer2 {kh[q]['answer_correct']} -> '{kh[q]['corrected_answer']}'"
      for q in qs if (an[q]['answer_correct'] != 'correct') != (kh[q]['answer_correct'] != 'Correct')]
(K / 'E5_gold_An_vs_reviewer2.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
print('\n'.join(L))
