"""Online Resource 1, Table S15: paired bootstrap interval, exact McNemar p and document-level sign-flip p of the focused
E5T2 contrasts, from the per-answer labels. Run: python e5t2_focused_contrasts.py <runs/E5T2 folder>"""
import csv, itertools, sys
from collections import defaultdict
from math import comb
from pathlib import Path

import numpy as np

E5T2 = Path(sys.argv[1])
read = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig')))
DOC = {r['question_id']: r['document_id'] for r in read(E5T2 / 'frozen_20261213/E5_questions.csv')}
ROWS = read(E5T2 / 'final_results_20261212/audit/E5T2_labels_per_answer.csv')
CONTRASTS = [('Qwen Gold', 'L', 'B'), ('Qwen Gold', 'L', 'C'), ('Qwen Gold', 'H', 'B'), ('Qwen Gold', 'H', 'C'),
             ('Gemini Lite Retrieved', 'H', 'C'), ('Gemini Flash Retrieved', 'H', 'C')]


def mcnemar(b, c):
    return min(1.0, 2 * sum(comb(b + c, k) for k in range(min(b, c) + 1)) / 2 ** (b + c)) if b + c else 1.0


def sign_flip(by_doc):
    """Two-sided exact p over all sign assignments of the per-document summed differences."""
    obs = abs(sum(by_doc))
    flips = [abs(sum(s * d for s, d in zip(signs, by_doc))) >= obs for signs in itertools.product((1, -1), repeat=len(by_doc))]
    return sum(flips) / len(flips)


assert sign_flip([1, 1, 1]) == 0.25 and mcnemar(7, 0) == 0.015625
for name, lab, base in CONTRASTS:
    ok = {(r['format'][-1], r['question_id']): r[lab] == 'correct' for r in ROWS if r['set'] == name}
    diff = {q: ok['D', q] - ok[base, q] for q in sorted(DOC)}
    docs = defaultdict(int)
    for q, d in diff.items():
        docs[DOC[q]] += d
    v = np.array(list(diff.values()))
    boot = 100 * v[np.random.default_rng(20261213).integers(0, len(v), (2000, len(v)))].mean(1)
    lo, hi = np.percentile(boot, [2.5, 97.5]); b, c = int((v == 1).sum()), int((v == -1).sum())
    print(f'{name:24s} {lab} D-{base} diff {100 * v.mean():+.2f} CI [{lo:+.2f}, {hi:+.2f}] '
          f'pairs {b}/{c} McNemar {mcnemar(b, c):.4f} docs {len(docs)} p_doc {sign_flip(list(docs.values())):.3f}')
