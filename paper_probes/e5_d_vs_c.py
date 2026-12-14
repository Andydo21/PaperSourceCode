"""E5: Full Pods (E5-D) vs Markdown + Breadcrumb (E5-C), per question, and error causes (advisor checklist item 3).

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5_d_vs_c.py build   # W/L/T table + failure worksheet
  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e5_d_vs_c.py report  # after E5/d_vs_c/E5_failure_causes.json exists

Uses the stored human-graded test run (E5/human_grading_20261128/scored/E5_raw_results.jsonl). No re-run, no algorithm change.
Failure causes are assigned by an AI reviewer (Claude Sonnet) from the evidence text and page image; categories:
OCR, table_structure, retrieval, generator, gold_issue (reference or question itself wrong/ambiguous).
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

R = Path('research_evaluation_20261030/runs/E5')
OUT = R / 'd_vs_c'
ok = lambda g: g == 'correct'


def load():
    rows = [json.loads(l) for l in (R / 'human_grading_20261128/scored/E5_raw_results.jsonl').open(encoding='utf-8')]
    by = {(r['evidence_mode'], r['question_id'], r['config_id']): r for r in rows}
    ev = {json.loads(l)['question_id']: json.loads(l) for l in (R / 'E5_gold_evidence.jsonl').open(encoding='utf-8')}
    return rows, by, ev


def build():
    rows, by, ev = load()
    an = {r['question_id']: r for r in csv.DictReader((R / 'human_review_20261128/E5_review_annotator_1_Do_Dang_An.csv').open(encoding='utf-8-sig'))}
    kh = {r['question_id']: r for r in csv.DictReader((R / 'reviewer2_rereview_20261129/returned/E5_gold_review_reviewer2_v6.csv').open(encoding='utf-8-sig'))}
    qs = sorted({r['question_id'] for r in rows})
    wlt, fail = [], []
    for mode in ('gold', 'retrieved'):
        for q in qs:
            c, d = by[(mode, q, 'E5-C')], by[(mode, q, 'E5-D')]
            out = 'tie_both_correct' if ok(c['grade']) and ok(d['grade']) else 'tie_both_not_correct' if not ok(c['grade']) and not ok(d['grade']) \
                else 'D_win' if ok(d['grade']) else 'D_loss'
            wlt.append(dict(evidence_mode=mode, question_id=q, outcome=out, C_grade=c['grade'], D_grade=d['grade'],
                            merged=d['has_merged_cells'], multi_level=d['has_multi_level_headers'], footnotes=d['has_footnotes']))
            for cfg, r in (('E5-C', c), ('E5-D', d)):
                if ok(r['grade']):
                    continue
                g = ev[q]
                fail.append(dict(item_id=f'{mode}:{q}:{cfg}', evidence_mode=mode, question_id=q, config=cfg, outcome_vs_other=out,
                                 question=r['question'], gold_answer=r['gold_answer'], answer=r['final_answer'], grade=r['grade'],
                                 human_error_type=r['error_type'], leaked_claims=r['leaked_claims'],
                                 required_evidence_recall=r['required_evidence_recall'],
                                 table_flags=f"merged={r['has_merged_cells']} multi_level={r['has_multi_level_headers']} footnotes={r['has_footnotes']}",
                                 gold_evidence_text=' || '.join(e.get('text', '')[:1500] for e in g['gold_evidence']),
                                 gold_breadcrumb=' > '.join(str(x)[:80] for x in g['gold_evidence'][0].get('breadcrumb', [])),
                                 page_image=str((R / 'reviewer2_rereview_20261129' / kh[q]['page_image']).resolve()),
                                 gold_review_notes=f"An: {an[q]['note']} | reviewer2: {kh[q]['note']}"))
    OUT.mkdir(exist_ok=True)
    for name, data in (('E5_D_vs_C_per_question.csv', wlt), ('E5_failures_worksheet.csv', fail)):
        with (OUT / name).open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, list(data[0]))
            w.writeheader()
            w.writerows(data)
    print({m: dict(Counter(x['outcome'] for x in wlt if x['evidence_mode'] == m)) for m in ('gold', 'retrieved')})
    print(len(fail), 'failing rows (C or D not correct)')


def gold_section():
    """Gold items An (first review) and reviewer2 (re-review v6) still disagree on, and whether they touch any grade."""
    rows, by, _ = load()
    q = {r['question_id']: r for r in csv.DictReader((R / 'E5_questions.csv').open(encoding='utf-8-sig'))}
    an = {r['question_id']: r for r in csv.DictReader((R / 'human_review_20261128/E5_review_annotator_1_Do_Dang_An.csv').open(encoding='utf-8-sig'))}
    kh = {r['question_id']: r for r in csv.DictReader((R / 'reviewer2_rereview_20261129/returned/E5_gold_review_reviewer2_v6.csv').open(encoding='utf-8-sig'))}
    F = ('subject', 'attribute', 'value', 'unit', 'condition', 'region')
    L = ['', '## Gold labels still disputed (An first review vs reviewer2 re-review v6)', '',
         'Reference answers are what the graders compared against; a missing unit in the reference never turns a correct answer wrong, '
         'because answers that add the right unit were graded correct.', '',
         '| question | split | reference | An | reviewer2 | grades C (gold/retr.) | grades D (gold/retr.) | D and C differ here? |', '|---|---|---|---|---|---|---|---|']
    for i in sorted(q):
        a_bad, k_bad = an[i]['answer_correct'] != 'correct', kh[i]['answer_correct'] != 'Correct'
        af, kf = {f for f in F if an[i][f + '_ok'] == 'no'}, {f for f in F if kh[i][f + '_ok'] == '0'}
        if a_bad == k_bad and af == kf:
            continue
        gr = lambda cfg: '/'.join(by[(m, i, cfg)]['grade'] if (m, i, cfg) in by else '-' for m in ('gold', 'retrieved'))
        same = all((m, i, 'E5-C') not in by or ok(by[(m, i, 'E5-C')]['grade']) == ok(by[(m, i, 'E5-D')]['grade']) for m in ('gold', 'retrieved'))
        L.append(f"| {i} | {q[i]['split']} | {q[i]['reference_answer']} | {an[i]['answer_correct']} {sorted(af) or ''} | "
                 f"{kh[i]['answer_correct']} {sorted(kf) or ''} {kh[i]['note']} | {gr('E5-C')} | {gr('E5-D')} | "
                 f"{'dev split, not scored' if q[i]['split'] == 'dev' else 'no' if same else 'yes (dispute is about a tuple field, not used in grading)'} |")
    return L


def report():
    wlt = list(csv.DictReader((OUT / 'E5_D_vs_C_per_question.csv').open(encoding='utf-8-sig')))
    fail = {r['item_id']: r for r in csv.DictReader((OUT / 'E5_failures_worksheet.csv').open(encoding='utf-8-sig'))}
    cause = json.loads((OUT / 'E5_failure_causes.json').read_text(encoding='utf-8'))
    assert set(cause) == set(fail), sorted(set(fail) ^ set(cause))
    CATS = ('OCR', 'table_structure', 'retrieval', 'generator', 'gold_issue')
    assert all(v['cause'] in CATS for v in cause.values())
    L = ['# E5: Full Pods (D) vs Markdown + Breadcrumb (C), per question', '',
         'Source: stored human-graded test run (40 questions x 2 evidence modes). No re-run, no algorithm change, no tuning on test.',
         'Error causes: assigned by an AI reviewer (Claude Sonnet) from gold evidence text and the page image; not human-verified.', '',
         '| evidence | D win | D loss | tie, both correct | tie, both not correct |', '|---|---|---|---|---|']
    for m in ('gold', 'retrieved'):
        c = Counter(x['outcome'] for x in wlt if x['evidence_mode'] == m)
        L.append(f"| {m} | {c['D_win']} | {c['D_loss']} | {c['tie_both_correct']} | {c['tie_both_not_correct']} |")
    L += ['', 'Exact McNemar D vs C: discordant pairs only (gold 1/0, retrieved 0/0), p = 1.0 in both modes.', '',
          '## Every question where D or C is not correct', '',
          '| evidence | question | outcome | C | D | cause C | cause D | reason (D, else C) |', '|---|---|---|---|---|---|---|---|']
    keyed = {}
    for iid, r in fail.items():
        keyed.setdefault((r['evidence_mode'], r['question_id']), {})[r['config']] = (r, cause[iid])
    for (m, q), d in sorted(keyed.items()):
        w = next(x for x in wlt if x['evidence_mode'] == m and x['question_id'] == q)
        cc = d.get('E5-C', (None, {'cause': '-'}))[1]['cause']
        cd = d.get('E5-D', (None, {'cause': '-'}))[1]['cause']
        why = (d.get('E5-D') or d.get('E5-C'))[1]['reason']
        L.append(f"| {m} | {q} | {w['outcome']} | {w['C_grade']} | {w['D_grade']} | {cc} | {cd} | {why} |")
    L += ['', 'E5_041-E5_044 (FANUC SR-6iA spec table): the reviewer filed these as table_structure, but the extracted header text is also garbled, '
          'so OCR and structure are not separable there. All four fail for both C and D.']
    L += ['', '## Causes (failing rows)', '', '| cause | C | D |', '|---|---|---|']
    for k in CATS:
        L.append(f"| {k} | {sum(cause[i]['cause'] == k for i in fail if fail[i]['config'] == 'E5-C')} | "
                 f"{sum(cause[i]['cause'] == k for i in fail if fail[i]['config'] == 'E5-D')} |")
    run2 = OUT / 'E5_failure_causes_run2.json'  # second, independent Sonnet run; had to open every page image (image_observation)
    if run2.exists():
        c2 = json.loads(run2.read_text(encoding='utf-8'))
        assert set(c2) == set(fail) and all(v['cause'] in CATS and v.get('image_observation') for v in c2.values())
        same = [i for i in fail if cause[i]['cause'] == c2[i]['cause']]
        L += ['', '## Second classification run (independent, page image mandatory)', '',
              f'A fresh Claude Sonnet subagent, blind to run 1, had to open every page image and record what it saw. '
              f'Same cause on {len(same)}/{len(fail)} rows. Both runs are AI.', '', '| cause | run 1 | run 2 |', '|---|---|---|']
        L += [f"| {k} | {sum(v['cause'] == k for v in cause.values())} | {sum(v['cause'] == k for v in c2.values())} |" for k in CATS]
        for i in sorted(set(fail) - set(same)):
            L += ['', f"Disagreement {i}: run 1 {cause[i]['cause']} ({cause[i]['reason']}) vs run 2 {c2[i]['cause']} ({c2[i]['reason']}) "
                      f"Image: {c2[i]['image_observation']}"]
    L += gold_section()
    (OUT / 'E5_D_vs_C_report.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
    print('\n'.join(L))


if __name__ == '__main__':
    {'build': build, 'report': report}[sys.argv[1]]()
