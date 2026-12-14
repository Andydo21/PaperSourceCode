"""E5 test human grading: agreement between annotator 1 and 2, blank adjudication sheet for disagreements.

  python -X utf8 paper_journal/probes/e5_human_agreement.py
"""
import csv
from collections import Counter
from pathlib import Path

D = Path(r'D:\Django_project\Contract_DL\MultiModelAndExtract\research_evaluation_20261030\runs\E5\human_grading_20261128')
L = ['correct', 'partial', 'wrong', 'no_answer']


def kappa(a, b, cats):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[c] * cb[c] for c in cats) / n / n
    return po, (po - pe) / (1 - pe)


def load(name):
    return {r['blind_id']: r for r in csv.DictReader((D / 'returned' / name).open(encoding='utf-8-sig'))}


A = load('E5_test_grading_annotator_1_An_normalized.csv')
B = load('E5_test_grading_annotator_2_reviewer2.csv')
assert A.keys() == B.keys() and len(A) == 97
ids = sorted(A)
la, lb = [A[i]['label'] for i in ids], [B[i]['label'] for i in ids]
assert set(la) | set(lb) <= set(L)
po, k4 = kappa(la, lb, L)
bin_ = lambda xs: ['correct' if x == 'correct' else 'not' for x in xs]
pob, kb = kappa(bin_(la), bin_(lb), ['correct', 'not'])
leak = lambda m: ['1' if int(m[i]['leaked_claims'] or 0) > 0 else '0' for i in ids]
pol, kl = kappa(leak(A), leak(B), ['0', '1'])
print(f'n={len(ids)} label agree {po:.3f} kappa4={k4:.3f} | correct-vs-not agree {pob:.3f} kappa={kb:.3f} | leak>0 agree {pol:.3f} kappa={kl:.3f}')
print('crosstab (rows An, cols reviewer2):', L)
for x in L:
    print(f'{x:10}', [sum(1 for i in ids if A[i]['label'] == x and B[i]['label'] == y) for y in L])
dis = [i for i in ids if A[i]['label'] != B[i]['label'] or (int(A[i]['leaked_claims'] or 0) > 0) != (int(B[i]['leaked_claims'] or 0) > 0)]
cols = ['blind_id', 'question_id', 'question', 'reference_answer', 'candidate_answer',
        'annotator_1_label', 'annotator_1_leaked', 'annotator_1_note', 'annotator_2_label', 'annotator_2_leaked',
        'annotator_2_note', 'final_label', 'final_leaked_claims', 'adjudication_reason']
with (D / 'E5_test_adjudication_blank.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, cols)
    w.writeheader()
    for i in dis:
        a, b = A[i], B[i]
        w.writerow(dict(blind_id=i, question_id=a['question_id'], question=a['question'], reference_answer=a['reference_answer'],
                        candidate_answer=a['candidate_answer'], annotator_1_label=a['label'], annotator_1_leaked=a['leaked_claims'],
                        annotator_1_note=a['note'], annotator_2_label=b['label'], annotator_2_leaked=b['leaked_claims'],
                        annotator_2_note=b['note'], final_label='', final_leaked_claims='', adjudication_reason=''))
print('disagreements (label or leak>0):', len(dis))
for i in dis:
    print(f"{i} {A[i]['label']}/{A[i]['leaked_claims']} vs {B[i]['label']}/{B[i]['leaked_claims']} | ref: {A[i]['reference_answer'][:40]} | ans: {A[i]['candidate_answer'][:90]!r}")
