"""Advisor deliverable for E7: two independent 232-row label files + one adjudication file, assembled from the three
human grading rounds (sample60, rest132, E5 test grading). No label is created here; every value is copied from a
returned annotator sheet or an adjudication sheet, and the round / adjudicator is kept per row.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e7_package232.py
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.exp_protocol import cohen_kappa  # noqa: E402

R = Path('research_evaluation_20261030/runs')
E7, E5G = R / 'E7', R / 'E5/human_grading_20261128'
OUT = E7 / 'final232'
key = json.loads((E7 / 'E7_blind_key.json').read_text(encoding='utf-8'))['key']
blank = {r['blind_id']: r for r in csv.DictReader((E7 / 'E7_annotator_1.csv').open(encoding='utf-8-sig'))}
rd = lambda p: {r['blind_id']: r for r in csv.DictReader(p.open(encoding='utf-8-sig'))}

src = {}  # blind_id -> (round, a1 row, a2 row, adj row or None, adjudicator)
for rnd, a, b, adj, who in (
        ('sample60', E7 / 'sample60/returned/E7_annotator_1_An_normalized.csv', E7 / 'sample60/returned/E7_annotator_2_reviewer2_normalized.csv',
         E7 / 'sample60/returned/E7_sample60_adjudication.csv', 'An + reviewer2 (joint discussion)'),
        ('rest132', E7 / 'rest132/returned/E7_rest132_annotator_1_An_normalized.csv', E7 / 'rest132/returned/E7_rest132_annotator_2_reviewer2.csv',
         E7 / 'rest132/returned/E7_rest132_adjudication.csv', 'Claude (AI) - not human')):
    A, B, J = rd(a), rd(b), rd(adj)
    for bid in A:
        src[bid] = (rnd, A[bid], B[bid], J.get(bid), who)
# E5 items: annotator sheets are keyed by E5 grading blind ids (G###); map through the scored raw results
gid = {}
for r in map(json.loads, (E5G / 'scored/E5_raw_results.jsonl').open(encoding='utf-8')):
    gid[(f"E5_{r['evidence_mode']}:{r['config_id']}", r['question_id'])] = r['human_blind_id']
EA, EB = rd(E5G / 'returned/E5_test_grading_annotator_1_An_normalized.csv'), rd(E5G / 'returned/E5_test_grading_annotator_2_reviewer2.csv')
EJ = rd(E5G / 'E5_test_adjudication.csv')
for bid, k in key.items():
    if k['source_run'] == 'E5' and bid not in src:
        g = gid[(k['config_id'], k['question_id'])]
        j = EJ.get(g)
        if j:
            j = dict(final_label=j['final_label'], adjudication_reason=j['adjudication_reason'])
        src[bid] = ('E5_grading:' + g, EA[g], EB[g], j, 'user (E5 adjudication; equals Claude suggestion 14/14)')
assert set(src) == set(key) and len(src) == 232

CNT = ['leaked_claims', 'missing_info_items', 'cited_claims_total', 'unsupported_citations']
base = ['blind_id', 'question_id', 'stratum', 'question', 'reference_answer', 'candidate_answer', 'citations']
for slot in (1, 2):
    with (OUT / f'E7_annotator_{slot}_{"An" if slot == 1 else "reviewer2"}_232.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, base + ['label'] + CNT + ['note', 'grading_round'])
        w.writeheader()
        for bid in sorted(src):
            rnd, a1, a2, _, _ = src[bid]
            r = a1 if slot == 1 else a2
            w.writerow({**{c: blank[bid][c] for c in base}, 'label': r['label'], **{c: r.get(c, '') for c in CNT},
                        'note': r.get('note', ''), 'grading_round': rnd})

l1, l2, rows = [], [], []
for bid in sorted(src):
    rnd, a1, a2, j, who = src[bid]
    agree = a1['label'] and a1['label'] == a2['label']
    if a1['label'] and a2['label']:
        l1.append(a1['label'])
        l2.append(a2['label'])
    if not agree:
        assert j and j['final_label'], bid
    rows.append(dict(blind_id=bid, grading_round=rnd, question_id=key[bid]['question_id'],
                     annotator_1_label=a1['label'], annotator_2_label=a2['label'],
                     final_label=a1['label'] if agree else j['final_label'],
                     adjudication_reason='' if agree else j['adjudication_reason'],
                     adjudicator='' if agree else who))
with (OUT / 'E7_adjudication_232.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, list(rows[0]))
    w.writeheader()
    w.writerows(rows)
n_dis = sum(1 for r in rows if r['adjudicator'])
k4 = cohen_kappa(l1, l2)
kb = cohen_kappa([x == 'correct' for x in l1], [x == 'correct' for x in l2])
po = sum(x == y for x, y in zip(l1, l2)) / len(l1)
fin = {r['blind_id']: r['label'] for r in csv.DictReader((OUT / 'E7_resolved_labels.csv').open(encoding='utf-8-sig'))}
mism = [r['blind_id'] for r in rows if r['final_label'] != fin[r['blind_id']]]
print(f'pooled 232: kappa n={len(l1)} agree {po:.3f} k4 {k4:.3f} kbin {kb:.3f}; disagreements {n_dis}; '
      f'by adjudicator {dict((w_, sum(r["adjudicator"] == w_ for r in rows)) for w_ in {r["adjudicator"] for r in rows if r["adjudicator"]})}; '
      f'final_label differs from E7_resolved_labels: {mism}')
