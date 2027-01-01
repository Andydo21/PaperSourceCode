"""Build the E5T2 advisor package where every D is Full Pods (graph context).

predictions/<set>.jsonl: 300 rows (75 questions x A/B/C/D) exactly as used in the final table, with final_label.
blind_id_mapping.csv: every blind id of every grading round -> (generator, format, question), with
used_in_final_table = the graded answer is the one in the final table (old-D answers are marked no).
Run: python -I e5t2_package_dfull.py <out_dir>
"""
import csv, json, shutil, sys
from pathlib import Path

E5T2 = Path(r'D:\Django_project\Contract_DL\MultiModelAndExtract\research_evaluation_20261030\runs\E5T2')
sys.path.insert(0, str(E5T2 / 'final_results_20261212'))
import build_final_results as B  # noqa: E402

OUT = Path(sys.argv[1]); (OUT / 'predictions').mkdir(parents=True, exist_ok=True)
QWEN, LITE, FLASH = 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ', B.LITE, B.FLASH
GEN = {'Qwen Gold': QWEN, 'Qwen Retrieved': QWEN, 'Gemini Lite Gold': LITE, 'Gemini Lite Retrieved': LITE,
       'Gemini Flash Gold': FLASH, 'Gemini Flash Retrieved': FLASH}
NAMES = {'E5-A': 'Flat Text', 'E5-B': 'Flat Header-path', 'E5-C': 'Markdown Table + Breadcrumb', 'E5-D': 'Full Hierarchical Evidence Pods'}
FULL_D = ('fullpods_', 'corrected_qwen/')  # corrected_qwen = Qwen retrieved rerun with Full Pods D
norm = B.norm

current = {}  # (generator, mode, format, qid) -> answer in the final table
for name, (raw, mode, *_r) in B.SETS.items():
    s = B.load_set(name)
    assert any(s['d_source'].startswith(p) for p in FULL_D), f'{name}: D not from a Full Pods run: {s["d_source"]}'
    fn = name.lower().replace(' ', '_') + '.jsonl'
    with open(OUT / 'predictions' / fn, 'w', encoding='utf-8') as f:
        for r in sorted(s['rows'], key=lambda r: (r['question_id'], r['config_id'])):
            k = (r['config_id'], r['question_id'])
            r = {**r, 'L_label': s['L'][k], 'H_label': s['label'][k], 'final_label': s['label'][k], 'source_file': r.pop('_src')}
            r.pop('grade', None); r.pop('grade_rationale', None)  # L_label = protocol grader (Primary-L); H_label = final_label (Sensitivity-H)
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
            current[(GEN[name], mode, r['config_id'], r['question_id'])] = norm(r['final_answer'])
    assert len(s['rows']) == 300, (name, len(s['rows']))
    for i, src in enumerate(s['d_source'].split(' + ')):  # untouched Full Pods run files (base, _relink, _ocrfix reruns)
        shutil.copy(E5T2 / src, OUT / 'predictions' / (f'D_source{i or ""}_{Path(src).parent.name}_' + fn))

# grading rounds: folder -> (mode, generator fixed or None = named in key)
ROUNDS = {'qwen_gold_grading_20261211': ('gold', QWEN), 'qwen_retrieved_grading_20261211': ('retrieved', QWEN),
          'gemini_gold_grading_20261211': ('gold', None), 'independent_grading_20261211': ('retrieved', None)}
rows = []
def add(rnd, group, bid, mode, gen, fmt, qid, ans):
    rows.append({'blind_id': bid, 'grading_set': rnd, 'grader_group': group, 'question_id': qid, 'format': fmt[-1],
                 'format_config': fmt, 'format_name': NAMES[fmt], 'generator': gen, 'evidence_mode': mode,
                 'used_in_final_table': 'yes' if current.get((gen, mode, fmt, qid)) == norm(ans) else 'no', 'answer': ans})
for rnd, (mode, fixed) in ROUNDS.items():
    key = json.loads((E5T2 / rnd / 'key.json').read_text(encoding='utf-8'))
    by_text = {}
    for k, v in key['answers'].items():
        parts = k.split('|'); gen, fmt, qid = parts if len(parts) == 3 else [fixed] + parts
        by_text.setdefault((qid, norm(v[0])), []).append((gen, B.KEY_FMT.get(fmt, fmt)))
    for group in ('human', 'claude'):
        for bid, e in key.get(group, {}).items():
            hits = by_text.get((e['question_id'], norm(e['answer'])), [])
            assert hits, f'{rnd} {bid}: answer not in key'
            for gen, fmt in sorted(hits): add(rnd, group, bid, mode, gen, fmt, e['question_id'], e['answer'])
fk = json.loads((E5T2 / B.FULL_GOLD / 'key.json').read_text(encoding='utf-8'))['human']
for bid, e in fk.items():
    for gen in e['uses']: add(B.FULL_GOLD, 'human', bid, 'gold', gen, 'E5-D', e['question_id'], e['answer'])
