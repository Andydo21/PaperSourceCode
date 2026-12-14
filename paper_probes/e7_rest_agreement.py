"""E7 round 2 (rest132): inter-annotator agreement An vs reviewer2 + blank adjudication sheet (same format as sample60).
Items where either annotator left the label blank are excluded from kappa and sent to adjudication.
Humans fill final_label / adjudication_reason; nothing is pre-filled.

  python -X utf8 paper_journal/probes/e7_rest_agreement.py
"""
import csv
from collections import Counter
from pathlib import Path

D = Path(r'D:\Django_project\Contract_DL\MultiModelAndExtract\research_evaluation_20261030\runs\E7\rest132\returned')
L = ['correct', 'partial', 'wrong', 'no_answer']


def kappa(a, b, cats):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return po, (po - pe) / (1 - pe)


def load(name):
    return {r['blind_id']: r for r in csv.DictReader((D / name).open(encoding='utf-8-sig'))}


A, B = load('E7_rest132_annotator_1_An_normalized.csv'), load('E7_rest132_annotator_2_reviewer2.csv')
assert set(A) == set(B) and len(A) == 132
both = [b for b in A if A[b]['label'] and B[b]['label']]
la, lb = [A[b]['label'] for b in both], [B[b]['label'] for b in both]
po, k4 = kappa(la, lb, L)
pob, kb = kappa([x == 'correct' for x in la], [x == 'correct' for x in lb], [True, False])
leak = lambda R: [int(R[b]['leaked_claims'] or 0) > 0 for b in both]
pol, kl = kappa(leak(A), leak(B), [True, False])
lines = [f'n={len(both)} (of 132; excluded blank label: {sorted(set(A) - set(both))})',
         f'4-label agree {po:.3f} kappa {k4:.3f} | correct-vs-not agree {pob:.3f} kappa {kb:.3f} | leak>0 agree {pol:.3f} kappa {kl:.3f}',
         'crosstab An -> reviewer2: ' + str(dict(Counter(zip(la, lb))))]
print('\n'.join(lines))
(D / 'E7_rest132_agreement.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')

cols = ['blind_id', 'question', 'candidate_answer', 'annotator_1_label', 'annotator_2_label', 'annotator_1_leaked',
        'annotator_2_leaked', 'annotator_1_note', 'annotator_2_note', 'final_label', 'adjudication_reason']
dis = [b for b in sorted(A) if A[b]['label'] != B[b]['label']]
with (D / 'E7_rest132_adjudication_blank.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, cols)
    w.writeheader()
    for b in dis:
        w.writerow(dict(blind_id=b, question=A[b]['question'], candidate_answer=A[b]['candidate_answer'],
                        annotator_1_label=A[b]['label'], annotator_2_label=B[b]['label'],
                        annotator_1_leaked=A[b]['leaked_claims'], annotator_2_leaked=B[b]['leaked_claims'],
                        annotator_1_note=A[b]['note'], annotator_2_note=B[b]['note'], final_label='', adjudication_reason=''))
print('disagreements', len(dis))
