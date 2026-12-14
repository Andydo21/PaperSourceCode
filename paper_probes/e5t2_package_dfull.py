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
            r = {**r, 'final_label': s['label'][(r['config_id'], r['question_id'])]}
            r.pop('grade', None); r.pop('grade_rationale', None)  # auto labels only; final_label is the one used
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
            current[(GEN[name], mode, r['config_id'], r['question_id'])] = norm(r['final_answer'])
    assert len(s['rows']) == 300, (name, len(s['rows']))
    shutil.copy(E5T2 / s['d_source'], OUT / 'predictions' / ('D_source_' + fn))  # untouched Full Pods run file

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
assert all(r['used_in_final_table'] == 'yes' for r in rows if r['grading_set'] == B.FULL_GOLD)
with open(OUT / 'blind_id_mapping.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
d_old = sum(r['format'] == 'D' and r['used_in_final_table'] == 'no' for r in rows)
print(len(rows), 'mapping rows;', d_old, 'graded D answers not in final table (old D / earlier sampling)')

fr = OUT / 'final_results'; fr.mkdir(exist_ok=True)
for p in (E5T2 / 'final_results_20261212').iterdir():
    if p.suffix in ('.csv', '.md', '.json', '.py'): shutil.copy(p, fr / p.name)
shutil.copytree(E5T2 / B.FULL_GOLD, OUT / 'fullpods_gold_grading', dirs_exist_ok=True)  # key + 31 human labels