# relink (D only, uses = set names) and OCR-fix (any format, uses = 'set|format') rounds
SET_OF = {v: k for k, v in B.SET_FILE.items()}
for bid, e in json.loads((E5T2 / B.RELINK / 'key.json').read_text(encoding='utf-8'))['human'].items():
    for u in e['uses']:
        add(B.RELINK, 'human', bid, B.SETS[SET_OF[u]][1], GEN[SET_OF[u]], 'E5-D', e['question_id'], e['answer'])
for bid, e in B.ok_key.items():
    for u in e['uses']:
        st, fmt = u.split('|')
        add(B.OCRFIX, 'human', bid, B.SETS[SET_OF[st]][1], GEN[SET_OF[st]], fmt, e['question_id'], e['answer'])
assert all(r['used_in_final_table'] == 'yes' for r in rows if r['grading_set'] == B.OCRFIX)
with open(OUT / 'blind_id_mapping.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
d_old = sum(r['format'] == 'D' and r['used_in_final_table'] == 'no' for r in rows)
print(len(rows), 'mapping rows;', d_old, 'graded D answers not in final table (old D / earlier sampling)')

fr = OUT / 'final_results'; fr.mkdir(exist_ok=True)
for p in (E5T2 / 'final_results_20261212').iterdir():
    if p.suffix in ('.csv', '.md', '.json', '.py') and '_before_' not in p.name: shutil.copy(p, fr / p.name)
shutil.copytree(E5T2 / 'final_results_20261212' / 'before_ocrfix_human', fr / 'before_ocrfix_human', dirs_exist_ok=True)
# the advisor asked for these two names (2026-12-12): same content as the final tables
shutil.copy(fr / 'E5T2_final_paired_tests.csv', OUT / 'E5T2_tests.csv')
shutil.copy(fr / 'E5T2_final_accuracy_tokens.csv', OUT / 'E5_summary.csv')
shutil.copytree(E5T2 / B.FULL_GOLD, OUT / 'fullpods_gold_grading', dirs_exist_ok=True)  # key + 31 human labels
for rnd in (B.RELINK, B.OCRFIX, B.FINAL):  # key + human labels of the relink, OCR-fix and final rounds
    shutil.copytree(E5T2 / rnd, OUT / rnd, dirs_exist_ok=True, ignore=shutil.ignore_patterns('superseded'))
shutil.copytree(E5T2 / 'frozen_20261213', OUT / 'frozen_20261213', dirs_exist_ok=True)  # amended freeze

# ---- 2026-12-13 audit additions ----
shutil.copytree(E5T2 / 'frozen_20261128', OUT / 'frozen_20261128', dirs_exist_ok=True)  # first freeze
fr = OUT / 'final_results'; fr.mkdir(exist_ok=True)
for p in (E5T2 / 'final_results_20261212').iterdir():
    if p.suffix in ('.csv', '.md', '.json', '.py') and '_before_' not in p.name: shutil.copy(p, fr / p.name)
shutil.copytree(E5T2 / 'final_results_20261212' / 'before_ocrfix_human', fr / 'before_ocrfix_human', dirs_exist_ok=True)
shutil.copytree(E5T2 / 'final_results_20261212' / 'audit', OUT / 'audit', dirs_exist_ok=True)
# the two names the advisor asked for (2026-12-12): Primary-L and Sensitivity-H rows in one file each
for name, (h, l) in {'E5T2_tests.csv': ('E5T2_final_paired_tests.csv', 'E5T2_final_paired_tests_L.csv'),
                     'E5_summary.csv': ('E5T2_final_accuracy_tokens.csv', 'E5T2_final_accuracy_tokens_L.csv')}.items():
    rows = [{'analysis': 'Primary-L (protocol grader)', **r} for r in B.read_csv(fr / l)] + \
           [{'analysis': 'Sensitivity-H (final human-adjudicated)', **r} for r in B.read_csv(fr / h)]
    with open(OUT / name, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
# reproduce/: the raw inputs every table needs (traced, probes/e5t2_reproduce_inputs.txt), the scripts and the template
PROBES = Path(__file__).resolve().parent
RP = OUT / 'reproduce'
for rel in (PROBES / 'e5t2_reproduce_inputs.txt').read_text(encoding='utf-8').split():
    (RP / 'E5T2' / rel).parent.mkdir(parents=True, exist_ok=True); shutil.copy(E5T2 / rel, RP / 'E5T2' / rel)
(RP / 'scripts').mkdir(exist_ok=True)
for f in ('e5t2_fill_workbook.py', 'e5t2_ocrfix_auto_only.py'): shutil.copy(PROBES / f, RP / 'scripts' / f)
shutil.copy(PROBES.parent.parent / 'E5T2_Final_Results_Technical_Template.xlsx', RP / 'E5T2_Final_Results_Technical_Template.xlsx')
shutil.copy(PROBES / 'e5t2_reproduce_all.py', RP / 'reproduce_all.py')
print('audit additions copied')
