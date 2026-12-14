"""Build the package for the advisor (2026-11-28): final_verified_results.xlsx, blank human-annotation workbooks
(E7 x2, E5 x2) and a folder + zip with the audit deliverables. Reads only; copies files, never edits run outputs.
Run from MultiModelAndExtract:  python -X utf8 ../paper_journal/probes/build_advisor_package.py"""
import csv, json, shutil, zipfile
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

R = Path('research_evaluation_20261030')
PKG = Path('../paper_journal/advisor_package_20261128')
if PKG.exists(): shutil.rmtree(PKG)
PKG.mkdir(parents=True)
HEAD = Font(bold=True); INPUT = PatternFill('solid', fgColor='FFF2CC')

def rows(p): return list(csv.DictReader(open(p, encoding='utf-8-sig')))

def sheet(wb, title, data, input_cols=(), choices=None):
    ws = wb.create_sheet(title[:31])
    cols = list(data[0])
    ws.append(cols)
    for c in ws[1]: c.font = HEAD
    for r in data: ws.append([r.get(c, '') for c in cols])
    ws.freeze_panes = 'A2'
    for i, c in enumerate(cols, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = min(60, max(10, len(c) + 2))
        if c in input_cols:
            ws.cell(1, i).fill = INPUT
            if choices and c in choices:
                dv = DataValidation(type='list', formula1='"' + ','.join(choices[c]) + '"', allow_blank=True)
                ws.add_data_validation(dv); dv.add(f'{ws.cell(2, i).coordinate}:{ws.cell(len(data) + 1, i).coordinate}')
    return ws

# 1. final_verified_results.xlsx
wb = Workbook(); wb.remove(wb.active)
src = {
    'final_results': R / 'audit_20261127/final_verified_results.csv',
    'E5_paired': R / 'runs/E5/audit_20261127/E5_test_paired_D_vs_ABC.csv',
    'E5_per_question': R / 'runs/E5/audit_20261127/E5_test_per_question_D_vs_ABC.csv',
    'E5_config_summary': R / 'runs/E5/audit_20261127/E5_test_config_summary.csv',
    'E5_field_audit': R / 'runs/E5/audit_20261127/E5_condition_region_flag_audit.csv',
    'E5_tuple_audit': R / 'runs/E5/audit_20261127/E5_source_audit_auto.csv',
    'E6_latency_live': R / 'runs/E6_latency_audit_20261127/live/E6_latency_summary.csv',
    'E6_latency_cached': R / 'runs/E6_latency_audit_20261127/cached/E6_latency_summary.csv',
    'E9_cold_runs': R / 'runs/E9_latency_audit_20261127/E9_cold_runs_summary.csv',
    'E9_all_runs_old_summary': R / 'runs/E9_latency_audit_20261127/E9_latency_summary.csv',
}
for name, p in src.items(): sheet(wb, name, rows(p))
wb.save(PKG / 'final_verified_results.xlsx')

# 2. Blank annotation workbooks: one per person, no AI label, no other annotator's label.
e7 = rows(R / 'runs/E7/E7_annotator_1.csv')
assert len(e7) == 232 and not any(r['label'].strip() for r in e7), 'E7 annotator sheet must be blank'
e7_inputs = ('label', 'leaked_claims', 'missing_info_items', 'unsupported_citations', 'cited_claims_total', 'note')
e5q = rows(R / 'runs/E5/E5_questions.csv')
gold = {r['question_id']: r for r in map(json.loads, open(R / 'runs/E5/E5_gold_evidence.jsonl', encoding='utf-8'))}
e5_inputs = ('subject_ok', 'attribute_ok', 'value_ok', 'unit_ok', 'condition_ok', 'source_region_ok', 'answer_ok',
             'merged_cells_ok', 'multi_level_headers_ok', 'footnote_needed', 'correction', 'note')
yn = ['yes', 'no']
for k in (1, 2):
    wb = Workbook(); wb.remove(wb.active)
    sheet(wb, 'E7_items', [{c: r[c] for c in r} for r in e7], e7_inputs,
          {'label': ['correct', 'partial', 'wrong', 'no_answer']})
    wb.save(PKG / f'E7_annotator_{k}.xlsx')
    data = []
    for q in e5q:
        ev = gold[q['question_id']]['gold_evidence']
        data.append(dict(question_id=q['question_id'], split=q['split'], document_id=q['document_id'],
                         page=';'.join(str(e.get('page')) for e in ev), region_bbox=';'.join(json.dumps(e.get('region')) for e in ev),
                         question=q['question'], reference_answer=q['reference_answer'], subject=q['subject'],
                         attribute=q['attribute'], value=q['value'], unit=q['unit'], condition=q['condition'],
                         source_region=q['source_region'], has_merged_cells=q['has_merged_cells'],
                         has_multi_level_headers=q['has_multi_level_headers'], has_footnotes=q['has_footnotes'],
                         gold_evidence_text=' || '.join((e.get('text') or '')[:1500] for e in ev),
                         **{c: '' for c in e5_inputs}))
    wb = Workbook(); wb.remove(wb.active)
    sheet(wb, 'E5_questions', data, e5_inputs, {c: yn for c in e5_inputs[:10]})
    wb.save(PKG / f'E5_annotator_{k}.xlsx')

# 3. Copy audit deliverables (originals stay in place).
copies = {
    'reports/CONCLUSIONS_supported_vs_not.md': R / 'audit_20261127/CONCLUSIONS_supported_vs_not.md',
    'reports/PAPER_FIX_LIST.md': R / 'audit_20261127/PAPER_FIX_LIST.md',
    'reports/final_verified_results.csv': R / 'audit_20261127/final_verified_results.csv',
    'reports/E7_PROVENANCE.md': R / 'runs/E7/E7_PROVENANCE.md',
    'reports/E5_AUDIT_REPORT.md': R / 'runs/E5/audit_20261127/E5_AUDIT_REPORT.md',
    'reports/FINDINGS_2026-11-27.md': Path('../paper_journal/FINDINGS_2026-11-27.md'),
}
for dst, s in copies.items():
    (PKG / dst).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(s, PKG / dst)
for d in ('runs/E5/audit_20261127', 'runs/E6_latency_audit_20261127', 'runs/E9_latency_audit_20261127'):
    shutil.copytree(R / d, PKG / 'logs' / Path(d).name if 'E5' not in d else PKG / 'logs/E5_audit_20261127')
shutil.copy2('../paper_journal/latex/main.pdf', PKG / 'paper_main_after_audit.pdf')
shutil.copy2(Path(__file__).with_name('advisor_package_README.md'), PKG / 'README.md')

with zipfile.ZipFile(PKG.with_suffix('.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
    for p in PKG.rglob('*'):
        if p.is_file(): z.write(p, p.relative_to(PKG.parent))
print('package:', PKG.resolve(), sum(1 for p in PKG.rglob('*') if p.is_file()), 'files')
