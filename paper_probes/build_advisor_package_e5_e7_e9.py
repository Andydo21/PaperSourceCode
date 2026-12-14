"""Package for the advisor's E7/E9/E5 re-check checklist -> paper_journal/advisor_package_E5_E7_E9/ (+ .zip).
Copies only; sources untouched. No dates in names or prose (user request); raw data files are copied byte-identical.

  python -X utf8 paper_journal/probes/build_advisor_package_e5_e7_e9.py
"""
import re
import shutil
from pathlib import Path

ROOT = Path(r'D:\Django_project\Contract_DL')
MM = ROOT / 'MultiModelAndExtract'
R = MM / 'research_evaluation_20261030/runs'
P = ROOT / 'paper_journal/probes'
PKG = ROOT / 'paper_journal/advisor_package_E5_E7_E9'
E7, E9, E5 = R / 'E7', R / 'E9', R / 'E5'
FILES = {
    '1_E7': [E7 / 'multi_llm/E7_multi_llm_report.md', E7 / 'multi_llm/E7_multi_llm_labels.csv', E7 / 'multi_llm/E7_llm_disagreements.csv',
             E7 / 'multi_llm/E7_recheck_31_and_E7_120.csv', E7 / 'multi_llm/E7_flagged_correct_det_fail.csv',
             E7 / 'multi_llm/E7_sav_condition_check.csv', E7 / 'E7_blind_answers.csv', E7 / 'E7_blind_key.json',
             E7 / 'E7_neon_blind_grades.csv', E7 / 'final232/E7_annotator_1_An_232.csv', E7 / 'final232/E7_annotator_2_reviewer2_232.csv',
             E7 / 'final232/E7_adjudication_232.csv', E7 / 'final232/E7_resolved_labels.csv', E7 / 'final232/E7_final_report.md',
             E7 / 'rest132/MANIFEST.json', E7 / 'sample60/SAMPLE_MANIFEST.json'],
    '1_E7/llm2_sonnet': sorted((E7 / 'llm2_sonnet').glob('*')),
    '2_E9': [E9 / 'audit/E9_audit_report.md', E9 / 'audit/E9_metrics_audited.csv', E9 / 'audit/E9_audit_changes.csv',
             E9 / 'audit/E9_audit_verdicts.json', E9 / 'audit/E9_audit_worksheet.csv', E9 / 'audit/E9_audit_input_blind.csv',
             E9 / 'audit/E9_reference_gold_audited.jsonl', E9 / 'audit2/E9_audit2_report.md', E9 / 'audit2/E9_audit2_verdicts.json',
             E9 / 'audit2/E9_audit2_input_blind.csv', E9 / 'audit2/E9_audit1_vs_audit2_disagreements.csv', E9 / 'E9_reference_gold.jsonl', E9 / 'E9_metrics.csv',
             E9 / 'E9_link_predictions.jsonl', E9 / 'E9_live_blocks_and_spans.jsonl', E9 / 'E9_live_summary.md',
             R / 'E6_E9_LATENCY_REPORT.md', R / 'E9_latency_audit_20261127/E9_cold_runs_summary.csv',
             R / 'E9_latency_audit_20261127/E9_latency_summary.csv'],
    '3_E5': [E5 / 'd_vs_c/E5_D_vs_C_report.md', E5 / 'd_vs_c/E5_D_vs_C_per_question.csv', E5 / 'd_vs_c/E5_failures_worksheet.csv',
             E5 / 'd_vs_c/E5_failure_causes.json', E5 / 'd_vs_c/E5_failure_causes_run2.json', E5 / 'human_grading_20261128/scored/E5_raw_results.jsonl',
             E5 / 'human_grading_20261128/scored/E5_summary.csv', E5 / 'human_grading_20261128/scored/E5_paired_per_question.csv',
             E5 / 'human_grading_20261128/scored/E5_rescore_report.md', E5 / 'human_grading_20261128/E5_test_agreement_report_human.md',
             E5 / 'E5_questions.csv', E5 / 'E5_gold_evidence.jsonl', E5 / 'E5_corpus_plan.csv',
             E5 / 'human_review_20261128/E5_review_annotator_1_Do_Dang_An.csv',
             E5 / 'reviewer2_rereview_20261129/returned/E5_gold_review_reviewer2_v6.csv', E5 / 'reviewer2_rereview_20261129/E5_gold_An_vs_reviewer2.md'],
    '4_scripts': [P / 'e7_multi_llm.py', P / 'e9_audit.py', P / 'e9_audit2.py', P / 'e5_d_vs_c.py', P / 'e7_final232.py', P / 'e5_gold_reviewer2_vs_an.py',
                  P / 'ai_review_prompts.md', MM / 'evaluation/exp_protocol.py', MM / 'evaluation/runners/e9_reference_robustness.py',
                  MM / 'evaluation/runners/e7_human_eval.py', MM / 'evaluation/runners/e5_run_test_qwen.py'],
}
DIRS = {'2_E9/E9_latency_cold_runs/runs_1-3': R / 'E9_latency_audit_20261127/cold_runs',
        '2_E9/E9_latency_cold_runs/runs_4-5': R / 'E9_latency_audit_20261127/cold_runs_b'}

DATED = re.compile(r'_2026\d{4}([a-z]?)')


def undate(t):  # keep run letter: _20261128c -> _c; drop ISO / d/m dates written in prose
    t = t.replace('của đợt audit 27–28/11 (FINDINGS_2026-11-27 §63 và addendum 1–3)', '(FINDINGS §63 và addendum 1–3)')
    t = DATED.sub(lambda m: '_' + m[1] if m[1] else '', t)
    t = re.sub(r' \((?:\d{1,2}(?:–\d{1,2})?/1[01](?:/2026)?|2026-1\d-\d\d)\)', '', t)
    return re.sub(r',? 2026-1\d-\d\d', '', t)


assert undate('E7 (232 items), 2026-11-29 in E5/human_grading_20261128 run_20261128b (29/11/2026)') == 'E7 (232 items) in E5/human_grading run_b'

PKG.mkdir(exist_ok=True)
for c in PKG.iterdir():
    shutil.rmtree(c) if c.is_dir() else c.unlink()
for sub, files in FILES.items():
    (PKG / sub).mkdir(parents=True, exist_ok=True)
    for f in files:
        assert f.is_file(), f
        shutil.copy2(f, PKG / sub / undate(f.name))
for dst, src in DIRS.items():
    shutil.copytree(src, PKG / dst)
shutil.copy2(ROOT / 'paper_journal/advisor_report_E5_E7_E9.md', PKG / 'BAO_CAO.md')
for f in PKG.rglob('*'):  # prose and scripts only; data stays byte-identical
    if f.suffix == '.md':  # .py kept byte-identical: their paths must match the repo folders
        f.write_text(undate(f.read_text(encoding='utf-8')), encoding='utf-8')
left = [str(f) for f in PKG.rglob('*') if f.suffix == '.md' and re.search(r'2026-1\d-\d\d|\d{1,2}/11/2026|\b\d{1,2}/11\b|_2026\d{4}', f.read_text(encoding='utf-8'))]
assert not left and not any(DATED.search(f.name) for f in PKG.rglob('*')), left
z = shutil.make_archive(str(PKG), 'zip', PKG)
print(z, sum(1 for p in PKG.rglob('*') if p.is_file()), 'files', round(Path(z).stat().st_size / 1e6, 2), 'MB')
