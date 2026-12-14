"""Copy the verified deliverables into paper_journal/advisor_package_20261129/ (+ zip). Copies only; sources untouched.
The older advisor_package_20261128 is left as is.

  python -X utf8 paper_journal/probes/build_advisor_package_20261129.py
"""
import re
import shutil
from pathlib import Path

ROOT = Path(r'D:\Django_project\Contract_DL')
R = ROOT / 'MultiModelAndExtract/research_evaluation_20261030/runs'
PKG = ROOT / 'paper_journal/advisor_package'  # no date in names (user request)
FILES = {
    '1_E7_human_eval': [
        R / 'E7/final232/E7_annotator_1_An_232.csv', R / 'E7/final232/E7_annotator_2_reviewer2_232.csv',
        R / 'E7/final232/E7_adjudication_232.csv', R / 'E7/final232/E7_resolved_labels.csv',
        R / 'E7/final232/E7_final_report.md', R / 'E7/sample60/E7_agreement_report_human_sample60.md',
        R / 'E7/rest132/returned/E7_rest132_agreement.txt', R / 'E7/rest132/returned/E7_rest132_adjudication.csv',
        R / 'E7/sample60/returned/E7_sample60_adjudication.csv'],
    '2_E5_dataset_and_grading': [
        R / 'E5/E5_questions.csv', R / 'E5/E5_gold_evidence.jsonl',
        R / 'E5/human_grading_20261128/returned/E5_test_grading_annotator_1_An_normalized.csv',
        R / 'E5/human_grading_20261128/returned/E5_test_grading_annotator_2_reviewer2.csv',
        R / 'E5/human_grading_20261128/E5_test_adjudication.csv',
        R / 'E5/human_grading_20261128/E5_test_agreement_report_human.md',
        R / 'E5/human_grading_20261128/scored/E5_rescore_report.md',
        R / 'E5/human_grading_20261128/scored/E5_summary.csv',
        R / 'E5/human_grading_20261128/scored/E5_paired_per_question.csv',
        R / 'E5/human_grading_20261128/scored/E5_error_analysis.md',
        R / 'E5/human_grading_20261128/scored/E5_raw_results.jsonl',
        R / 'E5/reviewer2_rereview_20261129/E5_gold_An_vs_reviewer2.md',
        R / 'E5/reviewer2_rereview_20261129/returned/E5_gold_review_reviewer2_v6.csv'],
    '3_E6_E9_latency': [R / 'E6_E9_LATENCY_REPORT.md'],
    '4_tong_hop': [R / 'FINAL_20261128/final_verified_results.xlsx', R / 'FINAL_20261128/final_conclusions.csv',
                   R / 'FINAL_20261128/BAO_CAO_KET_LUAN.md'],
}
DIRS = {'2_E5_dataset_and_grading/human_review_20261128': R / 'E5/human_review_20261128',
        '3_E6_E9_latency/E6_latency_audit_20261127': R / 'E6_latency_audit_20261127',
        '3_E6_E9_latency/E6_latency_e2e_20261128': R / 'E6_latency_e2e_20261128',
        '3_E6_E9_latency/E9_latency_audit_20261127': R / 'E9_latency_audit_20261127'}

PKG.mkdir(exist_ok=True)
for c in PKG.iterdir():  # rebuilt from sources every time; holds copies only (root kept: Explorer may hold it open)
    shutil.rmtree(c) if c.is_dir() else c.unlink()
for sub, files in FILES.items():
    (PKG / sub).mkdir(parents=True, exist_ok=True)
    for f in files:
        shutil.copy2(f, PKG / sub / f.name)
for dst, src in DIRS.items():
    shutil.copytree(src, PKG / dst)
shutil.copy2(ROOT / 'paper_journal/advisor_package_README_20261129.md', PKG / 'README.md')

# Package copies carry no dates (user request): strip date suffixes from names and dates from prose (.md/.txt only).
# Data files (csv/jsonl/json/log/xlsx) are left byte-identical to the sources; seeds such as 20261128 are values, kept.
DATED = re.compile(r'_2026\d{4}([a-z]?)')
def undate(t):  # keep run letter: _20261128c -> _c; drop ISO dates written in prose
    t = DATED.sub(lambda m: '_' + m[1] if m[1] else '', t)
    return re.sub(r',? 2026-1\d-\d\d', '', re.sub(r' \(correction 2026-1\d-\d\d\)', '', t))
PROSE = [(' (29/11/2026)', ''), (' (28/11/2026, cập nhật E7 đủ 232 câu 29/11/2026)', ''), (' Nó thay cho gói ngày 28/11; gói cũ vẫn được giữ.', ''),
         ('lần duyệt 28/11', 'lần duyệt đầu'), ('đã xem bản thống nhất hôm 28/11', 'đã xem bản thống nhất của lần duyệt đầu'),
         ('Duyệt lại riêng (29/11)', 'Duyệt lại riêng'), (' (chốt 29/11)', ''), ('Ngày 28/11 đã đổi', 'Đã đổi'),
         (' (2026-11-28)', ''), ('của đợt audit 27–28/11 (FINDINGS_2026-11-27 §63 và addendum 1–3)', '(FINDINGS §63 và addendum 1–3)'),
         (' ngày 29/11/2026', ''), ('; on 2026-11-28 it was', '; it was'), (', 2026-11-29', ''), (', 2026-11-28', ''),
         (' 2026-11-29)', ')'), ('re-review v6 final, 2026-11-29', 're-review v6 final')]
for f in sorted(PKG.rglob('*'), key=lambda p: -len(p.parts)):  # deepest first so parent renames do not break child paths
    if f.is_file() and f.suffix in ('.md', '.txt'):
        t = f.read_text(encoding='utf-8')
        for a, b in PROSE:
            t = t.replace(a, b)
        f.write_text(undate(t), encoding='utf-8')
    if DATED.search(f.name):
        f.rename(f.with_name(undate(f.name)))
# summary files written by us (not raw data) get the same treatment
import csv, io, openpyxl
fc = PKG / '4_tong_hop/final_conclusions.csv'
fc.write_text(undate(fc.read_text(encoding='utf-8-sig')), encoding='utf-8-sig')
xp = PKG / '4_tong_hop/final_verified_results.xlsx'
wb = openpyxl.load_workbook(xp)
for ws in wb:
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str):
                c.value = undate(c.value)
wb.save(xp)
left = [str(f) for f in PKG.rglob('*') if f.suffix in ('.md', '.txt') and re.search(r'2026-1\d-\d\d|\d{1,2}/1[01]/2026|\d{1,2}/11|_2026\d{4}', f.read_text(encoding='utf-8'))]
assert not left and not any(DATED.search(f.name) for f in PKG.rglob('*')), left
z = shutil.make_archive(str(PKG), 'zip', PKG)
n = sum(1 for p in PKG.rglob('*') if p.is_file())
print(z, n, 'files', round(Path(z).stat().st_size / 1e6, 2), 'MB')
