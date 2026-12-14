"""Build runs/FINAL_20261128/final_verified_results.xlsx from the verified result files (no typed-in numbers
except the Conclusions sheet, which cites the source file of each number).

  python -X utf8 paper_journal/probes/build_final_verified_results.py
"""
import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

R = Path(r'D:\Django_project\Contract_DL\MultiModelAndExtract\research_evaluation_20261030\runs')
OUT = R / 'FINAL_20261128'
E5S = R / 'E5/human_grading_20261128/scored'

SHEETS = [  # sheet, source csv, note
    ('E5_summary_human', E5S / 'E5_summary.csv', 'E5 test, 40 q x 4 configs x 2 modes; labels = An+reviewer2 adjudicated; gold = reviewed E5_questions.csv'),
    ('E5_paired_per_q', E5S / 'E5_paired_per_question.csv', 'correct vs not; D_win = D correct and baseline not'),
    ('E5_gemini_old', R / 'E5/E5_test_summary_qwen7b.csv', 'SUPERSEDED: Gemini grades, old gold (LLM only, relabelled 2026-11-28)'),
    ('E6_evidence', R / 'E6/E6_summary.csv', 'required-evidence recall is objective (no grader); g4_vs_cfg_* = sign test G4 vs config; answer_accuracy = Gemini grades (LLM only)'),
    ('E6_answers_qwen', R / 'E6/E6_summary_qwen7b.csv', 'answer level, Gemini-graded (LLM only, not human-verified); grader checked on the E7 human sample'),
    ('E6_latency_live', R / 'E6_latency_audit_20261127/live/E6_latency_summary.csv', 'expansion only, reranker live, 5 runs x 50 q, ms per question'),
    ('E6_latency_cached', R / 'E6_latency_audit_20261127/cached/E6_latency_summary.csv', 'expansion only, reranker logits cached, ms per question'),
    ('E6_latency_e2e', R / 'E6_latency_e2e_20261128/E6_latency_summary.csv', 'incl. Qwen2.5-VL-7B generation on Kaggle vLLM via ngrok, 3 runs x 50 q'),
    ('E9_latency_cold', R / 'E9_latency_audit_20261127/E9_cold_runs_summary.csv', 'R2/R3 reference linking, 8 docs; uncertain_pairs=188 pairs, api_requests=HTTP calls; ms per run'),
]

CONCLUSIONS = [
    ('claim', 'status', 'evidence', 'source'),
    ('Graph expansion G4 retrieves required evidence better than seeds only (G0)', 'SUPPORTED',
     'recall 0.867 -> 0.950; 9 wins / 0 losses / 41 ties, sign p = 0.0039; all 9 are multi-source questions',
     'E6/E6_summary.csv'),
    ('G4 vs other expansion configs (G1-G3) on evidence recall', 'NOT SIGNIFICANT',
     'G1 4-0 p=0.125; G2 1-1 p=1.0; G3 4-0 p=0.125', 'E6/E6_summary.csv'),
    ('G4 gives more correct answers than G0..G3', 'NOT SUPPORTED',
     'strict acc G4 0.50 vs G0 0.40; McNemar p vs G4 >= 0.22 for all configs (Gemini-graded)', 'E6/E6_summary_qwen7b.csv'),
    ('Full Pods rendering beats flat / header-path / Markdown+breadcrumb on unseen tables (E5)', 'NOT SUPPORTED',
     'human-graded: gold 0.850 vs 0.825/0.825/0.825; retrieved 0.900 vs 0.875/0.825/0.900; D vs C 1-0 and 0-0, all p >= 0.25',
     'E5/human_grading_20261128/scored/E5_rescore_report.md'),
    ('Pods helps on merged / multi-level header tables (E5 subgroups)', 'NOT SUPPORTED (trend against)',
     'gold multi_level (n=8): B 0.75, C 0.50, D 0.50; D ALR 0.50 highest; retrieved: all equal', 'E5/human_grading_20261128/scored/E5_summary.csv'),
    ('E5 gold dataset verified by two independent people', 'PARTLY (re-review: answer kappa 0.76, fields kappa 0.50)',
     '60 q reviewed together by An and reviewer2, who co-designed the pipeline (answer + 6 tuple fields); identical sheets, no kappa, no outside reviewer. Sheet 2 was mislabelled reviewer2-misnamed (correction 2026-11-29). Independent re-review by reviewer2 2026-11-29 (v6 final, same rubric): answer correct/not kappa 0.76 (An 20 / reviewer2 27 not correct, 20 shared, 53/60 agree); field errors per question kappa 0.50 (An 4 / reviewer2 7, 3 shared); needs_* not comparable (reviewer2 none for all); reviewer2 had seen the reconciled sheet. 20 reference answers corrected; 6 field flags noted; scoring uses reference_answer only',
     'E5/human_review_20261128/, E5/E5_questions.csv'),
    ('Automatic (Gemini) grading is reliable enough to stand in for humans', 'SUPPORTED',
     'E5: human vs Gemini kappa 0.900 (4-label), 0.935 (binary), 320 rows; E7: kappa 0.846 (4-label), 0.905 (binary), 232 items',
     'E5_rescore_report.md; E7/final232/E7_final_report.md'),
    ('Human graders agree with each other', 'SUPPORTED (moderate-substantial)',
     'E7 pooled 232 (n=231): kappa 0.649 / 0.739; round 1 (60): 0.725 / 0.794; round 2 (131): 0.633 / 0.756; E5 (97 unique answers): 0.665 / 0.860 (4-label / binary)',
     'E7/final232/E7_adjudication_232.csv; E7 and E5 agreement reports'),
    ('E7 disagreements adjudicated by humans', 'PARTLY',
     '54 disagreements: 11 joint An+reviewer2, 12 E5 by author (= Claude suggestion 14/14), 31 round-2 by Claude (AI), not human-confirmed; conclusions unchanged with An-only or reviewer2-only labels',
     'E7/final232/E7_adjudication_232.csv; E7_final_report.md (Sensitivity)'),
    ('Pods (F) answers more accurately than flat (B) in E3 (50 paired questions)', 'NOT SIGNIFICANT (trend for F)',
     'MAIN (AI grader, Gemini blind): Qwen F 0.460 vs B 0.400, 10/7, McNemar p = 0.629. HUMAN check: F 0.460 vs B 0.340, 13/7, p = 0.263 (p >= 0.33 with An or reviewer2 labels for the 31 AI-adjudicated items); human ALR F 0.14 vs B 0.34; Gemini generator 2/1, p = 1.0',
     'E7/final232/E7_final_report.md'),
    ('G4 gives more correct answers than G2/G3 (E6, human-graded subset)', 'NOT SUPPORTED',
     'MAIN (AI, 50 q): G4 0.50 vs G0..G3 p >= 0.22; HUMAN check (18 pairs): G4 vs G2 6/4 p = 0.75, vs G3 3/2 p = 1.0', 'E6/E6_summary_qwen7b.csv; E7/final232/E7_final_report.md'),
    ('E6 latency: G4 is slower than G2 because of graph traversal', 'NOT SUPPORTED (corrected)',
     'G4 expansion 2744 ms of which reranker 2708 ms, traversal 2.3 ms; end-to-end G4 14,981 ms vs G2 21,164 ms (shorter prompt)',
     'E6_latency_audit_20261127/live, E6_latency_e2e_20261128'),
    ('E9: 188 LLM confirmation calls at ~0.2 ms each', 'CORRECTED',
     '188 = uncertain pairs; 189 HTTP requests per cold run; API 232 s/run; 0.2 ms was a warm-cache lookup',
     'E9_latency_audit_20261127/E9_cold_runs_summary.csv'),
]


