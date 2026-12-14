"""Export the E3 outputs (Qwen run, Gemini replay, human labels, R3) into paper_journal/output_E3_<date>/ + zip.

python -X utf8 paper_journal/probes/export_e3_package.py
"""
import csv
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT/'MultiModelAndExtract'/'research_evaluation_20261030'/'runs'
OUT = ROOT/'paper_journal'/'output_E3_2026-12-06'

COPY = {
    '1_E3_qwen7b': [RUNS/'E3'/f for f in ('E3_summary.csv', 'E3_per_question.csv', 'E3_grading_sheet.csv',
                    'E3_grading_sheet_gemini_blind.csv', 'E3_gemini_blind_summary.json', 'answers.jsonl',
                    'evidence.jsonl', 'manifest.json')],
    '2_E3_gemini35': [RUNS/'E3_gemini35'/f for f in ('E3_summary.csv', 'E3_per_question.csv', 'E3_gemini35_blind_review.csv',
                      'E3_gemini35_grading_sheet_blind.csv', 'E3_gemini35_blind_summary.json', 'blind_grades.json',
                      'blind_key.json', 'answers.jsonl')],
    '4_R3_G4_end_to_end': [RUNS/'R3'/f for f in ('R3_summary.csv', 'R3_per_question.csv', 'R3_blind_grades.json',
                           'R3_evidence.jsonl', 'answers.jsonl', 'manifest.json')]
                          + [RUNS/'R3'/'human'/f for f in ('R3_annotator_sheet.csv', 'R3_blind_key.json',
                             'R3_check_gemini.html', 'R3_check_gemini_returned.csv')],
}

if OUT.exists():
    shutil.rmtree(OUT)
for sub, files in COPY.items():
    (OUT/sub).mkdir(parents=True)
    for f in files:
        shutil.copy2(f, OUT/sub/f.name)

# 3: human labels of the E3 answers, taken from the E7 two-annotator grading
E7 = RUNS/'E7'
key = json.loads((E7/'E7_blind_key.json').read_text(encoding='utf-8'))['key']
adj = {r['blind_id']: r for r in csv.DictReader(open(E7/'final232'/'E7_adjudication_232.csv', encoding='utf-8-sig'))}
rows = []
for bid, k in key.items():
    if k['source_run'].startswith('E3_'):
        a = adj[bid]
        rows.append(dict(source_run=k['source_run'], question_id=k['question_id'], stratum=k['stratum'], arm=k['arm'],
                         blind_id=bid, annotator_1_label=a['annotator_1_label'], annotator_2_label=a['annotator_2_label'],
                         final_label=a['final_label'], llm_grade=k['llm_grade']))
rows.sort(key=lambda r: (r['source_run'], r['question_id'], r['arm']))
assert sum(r['source_run'] == 'E3_qwen7b' for r in rows) == 100
(OUT/'3_E3_human_labels').mkdir()
with open(OUT/'3_E3_human_labels'/'E3_human_labels.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
shutil.copy2(Path(__file__).with_name('r1_e3_human_ci.py'), OUT/'3_E3_human_labels'/'r1_e3_human_ci.py')

qwen = [r for r in rows if r['source_run'] == 'E3_qwen7b']
for arm in 'FB':
    print(arm, sum(r['final_label'] == 'correct' for r in qwen if r['arm'] == arm), '/ 50 human correct')
print(len(rows), 'E3 human rows ->', OUT)
