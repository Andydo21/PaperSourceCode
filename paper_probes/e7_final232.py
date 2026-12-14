"""E7 full 232-item human evaluation: merge sample60 + rest132 + E5 human grades, then metrics and paired tests.

Label per item:
  sample60 / rest132: agreed label of An and reviewer2, else the adjudication final_label
    (sample60 adjudication = human; rest132 adjudication = Claude AI, not human-confirmed -> label_source says so).
  E5 items: human label from E5/human_grading_20261128 (matched on config, evidence mode, question_id).
Counts (leaked / cited / unsupported) follow annotator 1 (An), as in the sample60 report; E5 has leaked only (no CF).
CF excludes items with unsupported > cited (none expected after the page fix).

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e7_final232.py
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.exp_protocol import bootstrap_ci, cohen_kappa, exact_mcnemar  # noqa: E402

R = Path('research_evaluation_20261030/runs')
E7 = R / 'E7'
OUT = E7 / 'final232'
key = json.loads((E7 / 'E7_blind_key.json').read_text(encoding='utf-8'))['key']


def rd(p):
    return {r['blind_id']: r for r in csv.DictReader(p.open(encoding='utf-8-sig'))}


rounds = {
    'sample60': (rd(E7 / 'sample60/returned/E7_annotator_1_An_normalized.csv'),
                 rd(E7 / 'sample60/returned/E7_annotator_2_reviewer2_normalized.csv'),
                 rd(E7 / 'sample60/returned/E7_sample60_adjudication.csv'), 'human_adjudicated'),
    'rest132': (rd(E7 / 'rest132/returned/E7_rest132_annotator_1_An_normalized.csv'),
                rd(E7 / 'rest132/returned/E7_rest132_annotator_2_reviewer2.csv'),
                rd(E7 / 'rest132/returned/E7_rest132_adjudication.csv'), 'AI_adjudicated_not_human_confirmed'),
}
e5 = {}
for r in map(json.loads, (R / 'E5/human_grading_20261128/scored/E5_raw_results.jsonl').open(encoding='utf-8')):
    e5[(f"E5_{r['evidence_mode']}:{r['config_id']}", r['question_id'])] = r

rows, kap = [], {}
n = lambda v: int(v) if str(v).strip().isdigit() else None
for rnd, (A, B, ADJ, adj_src) in rounds.items():
    both = [b for b in A if A[b]['label'] and B[b]['label']]
    kap[rnd] = (len(both), sum(A[b]['label'] == B[b]['label'] for b in both) / len(both),
                cohen_kappa([A[b]['label'] for b in both], [B[b]['label'] for b in both]),
                cohen_kappa([A[b]['label'] == 'correct' for b in both], [B[b]['label'] == 'correct' for b in both]))
    for b, a in A.items():
        if a['label'] and a['label'] == B[b]['label']:
            lab, src = a['label'], 'agreed'
        else:
            lab, src = ADJ[b]['final_label'], adj_src
        assert lab in ('correct', 'partial', 'wrong', 'no_answer'), (b, lab)
        if rnd == 'rest132' and src != 'agreed' and ADJ[b].get('human_confirmed', '').strip():
            src = 'AI_suggested_human_confirmed'
        rows.append(dict(blind_id=b, round=rnd, label=lab, label_source=src, leaked=n(a['leaked_claims']),
                         cited=n(a['cited_claims_total']), unsup=n(a['unsupported_citations'])))
seen = {r['blind_id'] for r in rows}
e5_overlap = []  # E5 items also in sample60: keep the E7 label (same rubric, has counts), report agreement with E5 grade
for b, k in key.items():
    if k['source_run'] == 'E5' and b in seen:
        e5_overlap.append((b, next(r['label'] for r in rows if r['blind_id'] == b), e5[(k['config_id'], k['question_id'])]['grade']))
    elif k['source_run'] == 'E5':
        r = e5[(k['config_id'], k['question_id'])]
        rows.append(dict(blind_id=b, round='E5_human', label=r['grade'], label_source=r['grade_source'],
                         leaked=int(r['leaked_claims']), cited=None, unsup=None))
assert len(rows) == 232 and len({r['blind_id'] for r in rows}) == 232
for r in rows:
    r.update({k: key[r['blind_id']][k] for k in ('source_run', 'config_id', 'arm', 'question_id', 'stratum', 'llm_grade')})

OUT.mkdir(exist_ok=True)
cols = ['blind_id', 'round', 'source_run', 'config_id', 'arm', 'question_id', 'stratum', 'label', 'label_source',
        'leaked', 'cited', 'unsup', 'llm_grade']
with (OUT / 'E7_resolved_labels.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, cols)
    w.writeheader()
    w.writerows(sorted(rows, key=lambda r: r['blind_id']))


def metrics(rs):
    ci = bootstrap_ci([r['label'] == 'correct' for r in rs])
    alr = sum(r['leaked'] > 0 for r in rs if r['leaked'] is not None) / len(rs)
    cf_rows = [r for r in rs if r['cited'] and r['unsup'] is not None and r['unsup'] <= r['cited']]
    tc = sum(r['cited'] for r in cf_rows)
    cf = f"{(tc - sum(r['unsup'] for r in cf_rows)) / tc:.3f} ({len(cf_rows)})" if tc else 'n/a'
    return f"| {len(rs)} | {ci['mean']:.3f} [{ci['low']:.3f}, {ci['high']:.3f}] | {alr:.3f} | {cf} |"


L = ['# E7 full human evaluation (232 items), 2026-11-29', '',
     f"- Sources: sample60 + rest132 (An, reviewer2; blind) + E5 items from E5/human_grading_20261128. Script: paper_journal/probes/e7_final232.py",
     f"- Label sources (232): {dict(Counter(r['label_source'] for r in rows))}",
     '- **rest132 disagreements (31) were adjudicated by Claude (AI), not confirmed by a human** unless label_source says human_confirmed. E7_120: reviewer2 left the label blank (page bug), not reachable; label from adjudication.',
     '- Counts follow annotator 1 (An). E5 items have no citation counts (CF n/a).',
     f"- E5 items also in sample60 ({len(e5_overlap)}): E7 label kept; same label as the E5 human grade on {sum(a == b for _, a, b in e5_overlap)}/{len(e5_overlap)}.", '',
     '## Inter-annotator agreement (original labels, before adjudication)', '',
     '| Round | n | agreement | kappa 4-label | kappa correct-vs-not |', '|---|---|---|---|---|']
for rnd, (nn, po, k4, kb) in kap.items():
    L.append(f'| {rnd} | {nn} | {po:.3f} | {k4:.3f} | {kb:.3f} |')
hum = [r for r in rows if r['llm_grade'] in ('correct', 'partial', 'wrong', 'no_answer')]
L += ['', f"Human (final) vs LLM grader: agreement {sum(r['label'] == r['llm_grade'] for r in hum) / len(hum):.3f}, "
      f"kappa {cohen_kappa([r['label'] for r in hum], [r['llm_grade'] for r in hum]):.3f} (n={len(hum)}); "
      f"correct-vs-not kappa {cohen_kappa([r['label'] == 'correct' for r in hum], [r['llm_grade'] == 'correct' for r in hum]):.3f}",
      '', '## Per configuration (final labels)', '',
      '| config | n | Human strict acc [95% CI] | ALR | CF (items) |', '|---|---|---|---|---|',
      f"| ALL | {metrics(rows)[2:]}"]
by = defaultdict(list)
for r in rows:
    by[r['config_id']].append(r)
for c in sorted(by):
    L.append(f'| {c} {metrics(by[c])}')
by_s = defaultdict(list)
for r in rows:
    if r['source_run'] == 'E3_qwen7b':
        by_s[(r['arm'], r['stratum'])].append(r)
L += ['', '## E3 Qwen by stratum', '', '| arm, stratum | n | acc [95% CI] | ALR | CF |', '|---|---|---|---|---|']
for s in sorted(by_s):
    L.append(f'| {s[0]} {s[1]} {metrics(by_s[s])}')

L += ['', '## Paired tests (same question, correct vs not; exact McNemar, two-sided)', '']
idx = {(r['source_run'], r['arm'], r['question_id']): r for r in rows}


def paired(run, a, b, sub=None):
    qs = sorted({q for (s, ar, q) in idx if s == run and ar == a} & {q for (s, ar, q) in idx if s == run and ar == b})
    if sub:
        qs = [q for q in qs if idx[(run, a, q)]['stratum'] == sub]
    if not qs:
        return
    m = exact_mcnemar([idx[(run, a, q)]['label'] == 'correct' for q in qs], [idx[(run, b, q)]['label'] == 'correct' for q in qs])
    L.append(f"- {run} {a} vs {b}{' ' + sub if sub else ''}: n={len(qs)} pairs, {a}-only {m['a_only']}, {b}-only {m['b_only']}, p = {m['p_value']:.4f}")


paired('E3_qwen7b', 'F', 'B')
for s in ('G1', 'G2', 'G3'):
    paired('E3_qwen7b', 'F', 'B', s)
paired('E3_gemini35', 'F', 'B')
paired('E6', 'G4', 'G2')
paired('E6', 'G4', 'G3')
paired('E6', 'G3', 'G2')
L += ['', 'E5 paired tests use all 320 human-graded rows: see E5/human_grading_20261128/scored/E5_rescore_report.md.']
(OUT / 'E7_final_report.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
print('\n'.join(L))

# Sensitivity: rest132 disagreements resolved by An's or reviewer2's own label instead of the AI adjudication
A2, B2, ADJ2, _ = rounds['rest132']
S = ['', '## Sensitivity: rest132 AI-adjudicated items replaced by one annotator', '']
for who, src in (('An', A2), ('reviewer2', B2)):
    alt = {r['blind_id']: dict(r) for r in rows}
    for b in ADJ2:
        if src[b]['label']:
            alt[b]['label'] = src[b]['label']
    ix = {(r['source_run'], r['arm'], r['question_id']): r for r in alt.values()}
    for run, a, c in (('E3_qwen7b', 'F', 'B'), ('E6', 'G4', 'G2'), ('E6', 'G4', 'G3')):
        qs = sorted({q for (s, ar, q) in ix if s == run and ar == a} & {q for (s, ar, q) in ix if s == run and ar == c})
        m = exact_mcnemar([ix[(run, a, q)]['label'] == 'correct' for q in qs], [ix[(run, c, q)]['label'] == 'correct' for q in qs])
        acc = lambda arm: sum(ix[(run, arm, q)]['label'] == 'correct' for q in qs) / len(qs)
        S.append(f"- {who}: {run} {a} {acc(a):.3f} vs {c} {acc(c):.3f}; {a}-only {m['a_only']}, {c}-only {m['b_only']}, p = {m['p_value']:.4f}")
with (OUT / 'E7_final_report.md').open('a', encoding='utf-8') as f:
    f.write('\n'.join(S) + '\n')
print('\n'.join(S))

# Primary framing chosen by the user (2026-11-29): AI grader (Gemini, blind) = main result, humans = validation.
ok = lambda lab: lab == 'correct'
AI = ['## Main result: AI grader (Gemini, blind), validated by humans', '',
      'Each row: accuracy from the LLM grader on the same answers, with the human (final) accuracy beside it.', '',
      '| config | n | AI strict acc [95% CI] | Human strict acc | AI = human label |', '|---|---|---|---|---|']
for c in sorted(by):
    rs = by[c]
    ci = bootstrap_ci([ok(r['llm_grade']) for r in rs])
    AI.append(f"| {c} | {len(rs)} | {ci['mean']:.3f} [{ci['low']:.3f}, {ci['high']:.3f}] | "
              f"{sum(ok(r['label']) for r in rs) / len(rs):.3f} | {sum(r['label'] == r['llm_grade'] for r in rs)}/{len(rs)} |")
AI += ['', 'Paired tests on AI labels (exact McNemar):']
for run, a, c in (('E3_qwen7b', 'F', 'B'), ('E3_gemini35', 'F', 'B'), ('E6', 'G4', 'G2'), ('E6', 'G4', 'G3')):
    qs = sorted({q for (s, ar, q) in idx if s == run and ar == a} & {q for (s, ar, q) in idx if s == run and ar == c})
    m = exact_mcnemar([ok(idx[(run, a, q)]['llm_grade']) for q in qs], [ok(idx[(run, c, q)]['llm_grade']) for q in qs])
    AI.append(f"- {run} {a} vs {c}: n={len(qs)}, {a}-only {m['a_only']}, {c}-only {m['b_only']}, p = {m['p_value']:.4f}")
AI += ['- E6 on all 50 questions (AI labels): runs/E6/E6_summary_qwen7b.csv (G4 vs G0..G3, McNemar p >= 0.22).',
       f"- Validation: human vs AI kappa {cohen_kappa([r['label'] for r in hum], [r['llm_grade'] for r in hum]):.3f} (4-label), "
       f"{cohen_kappa([ok(r['label']) for r in hum], [ok(r['llm_grade']) for r in hum]):.3f} (correct vs not), n={len(hum)}; "
       'advisor-required Human Strict Accuracy and paired tests on human labels are in the sections below.', '']
rep = (OUT / 'E7_final_report.md').read_text(encoding='utf-8')
cut = rep.index('## Inter-annotator agreement')
(OUT / 'E7_final_report.md').write_text(rep[:cut] + '\n'.join(AI) + '\n' + rep[cut:], encoding='utf-8')
print('\n'.join(AI))
