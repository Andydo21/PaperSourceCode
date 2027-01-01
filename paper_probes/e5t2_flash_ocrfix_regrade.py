"""Regrade run_gemini-3.5-flash_ocrfix with the protocol grader (2026-12-13 audit).
e5t2_ocrfix_rerun.sh set only GEMINI_GEN_MODEL=gemini-3.5-flash for the e5t2_run call, and GRADER_MODEL follows the
generator by default: 40 unique answers were graded by flash (not the protocol grader) and 150 rows were never graded and
got the fallback label no_answer ('empty_or_ungraded') although they hold an answer. This drops that cache and grades every
answer again with gemini-3.5-flash-lite through the runner's own grade() (same prompt, schema, max_tokens). Answers are
not regenerated. Backups: *_before_regrade_20261213.

  cd MultiModelAndExtract && GEMINI_API_KEY=... GEMINI_GRADER_MODEL=gemini-3.5-flash-lite \
  python -X utf8 ../paper_journal/probes/e5t2_flash_ocrfix_regrade.py
"""
import csv, json, os, shutil, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, os.getcwd())
assert os.environ.get('GEMINI_GRADER_MODEL') == 'gemini-3.5-flash-lite', 'protocol grader must be set explicitly'
from evaluation.runners import e5t2_run as t2
from evaluation.runners.e6_generate_gemini import GRADER_MODEL
assert GRADER_MODEL == 'gemini-3.5-flash-lite', GRADER_MODEL

OUT = t2.T2 / 'run_gemini-3.5-flash_ocrfix'
RAW, BG = OUT / 'E5_raw_results.jsonl', OUT / 'blind_grades.json'
first = not BG.with_name('blind_grades_before_regrade_20261213.json').exists()
for p in (RAW, BG):
    bak = p.with_name(p.stem + '_before_regrade_20261213' + p.suffix)
    if not bak.exists():
        shutil.copy(p, bak)
rows = [json.loads(l) for l in RAW.open(encoding='utf-8')]
before = Counter(r['grade'] for r in rows)
if first:
    BG.write_text('{}', encoding='utf-8')   # drop the flash-graded cache; later runs keep the flash-lite grades and fill gaps
qs = list(csv.DictReader((t2.T2 / 'frozen_20261213' / 'E5_questions.csv').open(encoding='utf-8-sig')))
rows = t2.grade(qs, rows, OUT)
assert not [r for r in rows if r['grade_rationale'] == 'empty_or_ungraded' and (r['final_answer'] or '').strip()], 'ungraded left'
with RAW.open('w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('before', dict(before), '\nafter ', dict(Counter(r['grade'] for r in rows)))