def add_csv(wb, name, path, note):
    ws = wb.create_sheet(name)
    ws.append([f'source: {path.relative_to(R)}'])
    ws.append([note])
    ws['A1'].font = ws['A2'].font = Font(italic=True, color='666666')
    rows = list(csv.reader(path.open(encoding='utf-8-sig')))
    for i, row in enumerate(rows):
        ws.append([_num(v) for v in row])
        if i == 0:
            for c in ws[ws.max_row]:
                c.font = Font(bold=True)
    ws.freeze_panes = 'A4'
    return len(rows) - 1


def _num(v):
    try:
        return int(v) if v.strip().lstrip('-').isdigit() else float(v)
    except (ValueError, AttributeError):
        return v


def main():
    OUT.mkdir(exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = 'Conclusions'
    for r in CONCLUSIONS:
        ws.append(r)
    for c in ws[1]:
        c.font = Font(bold=True)
    for col, w in zip('ABCD', (60, 26, 90, 55)):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows():
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical='top')
    with (OUT / 'final_conclusions.csv').open('w', encoding='utf-8-sig', newline='') as f:
        csv.writer(f).writerows(CONCLUSIONS)
    for name, path, note in SHEETS:
        print(name, add_csv(wb, name, path, note))
    print('E7_final232_labels', add_csv(wb, 'E7_final232_labels', R / 'E7/final232/E7_resolved_labels.csv',
          'label_source: agreed / human_adjudicated / AI_adjudicated_not_human_confirmed (31 rest132 items) / E5 human'))
    e7f = wb.create_sheet('E7_final232_report')
    e7f.append(['source: E7/final232/E7_final_report.md (paper_journal/probes/e7_final232.py)'])
    for line in (R / 'E7/final232/E7_final_report.md').read_text(encoding='utf-8').splitlines():
        if line.startswith('|') and not set(line) <= set('|-: '):
            e7f.append([c.strip() for c in line.strip('|').split('|')])
        elif line.strip():
            e7f.append([line])
    e7 = wb.create_sheet('E7_human_sample60')
    e7.append(['source: E7/sample60/E7_agreement_report_human_sample60.md (full analysis in E7_sample60_analysis.ipynb)'])
    for line in (R / 'E7/sample60/E7_agreement_report_human_sample60.md').read_text(encoding='utf-8').splitlines():
        if line.startswith('|') and not set(line) <= set('|-: '):
            e7.append([c.strip() for c in line.strip('|').split('|')])
    wb.save(OUT / 'final_verified_results.xlsx')
    print(OUT / 'final_verified_results.xlsx')


if __name__ == '__main__':
    main()
