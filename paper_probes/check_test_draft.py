"""Check drafted test questions against the stored chunk text: short ids resolve, every number/code of the
reference answer appears in the text of the question's gold chunks, and the protocol fields are valid.
Usage (from MultiModelAndExtract, after `. scratch/host.env.sh`): $PY -X utf8 ../paper_journal/probes/check_test_draft.py"""
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django  # noqa: E402

django.setup()
from extraction.models import LayoutExtractionRun  # noqa: E402

DRAFTS = Path('../paper_journal/question_drafts')
key = json.loads((DRAFTS/'chunk_key.json').read_text(encoding='utf-8'))
questions = [json.loads(l) for l in (DRAFTS/'test_draft.jsonl').open(encoding='utf-8') if l.strip()]
texts = {}
for run_id in {key[s]['run_id'] for q in questions for s in q['gold_short'] if s in key}:
    for leaf in LayoutExtractionRun.objects.get(pk=run_id).structure['leaves']:
        texts[leaf['chunk_id']] = leaf['text']
ALLOWED = dict(difficulty={'easy', 'medium', 'hard'}, hops={'single', 'multi'}, stratum={'G1', 'G2', 'G3'},
               type={'text', 'table', 'figure_text', 'footnote_condition', 'comparison', 'cross_document'})
problems = 0
for q in questions:
    issues = [f'{k}={q[k]}' for k, values in ALLOWED.items() if q[k] not in values]
    missing = [s for s in q['gold_short'] + q['required_short'] if s not in key]
    if missing:
        issues.append(f'unknown ids {missing}')
    if q['hops'] == 'multi' and len(q['required_short']) < 2 or q['hops'] == 'single' and len(q['required_short']) != 1:
        issues.append('hops does not match required chunks')
    gold = ' '.join(texts.get(key[s]['chunk_id'], '') for s in q['gold_short'] if s in key)
    flat = re.sub(r'\s+', '', gold).replace(',', '')
    for atom in re.findall(r'\d[\d.,]*\d|\d', q['reference_answer']):
        if atom.replace(',', '').replace(' ', '') not in flat:
            issues.append(f'"{atom}" not in gold text')
    if issues:
        problems += 1
        print(q['question_id'], '; '.join(issues))
print(len(questions), 'questions,', problems, 'with issues |',
      dict(Counter(q['difficulty'] for q in questions)), dict(Counter(q['hops'] for q in questions)),
      dict(Counter(q['stratum'] for q in questions)))
