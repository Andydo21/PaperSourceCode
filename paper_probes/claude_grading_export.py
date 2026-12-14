"""Blind grading sheet for a second, independent LLM grader (Claude), disclosed as an LLM grader.
Each distinct model answer of repetition 0 gets an opaque id; the sheet shows no variant, evidence mode or Qwen label.
Usage (from MultiModelAndExtract): python -X utf8 ../paper_journal/probes/claude_grading_export.py <run_dir>
Writes <run_dir>/claude_grading_sheet.md and <run_dir>/claude_grading_key.json (id -> rows it stands for)."""
import json
import random
import sys
from pathlib import Path

run = Path(sys.argv[1])
frozen = Path('research_evaluation_20261030/frozen_20261030')
questions = {q['question_id']: q for q in map(json.loads, (frozen/'gold_questions.jsonl').open(encoding='utf-8'))}
rows = [json.loads(l) for l in (run/'questions.jsonl').open(encoding='utf-8')]
answers = {}
for r in rows:
    if r['repetition'] != 0 or not r.get('parsed_output'):
        continue
    text = r['parsed_output']['answer'].strip()
    answers.setdefault((r['question_id'], text), []).append(f"{r['question_id']}|{r['evidence_mode']}|{r['variant']}")
items = list(answers.items())
random.Random(20261122).shuffle(items)
key, by_question = {}, {}
for n, ((qid, text), refs) in enumerate(items):
    aid = f'X{n:03d}'
    key[aid] = refs
    by_question.setdefault(qid, []).append((aid, text))
lines = ['# Blind grading sheet (labels: correct / partial / wrong / no_answer, per GRADING_RUBRIC.md)', '']
for qid in sorted(by_question):
    q = questions[qid]
    lines += [f'## {qid}', 'QUESTION: ' + q['question'], 'REFERENCE: ' + q['reference_answer'],
              'GOLD FACTS: ' + json.dumps(q['ground_truth_tuples'], ensure_ascii=False), '']
    lines += [f'- **{aid}**: ' + ' '.join(text.split()) for aid, text in sorted(by_question[qid])] + ['']
(run/'claude_grading_sheet.md').write_text('\n'.join(lines), encoding='utf-8')
(run/'claude_grading_key.json').write_text(json.dumps(key, ensure_ascii=False, indent=0), encoding='utf-8')
print(len(rows), 'rows ->', len(items), 'distinct answers over', len(by_question), 'questions')
