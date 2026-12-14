"""Agreement between the Qwen judge and the blind Claude grades (claude_grading_export.py), per answer and per row.
Usage (from MultiModelAndExtract): python -X utf8 ../paper_journal/probes/claude_grading_compare.py <run_dir>
Writes <run_dir>/grader_disagreements.csv for the author's review (author fills author_label and author_note)."""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

run = Path(sys.argv[1])
frozen = Path('research_evaluation_20261030/frozen_20261030')
questions = {q['question_id']: q for q in map(json.loads, (frozen/'gold_questions.jsonl').open(encoding='utf-8'))}
rows = {r['record_sha256']: r for r in map(json.loads, (run/'questions.jsonl').open(encoding='utf-8'))}
qwen = {}
for j in map(json.loads, (run/'judgments.jsonl').open(encoding='utf-8')):
    r = rows[j['record_sha256_judged']]
    if r['repetition'] == 0:
        qwen[f"{r['question_id']}|{r['evidence_mode']}|{r['variant']}"] = (j['answer_label'], r)
claude = {k: v for k, v in json.loads((run/'claude_grades.json').read_text(encoding='utf-8')).items() if not k.startswith('_')}
key = json.loads((run/'claude_grading_key.json').read_text(encoding='utf-8'))
assert set(claude) == set(key), sorted(set(key) ^ set(claude))
LABELS = ['correct', 'partial', 'wrong', 'no_answer']


def kappa(pairs):
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(left[k] * right[k] for k in set(left) | set(right)) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else 1.0, po


per_row = []  # (ref, qwen, claude, aid)
for aid, refs in key.items():
    for ref in refs:
        per_row.append((ref, qwen[ref][0], claude[aid][0], aid))
per_answer = {aid: (Counter(qwen[ref][0] for ref in refs).most_common(1)[0][0], claude[aid][0]) for aid, refs in key.items()}
for name, pairs in (('answers (distinct)', list(per_answer.values())), ('rows (q x mode x variant)', [(q, c) for _, q, c, _ in per_row])):
    k4, p4 = kappa(pairs)
    k2, p2 = kappa([(q == 'correct', c == 'correct') for q, c in pairs])
    print(f'{name}: n={len(pairs)}  4-class agreement {p4:.3f} kappa {k4:.3f} | correct-vs-not agreement {p2:.3f} kappa {k2:.3f}')
print('confusion (rows, qwen -> claude):', dict(Counter((q, c) for _, q, c, _ in per_row if q != c)))
stratum = {qid: rows_[1].get('stratum') for qid, rows_ in ((k.split('|')[0], v) for k, v in qwen.items())}
acc = defaultdict(list)
for ref, q, c, _ in per_row:
    qid, mode, variant = ref.split('|')
    for group in ('all', stratum[qid]):
        acc[mode, group, variant, 'qwen'].append(q == 'correct')
        acc[mode, group, variant, 'claude'].append(c == 'correct')
print('accuracy (correct only) by grader:')
for mode in ('gold', 'retrieved'):
    for group in ('all', 'G1', 'G2', 'G3'):
        cells = [f"{v}:{g} {sum(acc[mode, group, v, g]) / len(acc[mode, group, v, g]):.3f}"
                 for v in ('A', 'E') for g in ('qwen', 'claude') if acc[mode, group, v, g]]
        print(f'  {mode:9} {group:3} n={len(acc[mode, group, "A", "qwen"])}  ' + '  '.join(cells))
with (run/'grader_disagreements.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f)
    w.writerow(['answer_id', 'rows', 'question_id', 'question', 'reference_answer', 'model_answer',
                'qwen_label', 'claude_label', 'claude_reason', 'author_label', 'author_note'])
    for aid, (q, c) in sorted(per_answer.items(), key=lambda x: key[x[0]][0]):
        if q != c:
            ref = key[aid][0]
            qid = ref.split('|')[0]
            w.writerow([aid, ' '.join(key[aid]), qid, questions[qid]['question'], questions[qid]['reference_answer'],
                        qwen[ref][1]['parsed_output']['answer'], q, c, claude[aid][1], '', ''])
print('disagreements written:', sum(q != c for q, c in per_answer.values()), 'answers ->', run/'grader_disagreements.csv')
