"""E7 multi-LLM evaluation + deterministic verification (advisor checklist item 1).

Graders (both blind: they see question, reference, evidence excerpt, answer, citations; never config/arm/generator):
  LLM1 = Gemini (E7_neon_blind_grades.csv, existing run, Google family)
  LLM2 = Claude Sonnet subagents (llm2_sonnet/grades_batch_*.json, Anthropic family)
Generators: Qwen2.5-VL-7B (206 items) and Gemini 3.5 flash-lite (26 E3_gemini35 items -> LLM1 is the same vendor family there; flagged).

Deterministic checks against the reference answer and the gold evidence excerpt (no LLM):
  num_recall   share of numbers in the reference that appear in the answer (thousand separators and decimal commas normalised)
  unit_recall  share of units written next to a reference number that appear in the answer
  cite_valid   share of cited S-ids that exist in the gold evidence excerpt; cite_none = answer cites nothing
Fixed adjudication rule, written before looking at the disagreements:
  1. LLM1 == LLM2 -> that label (source llm_agree).
  2. otherwise the two labels are ordered correct > partial > wrong > no_answer;
     det_pass (num_recall == 1 and unit_recall == 1) -> the higher label, else the lower label (source rule_det_pass / rule_det_fail).
Human labels (An, reviewer2, their adjudication) are never changed; they are only compared.

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e7_multi_llm.py
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.exp_protocol import bootstrap_ci, cohen_kappa, exact_mcnemar  # noqa: E402

E7 = Path('research_evaluation_20261030/runs/E7')
OUT = E7 / 'multi_llm'
LABELS = ('correct', 'partial', 'wrong', 'no_answer')
RANK = {l: i for i, l in enumerate(reversed(LABELS))}  # no_answer 0 < wrong 1 < partial 2 < correct 3

key = json.loads((E7 / 'E7_blind_key.json').read_text(encoding='utf-8'))['key']
items = {r['blind_id']: r for r in csv.DictReader((E7 / 'E7_blind_answers.csv').open(encoding='utf-8-sig'))}
g1 = {r['blind_id']: r for r in csv.DictReader((E7 / 'E7_neon_blind_grades.csv').open(encoding='utf-8-sig'))}
g2 = {}
for b in range(1, 5):
    g2.update(json.loads((E7 / f'llm2_sonnet/grades_batch_{b}.json').read_text(encoding='utf-8')))
hum = {r['blind_id']: r for r in csv.DictReader((E7 / 'final232/E7_resolved_labels.csv').open(encoding='utf-8-sig'))}
adj = {r['blind_id']: r for r in csv.DictReader((E7 / 'rest132/returned/E7_rest132_adjudication.csv').open(encoding='utf-8-sig'))}
assert set(items) == set(g1) == set(g2) == set(hum) == set(key) and len(items) == 232
assert all(g1[b]['label'] in LABELS and g2[b]['label'] in LABELS for b in items)

NUM = re.compile(r'\d+(?:[.,]\d+)*')
UNIT = re.compile(r'(\d)\s*(°C|°/s|°|%|[kmMGnµμ]?(?:W|V|A|Hz|Ω|N|Nm|J|g|m|s|VA|Wh)|mm|cm|kg|lbs?|rpm|min|h|bar|MPa|dB|ms|axes|kVA)\b', re.U)


def nums(t):
    out = set()
    for n in NUM.findall(t or ''):
        n = re.sub(r'[.,](?=\d{3}\b)', '', n)  # 2,000 / 2.000 -> 2000
        out.add(n.replace(',', '.'))           # decimal comma -> dot
    return out


def det(b):
    it = items[b]
    ref, ans = it['reference_answer'], it['candidate_answer']
    rn, an = nums(ref), nums(ans)
    ru = {m[1].lower() for m in UNIT.findall(ref)}
    au = {m[1].lower() for m in UNIT.findall(ans)} | {w.lower() for w in re.findall(r'[^\W\d_]+|°C|°|%|Ω', ans)}
    ev_ids = set(re.findall(r'\[(S\d+)\]', it['source_evidence_excerpt']))
    cited = [c.strip() for c in re.split(r'[,;\s]+', it['citations']) if c.strip()]
    nr = len(rn & an) / len(rn) if rn else 1.0
    ur = len(ru & au) / len(ru) if ru else 1.0
    cv = sum(c in ev_ids for c in cited) / len(cited) if cited else None
    return dict(ref_numbers=len(rn), num_recall=round(nr, 3), ref_units=len(ru), unit_recall=round(ur, 3),
                cited=len(cited), cite_valid=round(cv, 3) if cv is not None else '', cite_none=int(not cited),
                det_pass=int(nr == 1 and ur == 1))


# self-check of the number normaliser
assert nums('2,000 W hoặc 2.000 W, 2,5 kV') == {'2000', '2.5'}

rows = []
for b in sorted(items):
    k, h, a, c = key[b], hum[b], g1[b], g2[b]
    d = det(b)
    if a['label'] == c['label']:
        final, src = a['label'], 'llm_agree'
    else:
        hi, lo = sorted((a['label'], c['label']), key=RANK.get, reverse=True)
        final, src = (hi, 'rule_det_pass') if d['det_pass'] else (lo, 'rule_det_fail')
    rows.append(dict(blind_id=b, source_run=k['source_run'], config_id=k['config_id'], arm=k['arm'], question_id=k['question_id'],
                     stratum=k['stratum'], generator=k['generator'], grader_independent_of_generator='both' if 'gemini' not in k['generator'].lower() else 'LLM2 only',
                     llm1_gemini=a['label'], llm2_sonnet=c['label'], llm_disagree=int(a['label'] != c['label']), **d,
                     final_label=final, final_source=src,
                     llm1_leaked=a['leaked_claims'], llm1_cited=a['cited_claims_total'], llm1_unsup=a['unsupported_citations'],
                     llm2_leaked=c['leaked_claims'], llm2_cited=c['cited_claims_total'], llm2_unsup=c['unsupported_citations'],
                     human_label=h['label'], human_label_source=h['label_source'],
                     claude_adjudicated_before=int(b in adj and h['label_source'].startswith('AI_adjudicated')),
                     llm2_note=c['note']))
OUT.mkdir(exist_ok=True)
with (OUT / 'E7_multi_llm_labels.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, list(rows[0]))
    w.writeheader()
    w.writerows(rows)

ok = lambda l: l == 'correct'
k4 = lambda x, y: cohen_kappa([r[x] for r in rows], [r[y] for r in rows])
kb = lambda x, y: cohen_kappa([ok(r[x]) for r in rows], [ok(r[y]) for r in rows])
agr = lambda x, y, rs=rows: sum(r[x] == r[y] for r in rs) / len(rs)
L = ['# E7: two-LLM blind evaluation with deterministic verification (232 items)', '',
     'AI-only result. Graders: LLM1 flagship Gemini, logged as Gemini Neon (Google, file E7_neon_blind_grades.csv), LLM2 Claude Sonnet subagents (Anthropic); both blind to configuration, arm and generator.',
     'Human labels (An, reviewer2) are kept unchanged and used only as a reference. Nothing here is human-verified.',
     f"Generator: Qwen2.5-VL-7B for {sum(r['grader_independent_of_generator'] == 'both' for r in rows)} items; Gemini 3.5 flash-lite for "
     f"{sum(r['grader_independent_of_generator'] != 'both' for r in rows)} items (E3_gemini35), where only LLM2 is from a different vendor family than the generator.",
     'Limitation: Claude (same family as LLM2) adjudicated 31 human disagreements earlier; LLM2 did not see those labels.', '',
     '## Agreement', '', '| pair | n | agreement | kappa 4-label | kappa correct-vs-not |', '|---|---|---|---|---|']
for x, y, name in (('llm1_gemini', 'llm2_sonnet', 'LLM1 vs LLM2 (inter-LLM)'), ('llm1_gemini', 'human_label', 'LLM1 vs human final'),
                   ('llm2_sonnet', 'human_label', 'LLM2 vs human final'), ('final_label', 'human_label', 'LLM final (rule) vs human final')):
    L.append(f'| {name} | 232 | {agr(x, y):.3f} | {k4(x, y):.3f} | {kb(x, y):.3f} |')
dis = [r for r in rows if r['llm_disagree']]
L += ['', f"LLM disagreements: {len(dis)}/232 ({Counter((r['llm1_gemini'], r['llm2_sonnet']) for r in dis).most_common(6)}); "
      f"resolved by rule: {dict(Counter(r['final_source'] for r in dis))}. Every disagreement is listed in `E7_llm_disagreements.csv`.",
      f"Deterministic checks: det_pass {sum(r['det_pass'] for r in rows)}/232; answers citing nothing {sum(r['cite_none'] for r in rows)}; "
      f"answers with a cited id outside the gold excerpt {sum(r['cite_valid'] != '' and r['cite_valid'] < 1 for r in rows)}.",
      f"Among items both LLMs call correct: det_pass {sum(r['det_pass'] for r in rows if r['final_source'] == 'llm_agree' and r['final_label'] == 'correct')}/"
      f"{sum(1 for r in rows if r['final_source'] == 'llm_agree' and r['final_label'] == 'correct')} (the rest are flagged for review in the CSV).", '']

# 31 items Claude adjudicated before + E7_120
A1 = {r['blind_id']: r for r in csv.DictReader((E7 / 'rest132/returned/E7_rest132_annotator_1_An_normalized.csv').open(encoding='utf-8-sig'))}
B1 = {r['blind_id']: r for r in csv.DictReader((E7 / 'rest132/returned/E7_rest132_annotator_2_reviewer2.csv').open(encoding='utf-8-sig'))}
re31 = [r for r in rows if r['claude_adjudicated_before']]
L += ['## Re-check of the 31 Claude-adjudicated items and E7_120', '',
      f"Items: {len(re31)}. Old adjudication (Claude) = new two-LLM rule label on {sum(r['human_label'] == r['final_label'] for r in re31)}/{len(re31)}; "
      f"new label equals An on {sum(A1[r['blind_id']]['label'] == r['final_label'] for r in re31)}, reviewer2 on {sum(B1[r['blind_id']]['label'] == r['final_label'] for r in re31)}. "
      'Original labels are kept; the comparison is in `E7_recheck_31_and_E7_120.csv`.', '']
with (OUT / 'E7_recheck_31_and_E7_120.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, ['blind_id', 'An', 'reviewer2', 'claude_adjudication', 'llm1_gemini', 'llm2_sonnet', 'det_pass', 'two_llm_rule_label', 'final_source', 'changed'])
    w.writeheader()
    for r in re31:
        b = r['blind_id']
        w.writerow(dict(blind_id=b, An=A1[b]['label'], reviewer2=B1[b]['label'], claude_adjudication=r['human_label'], llm1_gemini=r['llm1_gemini'],
                        llm2_sonnet=r['llm2_sonnet'], det_pass=r['det_pass'], two_llm_rule_label=r['final_label'], final_source=r['final_source'],
                        changed=int(r['final_label'] != r['human_label'])))
with (OUT / 'E7_llm_disagreements.csv').open('w', encoding='utf-8-sig', newline='') as f:
    cols = ['blind_id', 'config_id', 'llm1_gemini', 'llm2_sonnet', 'num_recall', 'unit_recall', 'det_pass', 'final_label', 'final_source', 'human_label', 'llm2_note']
    w = csv.DictWriter(f, cols, extrasaction='ignore')
    w.writeheader()
    w.writerows(dis)


def alr_cf(rs, p):
    alr = sum(int(r[f'{p}_leaked'] or 0) > 0 for r in rs) / len(rs)
    cr = [r for r in rs if str(r[f'{p}_cited']).isdigit() and int(r[f'{p}_cited']) > 0 and int(r[f'{p}_unsup']) <= int(r[f'{p}_cited'])]
    tc = sum(int(r[f'{p}_cited']) for r in cr)
    return alr, (tc - sum(int(r[f'{p}_unsup']) for r in cr)) / tc if tc else float('nan')


by = defaultdict(list)
for r in rows:
    by[r['config_id']].append(r)
L += ['## Per configuration', '', 'Accuracy = share labelled correct. ALR = share of answers with >= 1 leaked claim. CF = 1 - unsupported / cited claims.', '',
      '| config | n | final acc [95% CI] | LLM1 acc | LLM2 acc | human acc | ALR LLM1 / LLM2 | CF LLM1 / LLM2 |', '|---|---|---|---|---|---|---|---|']
for c in sorted(by):
    rs = by[c]
    ci = bootstrap_ci([ok(r['final_label']) for r in rs])
    acc = lambda col: sum(ok(r[col]) for r in rs) / len(rs)
    (a1, c1), (a2, c2) = alr_cf(rs, 'llm1'), alr_cf(rs, 'llm2')
    L.append(f"| {c} | {len(rs)} | {ci['mean']:.3f} [{ci['low']:.3f}, {ci['high']:.3f}] | {acc('llm1_gemini'):.3f} | {acc('llm2_sonnet'):.3f} | "
             f"{acc('human_label'):.3f} | {a1:.2f} / {a2:.2f} | {c1:.2f} / {c2:.2f} |")
idx = {(r['source_run'], r['arm'], r['question_id']): r for r in rows}
L += ['', '## Paired tests (exact McNemar, correct vs not, same question)', '', '| comparison | pairs | final: a-only / b-only, p | LLM1 p | LLM2 p | human p |', '|---|---|---|---|---|---|']
for run, a, b in (('E3_qwen7b', 'F', 'B'), ('E3_gemini35', 'F', 'B'), ('E6', 'G4', 'G2'), ('E6', 'G4', 'G3'), ('E6', 'G3', 'G2')):
    qs = sorted({q for (s, x, q) in idx if s == run and x == a} & {q for (s, x, q) in idx if s == run and x == b})
    t = {col: exact_mcnemar([ok(idx[(run, a, q)][col]) for q in qs], [ok(idx[(run, b, q)][col]) for q in qs])
         for col in ('final_label', 'llm1_gemini', 'llm2_sonnet', 'human_label')}
    f_ = t['final_label']
    L.append(f"| {run} {a} vs {b} | {len(qs)} | {f_['a_only']} / {f_['b_only']}, p = {f_['p_value']:.3f} | {t['llm1_gemini']['p_value']:.3f} | "
             f"{t['llm2_sonnet']['p_value']:.3f} | {t['human_label']['p_value']:.3f} |")

# ---- Review of the items both LLMs call correct that fail the deterministic check (reviewer: Claude Opus, main session; AI, not human) ----
FLAG_REVIEW = {  # written after reading question, reference and answer of each flagged item
    'E7_014': ('condition_in_question', 'Answer "Class 5" omits "at <= 40%", but that condition is stated in the question itself.'),
    'E7_173': ('condition_in_question', 'Same question and answer as E7_014.'),
    'E7_017': ('number_in_question', 'Missing number is the old P/N 90987-02022 given in the question; the asked new P/N 90987-02028 is present.'),
    'E7_032': ('number_in_question', 'Same as E7_017.'),
    'E7_039': ('breakdown_not_asked', 'Answer gives 400 mm and 3 kg; only the "(200 + 200 mm)" breakdown is missing, which the question does not ask for.'),
    'E7_152': ('breakdown_not_asked', 'Identical answer to E7_039; the human labels differ (E7_039 partial, E7_152 correct).'),
    'E7_160': ('unit_conversion_not_asked', 'Answer 33.5 kg; only the imperial conversion "(73.9 lbs)" is missing.'),
}
flag = [r for r in rows if r['final_source'] == 'llm_agree' and r['final_label'] == 'correct' and not r['det_pass']]
assert {r['blind_id'] for r in flag} == set(FLAG_REVIEW), sorted(r['blind_id'] for r in flag)
with (OUT / 'E7_flagged_correct_det_fail.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, ['blind_id', 'question_id', 'config_id', 'question', 'reference_answer', 'candidate_answer', 'num_recall', 'unit_recall',
                           'llm1_gemini', 'llm2_sonnet', 'human_label', 'review_category', 'review_note', 'reviewer'])
    w.writeheader()
    for r in flag:
        it = items[r['blind_id']]
        w.writerow(dict(blind_id=r['blind_id'], question_id=r['question_id'], config_id=r['config_id'], question=it['question'],
                        reference_answer=it['reference_answer'], candidate_answer=it['candidate_answer'], num_recall=r['num_recall'],
                        unit_recall=r['unit_recall'], llm1_gemini=r['llm1_gemini'], llm2_sonnet=r['llm2_sonnet'], human_label=r['human_label'],
                        review_category=FLAG_REVIEW[r['blind_id']][0], review_note=FLAG_REVIEW[r['blind_id']][1], reviewer='Claude Opus (AI, main session)'))


def det_q(b):  # sensitivity variant (post hoc, not the primary rule): reference numbers already written in the question need not be repeated
    it = items[b]
    rn = nums(it['reference_answer']) - nums(it['question'])
    return int((len(rn & nums(it['candidate_answer'])) / len(rn) if rn else 1.0) == 1 and det(b)['unit_recall'] == 1)


def variant(r, how):
    a, c = r['llm1_gemini'], r['llm2_sonnet']
    if how == 'strict' and a == c == 'correct' and not r['det_pass']:
        return 'partial'
    if a == c:
        return a
    hi, lo = sorted((a, c), key=RANK.get, reverse=True)
    return hi if (det_q(r['blind_id']) if how == 'q_numbers_excluded' else r['det_pass']) else lo


L += ['## Items both LLMs call correct but the deterministic check fails', '',
      f"{len(flag)} items, reviewed one by one (`E7_flagged_correct_det_fail.csv`; reviewer: Claude Opus, AI). "
      f"Categories: {dict(Counter(v[0] for v in FLAG_REVIEW.values()))}. In every case the missing number is either already in the question, "
      'a breakdown or a unit conversion the question does not ask for, so none is a wrong value. '
      f"The human final label is not correct on {sum(r['human_label'] != 'correct' for r in flag)} of them "
      '(E7_014, E7_173: the human wanted the condition restated; E7_039 partial but the identical answer E7_152 correct: a human inconsistency).', '',
      'Sensitivity of the adjudication rule (the fixed rule stays primary):', '',
      '| rule | kappa 4-label vs human | kappa correct-vs-not vs human | labels changed vs fixed rule |', '|---|---|---|---|']
for how, name in (('fixed', 'fixed rule (primary)'), ('q_numbers_excluded', 'det ignores numbers already in the question (post hoc)'),
                  ('strict', 'det fail turns an agreed "correct" into partial')):
    lab = [variant(r, how) for r in rows]
    L.append(f"| {name} | {cohen_kappa(lab, [r['human_label'] for r in rows]):.3f} | "
             f"{cohen_kappa([ok(x) for x in lab], [ok(r['human_label']) for r in rows]):.3f} | {sum(x != r['final_label'] for x, r in zip(lab, rows))} |")
assert [variant(r, 'fixed') for r in rows] == [r['final_label'] for r in rows]

# ---- Deterministic subject / value / condition check against the gold tuples (auxiliary signal, never overrides a label) ----
gold_t = {json.loads(l)['question_id']: json.loads(l)['ground_truth_tuples']
          for l in Path('research_evaluation_20261030/frozen_20261030/gold_questions.jsonl').open(encoding='utf-8')}
e5q = {r['question_id']: r for r in csv.DictReader((E7.parent / 'E5/E5_questions.csv').open(encoding='utf-8-sig'))}
WORD = re.compile(r'[^\W_]+', re.U)


def leaves(v):
    if isinstance(v, dict):
        return [x for k in v.values() for x in leaves(k)]
    if isinstance(v, list):
        return [x for k in v for x in leaves(k)]
    return [] if v is None or isinstance(v, bool) else [str(v)]


def sav(b):
    """subject_ok: every model-code token of the subject (token with a digit, e.g. UR16e, LPH-040A1) is in the answer.
    value_ok: every numeric value leaf is in the answer's numbers and every short text leaf (<= 3 words) is a substring.
    cond_ok: numbers in the condition are in the answer, else >= half of the condition words are in question + answer.
    Attribute names are schema keys (e.g. 14mm_flat_seat_torque), not text, so they are not checked. Empty field -> n/a."""
    qid, ans, q = key[b]['question_id'], items[b]['candidate_answer'], items[b]['question']
    if qid in e5q:
        e = e5q[qid]
        T = [dict(subject=e['subject'], value=e['value'], condition=e['condition'])]
    else:
        T = gold_t[qid]
    low, an = ans.lower(), nums(ans)
    sub = [t.lower() for x in T for t in re.split(r'[\s/,()]+', x['subject'] or '') if re.search(r'\d', t)]
    vals = [v for x in T for v in leaves(x['value'])]
    vn = [v for v in vals if nums(v) and not re.search(r'[^\W\d_]{3,}', v)]
    vs = [v for v in vals if v not in vn and len(v.split()) <= 3]
    conds = [x['condition'] for x in T if x['condition']]
    cn = set().union(*(nums(c) for c in conds)) if conds else set()
    cw = {w.lower() for c in conds for w in WORD.findall(c) if not w.isdigit()}
    qa = {w.lower() for w in WORD.findall(q + ' ' + ans)}
    res = lambda xs, f: '' if not xs else int(all(f(x) for x in xs))
    s_ok = res(sub, lambda t: t in low)
    v_ok = res(vn + vs, lambda v: (nums(v) <= an) if v in vn else v.lower() in low)
    c_ok = '' if not conds else int(cn <= an) if cn else int(len(cw & qa) >= len(cw) / 2)
    return dict(subject_ok=s_ok, value_ok=v_ok, condition_ok=c_ok, sav_pass=int(all(x in ('', 1) for x in (s_ok, v_ok, c_ok))))


assert leaves({'a': [1, None], 'b': {'c': 'IP67', 'd': True}}) == ['1', 'IP67']
S = {r['blind_id']: sav(r['blind_id']) for r in rows}
with (OUT / 'E7_sav_condition_check.csv').open('w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, ['blind_id', 'question_id', 'config_id', 'subject_ok', 'value_ok', 'condition_ok', 'sav_pass', 'det_pass',
                           'llm1_gemini', 'llm2_sonnet', 'final_label', 'human_label'])
    w.writeheader()
    for r in rows:
        w.writerow(dict({k: r[k] for k in ('blind_id', 'question_id', 'config_id', 'det_pass', 'llm1_gemini', 'llm2_sonnet', 'final_label', 'human_label')}, **S[r['blind_id']]))
L += ['', '## Deterministic subject / value / condition check (gold tuples)', '',
      'Auxiliary signal only; it never changes a label. Tuples: frozen gold `ground_truth_tuples` (P### questions) and `E5_questions.csv` (E5 questions). '
      'Attribute names are schema keys, not text, so the attribute is not checked. n/a = field empty or not checkable.', '',
      '| field | checked | pass | pass rate |', '|---|---|---|---|']
for fld in ('subject_ok', 'value_ok', 'condition_ok', 'sav_pass'):
    xs = [S[b][fld] for b in S if S[b][fld] != '']
    L.append(f'| {fld} | {len(xs)} | {sum(xs)} | {sum(xs) / len(xs):.3f} |')
L += ['', '| human label | n | sav_pass | value_ok (checked) | condition_ok (checked) |', '|---|---|---|---|---|']
for lab in LABELS:
    rs = [r for r in rows if r['human_label'] == lab]
    if rs:
        f_ = lambda fld: f"{sum(S[r['blind_id']][fld] == 1 for r in rs)}/{sum(S[r['blind_id']][fld] != '' for r in rs)}"
        L.append(f"| {lab} | {len(rs)} | {sum(S[r['blind_id']]['sav_pass'] for r in rs) / len(rs):.3f} | {f_('value_ok')} | {f_('condition_ok')} |")
bad = [r for r in rows if r['final_label'] == 'correct' and not S[r['blind_id']]['sav_pass']]
L += ['', f"Rule label correct but sav_pass 0: {len(bad)} items ({', '.join(r['blind_id'] for r in bad)}); human label on them: "
      f"{dict(Counter(r['human_label'] for r in bad))}. Listed in `E7_sav_condition_check.csv`.", '']

# ---- Statistical tests for ALR and CF (per LLM grader, paired by question) ----
def cf_q(r, p):
    c, u = r[f'{p}_cited'], r[f'{p}_unsup']
    return 1 - int(u) / int(c) if str(c).isdigit() and int(c) > 0 and str(u).isdigit() and int(u) <= int(c) else None


L += ['## Statistical tests for ALR and CF', '',
      'ALR: exact McNemar on "answer has >= 1 leaked claim", paired by question. CF: per-question CF = 1 - unsupported/cited; '
      'mean paired difference (a - b) with a 95% bootstrap CI (2000 resamples), on questions where both answers cite something. '
      'Leak and citation counts come from each LLM grader; no human counted them.', '',
      '| comparison | grader | pairs | ALR a / b | leak a-only / b-only, p | CF pairs | CF a / b | CF diff [95% CI] |', '|---|---|---|---|---|---|---|---|']
for run, a, b in (('E3_qwen7b', 'F', 'B'), ('E3_gemini35', 'F', 'B'), ('E6', 'G4', 'G2'), ('E6', 'G4', 'G3'), ('E6', 'G3', 'G2')):
    qs = sorted({q for (s, x, q) in idx if s == run and x == a} & {q for (s, x, q) in idx if s == run and x == b})
    for p, name in (('llm1', 'LLM1'), ('llm2', 'LLM2')):
        la = [int(idx[(run, a, q)][f'{p}_leaked'] or 0) > 0 for q in qs]
        lb = [int(idx[(run, b, q)][f'{p}_leaked'] or 0) > 0 for q in qs]
        mc = exact_mcnemar(la, lb)
        pr = [(cf_q(idx[(run, a, q)], p), cf_q(idx[(run, b, q)], p)) for q in qs]
        pr = [(x, y) for x, y in pr if x is not None and y is not None]
        ci = bootstrap_ci([x - y for x, y in pr]) if pr else None
        cfs = f"{sum(x for x, _ in pr) / len(pr):.2f} / {sum(y for _, y in pr) / len(pr):.2f}" if pr else '-'
        L.append(f"| {run} {a} vs {b} | {name} | {len(qs)} | {sum(la) / len(qs):.2f} / {sum(lb) / len(qs):.2f} | "
                 f"{mc['a_only']} / {mc['b_only']}, p = {mc['p_value']:.3f} | {len(pr)} | {cfs} | "
                 + (f"{ci['mean']:+.3f} [{ci['low']:+.3f}, {ci['high']:+.3f}] |" if ci else '- |'))
(OUT / 'E7_multi_llm_report.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
print('\n'.join(L))
