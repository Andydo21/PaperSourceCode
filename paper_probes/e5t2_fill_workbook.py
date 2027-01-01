"""Fill E5T2_Final_Results_Technical_Template.xlsx from the frozen E5T2 runs (all D = Full Pods).

Writes only input cells (keeps blue identifier cells and green formulas). Template rows C01-C08 = Primary/Secondary
analysis with L labels (protocol grader gemini-3.5-flash-lite, as registered); appended rows C01-H..C06-H = Sensitivity
analysis with H labels (auto -> Claude -> adjudicated An/reviewer2, build_final_results.load_set).
Run: python -I e5t2_fill_workbook.py <template.xlsx> <out.xlsx>   (E5T2_DIR = folder with the runs, default below)
"""
import csv, json, math, os, statistics as st, sys
from collections import Counter
from datetime import date
from pathlib import Path
import openpyxl
from openpyxl.formula.translate import Translator

E5T2 = Path(os.environ.get('E5T2_DIR', r'D:\Django_project\Contract_DL\MultiModelAndExtract\research_evaluation_20261030\runs\E5T2'))
sys.path.insert(0, str(E5T2 / 'final_results_20261212'))
import build_final_results as B  # noqa: E402

TPL, OUT = sys.argv[1], sys.argv[2]
QWEN, LITE, FLASH = 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ', B.LITE, B.FLASH
PKG = 'predictions/'
FMTS = ['E5-A', 'E5-B', 'E5-C', 'E5-D']
norm = B.norm
rows_of = lambda p: [json.loads(l) for l in open(E5T2 / p, encoding='utf-8')]


# config -> (set name or protocol tuple, mode, generator, status, run ids, prediction file)
CFG = {
    'C01': ('Qwen Gold', 'Gold', QWEN, 'Primary (pre-registered)', 'run_qwen (A-C); fullpods_gold_Qwen2.5-VL-7B-Instruct-AWQ (D)', PKG + 'qwen_gold.jsonl'),
    'C02': ('Qwen Retrieved', 'Retrieved (system comparison)', QWEN, 'Exploratory (post hoc)', 'corrected_qwen', PKG + 'qwen_retrieved.jsonl'),
    'C03': ('Gemini Lite Gold', 'Gold', LITE, 'Secondary (protocol)', 'run_gemini (A-C); fullpods_gold_gemini-3.5-flash-lite (D)', PKG + 'gemini_lite_gold.jsonl'),
    'C04': ('Gemini Lite Retrieved', 'Retrieved (system comparison)', LITE, 'Exploratory (post hoc)', 'seedbase_gemini-3.5-flash-lite (A-C); fullpods_gemini-3.5-flash-lite (D)', PKG + 'gemini_lite_retrieved.jsonl'),
    'C05': ('Gemini Flash Gold', 'Gold', FLASH, 'Secondary (protocol)', 'run_gemini-3.5-flash (A-C); fullpods_gold_gemini-3.5-flash (D)', PKG + 'gemini_flash_gold.jsonl'),
    'C06': ('Gemini Flash Retrieved', 'Retrieved (system comparison)', FLASH, 'Exploratory (post hoc)', 'seedbase_gemini-3.5-flash (A-C); fullpods_gemini-3.5-flash (D)', PKG + 'gemini_flash_retrieved.jsonl'),
    'C07': (B.PROTOCOL['C07'], 'Retrieved (protocol, same evidence)', LITE, 'Secondary (protocol)',
            'run_gemini retrieved (A-C); fullpods_gemini-3.5-flash-lite (D)', PKG + 'gemini_lite_retrieved_protocol_same_evidence.jsonl'),
    'C08': (B.PROTOCOL['C08'], 'Retrieved (protocol, same evidence)', FLASH, 'Secondary (protocol)',
            'run_gemini-3.5-flash retrieved (A-C); fullpods_gemini-3.5-flash (D)', PKG + 'gemini_flash_retrieved_protocol_same_evidence.jsonl'),
}
L_NOTE = 'Primary-L: labels = protocol grader (gemini-3.5-flash-lite) only, as registered'
H_NOTE = {'Gold': 'Sensitivity-H: final labels = flash-lite grader, replaced by adjudicated An/reviewer2 labels on graded answers and, on the 63 disputed answers, by the majority of An, reviewer2 and a third human annotator (review3, blind)',
          'Retrieved (system comparison)': 'Sensitivity-H: final labels = flash-lite grader (Claude for Gemini C/D), replaced by adjudicated An/reviewer2 labels on graded answers and, on the 63 disputed answers, by the majority of An, reviewer2 and a third human annotator (review3, blind)'}

data, MISSING = {}, {}   # cid -> (rows, labels); 'C01'..'C08' = L, 'C01-H'..'C06-H' = H
for cid, (src, *_r) in list(CFG.items()):
    if isinstance(src, str):
        s = B.load_set(src)
        data[cid] = (s['rows'], {k: v for k, v in s['L'].items() if v is not None})
        MISSING[cid] = sorted(k for k, v in s['L'].items() if v is None)   # no protocol-grader label: not inferred
        data[cid + '-H'] = (s['rows'], s['label']); MISSING[cid + '-H'] = []
        CFG[cid + '-H'] = CFG[cid]
    else:
        rows, label, MISSING[cid] = B.protocol_retrieved(*src)
        data[cid] = (rows, label)
LABELS_NOTE = lambda cid: H_NOTE[CFG[cid][1]] if cid.endswith('-H') else L_NOTE
STATUS = lambda cid: ('Sensitivity-H (' + CFG[cid][3] + ')') if cid.endswith('-H') else ('Primary-L (pre-registered)' if cid == 'C01' else CFG[cid][3] + ', L')
for cid, (rows, label) in list(data.items()):
    if cid in ('C07', 'C08'):  # per-question file for the protocol-retrieved configs (A-C retrieved + D Full Pods only)
        (Path(OUT).parent / 'predictions').mkdir(exist_ok=True)
        with open(Path(OUT).parent / CFG[cid][5], 'w', encoding='utf-8') as f:
            for r in sorted(rows, key=lambda r: (r['question_id'], r['config_id'])):
                r = {k: v for k, v in r.items() if k not in ('grade', 'grade_rationale', '_src')}
                f.write(json.dumps({**r, 'protocol_grader_label': label.get((r['config_id'], r['question_id']))}, ensure_ascii=False) + '\n')


def regions(cid, r):
    return len(r['evidence_ids'])   # logged, or reconstructed from the freeze the run read (checked in build_final_results)


def mcnemar(b, c): return B.mcnemar(b, c)


def newcombe(a, b, c, d):
    """Newcombe (1998) method 10: score CI for a paired difference of proportions (D - baseline), in pp."""
    n = a + b + c + d; p1, p2 = (a + b) / n, (a + c) / n
    l1, u1 = B.wilson(a + b, n); l2, u2 = B.wilson(a + c, n)
    den = math.sqrt((a + b) * (c + d) * (a + c) * (b + d))
    phi = (a * d - b * c) / den if den else 0.0
    dl = math.sqrt(max(0, (p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2))
    du = math.sqrt(max(0, (u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2))
    return 100 * (p1 - p2 - dl), 100 * (p1 - p2 + du)


assert abs(newcombe(10, 0, 0, 10)[0]) < 1e-9 and newcombe(36, 10, 1, 28)[0] > 0  # zero-width at no discordance; primary D vs B excludes 0

wb = openpyxl.load_workbook(TPL)


def copy_rows(ws, first, last, new_first_col):
    """Append a copy of template rows first..last below the sheet (styles kept, formulas moved to the new row);
    new_first_col(old value) gives column A of the copy. Returns the new row numbers."""
    assert ws.max_row == last, (ws.title, ws.max_row)
    out = []
    for row in range(first, last + 1):
        dst_row = last + 1 + row - first
        for col in range(1, ws.max_column + 1):
            src, dst = ws.cell(row, col), ws.cell(dst_row, col)
            v = src.value
            dst.value = Translator(v, origin=src.coordinate).translate_formula(dst.coordinate) if isinstance(v, str) and v.startswith('=') else v
            dst._style = src._style
        ws.cell(dst_row, 1).value = new_first_col(ws.cell(row, 1).value)
        out.append(dst_row)
    return out


H_ROWS = lambda ws, first, last: [r for r in copy_rows(ws, first, last, lambda c: c + '-H') if ws.cell(r, 1).value in data]

# ---------- 01_Main_Results ----------
ws = wb['01_Main_Results']
new = H_ROWS(ws, 3, 34)
for r in range(35, ws.max_row + 1):   # C07-H/C08-H do not exist (no human grading): drop those copies
    if r not in new:
        for col in range(1, ws.max_column + 1): ws.cell(r, col).value = None
for row in list(range(3, 35)) + new:
    cid, f = ws.cell(row, 1).value, 'E5-' + ws.cell(row, 6).value
    rows, label = data[cid]; _, mode, gen, status, run, pred = CFG[cid]
    fr = [r for r in rows if r['config_id'] == f]; lab = Counter(label[(f, r['question_id'])] for r in fr if (f, r['question_id']) in label)
    miss = [q for g, q in MISSING[cid] if g == f]
    toks = [r['prompt_tokens'] or 0 for r in fr]; regs = [regions(cid, r) for r in fr]
    rev = next((r.get('model_revision') for r in rows if r.get('model_revision')), None)
    vals = {2: mode, 3: gen, 4: (rev or 'not logged') + '; temperature 0', 5: run, 9: len(fr) - len(miss), 10: lab['correct'], 12: lab['partial'],
            13: lab['wrong'] + lab['no_answer'], 17: round(st.mean(toks), 1), 18: st.median(toks),
            19: round(st.mean(regs), 2),
            20: 'Y' if mode in ('Gold', 'Retrieved (protocol, same evidence)') else 'N',
            21: pred, 22: 'Frozen runner commit 4c59c36 (A-C); D: paper_journal/probes/e5t2_fullpods_rerun.py (PaperSourceCode 95c624a)' if 'fullpods' in run or mode != 'Gold' else 'Frozen runner commit 4c59c36',
            23: f'{STATUS(cid)}; {LABELS_NOTE(cid)}. Incorrect = wrong {lab["wrong"]} + no_answer {lab["no_answer"]}. '
                'Leaked/unsupported/citation-supported counts left blank: not computed for every answer of the Full Pods reruns.'
                + ('' if all(r['evidence_ids_source'] == 'logged' for r in fr) else ' Evidence ids of rows that did not log them are reconstructed from the freeze the run read (checked against every logged row).')
                + (' D = Full Pods with expansion and graph links; A-C = retrieval seeds only.' if mode.startswith('Retrieved (system') else '')
                + (f' Not evaluated: {", ".join(miss)} has no protocol-grader label (not inferred).' if miss else '')}
    for col, v in vals.items(): ws.cell(row, col).value = v

# ---------- 02_Paired_Tests ----------
ws = wb['02_Paired_Tests']
holm = {}
for cid in data:
    rows, label = data[cid]; ok = {k: v == 'correct' for k, v in label.items()}
    qs = sorted(q for q in {r['question_id'] for r in rows} if all((f, q) in label for f in FMTS))
    for base in FMTS[:3]:
        a = sum(ok[('E5-D', q)] and ok[(base, q)] for q in qs); b = sum(ok[('E5-D', q)] and not ok[(base, q)] for q in qs)
        c = sum(ok[(base, q)] and not ok[('E5-D', q)] for q in qs); d = len(qs) - a - b - c
        holm[(cid, base)] = (a, b, c, d, mcnemar(b, c))
HOLM = {}
for fam in ('C01', 'C01-H'):   # registered family {D vs C, D vs B}; on H labels as a sensitivity analysis
    p_c, p_b = holm[(fam, 'E5-C')][4], holm[(fam, 'E5-B')][4]
    lo, hi = sorted([p_c, p_b]); h_lo = min(1, 2 * lo); h_hi = max(h_lo, hi)
    HOLM[fam] = {'E5-C': h_lo if p_c == lo else h_hi, 'E5-B': h_lo if p_b == lo else h_hi}
holm_adj = HOLM['C01']
new = H_ROWS(ws, 3, 26)
for r in range(27, ws.max_row + 1):
    if r not in new:
        for col in range(1, ws.max_column + 1): ws.cell(r, col).value = None
for row in list(range(3, 27)) + new:
    cid, base = ws.cell(row, 1).value, 'E5-' + ws.cell(row, 6).value
    a, b, c, d, p = holm[(cid, base)]; _, mode, gen, status, *_r = CFG[cid]; n = a + b + c + d
    primary = cid in ('C01', 'C01-H') and base in ('E5-B', 'E5-C')
    lo_ci, hi_ci = newcombe(a, b, c, d)
    vals = {2: mode, 3: gen, 7: n, 8: b, 9: c, 10: a + d, 11: round(p, 4),
            12: ('E5T2-PRIMARY (PROTOCOL.md: D vs C, D vs B; Qwen 7B, gold)' + (', sensitivity on H labels' if cid == 'C01-H' else '')) if primary else None,
            13: 2 if primary else None, 14: round(HOLM[cid][base], 4) if primary else None,
            15: round((a + b) / n, 4), 16: round((a + c) / n, 4), 18: 'Newcombe (1998) method 10, paired score interval, 95%',
            19: round(lo_ci, 1), 20: round(hi_ci, 1),
            21: (STATUS(cid) if primary else ('Secondary-L (protocol: D vs A)' if cid == 'C01' else 'Sensitivity-H (D vs A)' if cid == 'C01-H' else STATUS(cid))),
            22: 'final_results_20261212/build_final_results.py; paper_journal/probes/e5t2_fill_workbook.py',
            23: (f'Ties = both correct {a} + both incorrect {d}. ' + (f'{", ".join(q for _, q in MISSING[cid])} left out: no protocol-grader label for one format. ' if MISSING[cid] else '') + ('' if primary else
                 'No pre-specified correction family: unadjusted p only. '
                 + ('The manuscript reports Holm p = .016 (flash) / .092 (flash-lite) over the two Gemini generators with H labels; that family was chosen post hoc. ' if cid in ('C04-H', 'C06-H') and base == 'E5-C' else '')))
                + LABELS_NOTE(cid) + '.'}
    for col, v in vals.items(): ws.cell(row, col).value = v

# ---------- 03_Human_Evaluation ----------
ws = wb['03_Human_Evaluation']
HG = {  # group row -> (grading dir, annotator 1 independent, annotator 1 after own corrections, annotator 2, adjudicated, label prefix filter)
    3: ('qwen_gold_grading_20261211', 'E5T2_qwen_graded_annotator_1_An_before_fix.csv', 'E5T2_qwen_graded_annotator_1_An.csv', 'E5T2_qwen_graded_annotator_2_reviewer2.csv', 'E5T2_qwen_adjudicated.csv'),
    4: ('qwen_retrieved_grading_20261211', 'E5T2_qwen_retrieved_graded_annotator_1_An.csv', 'E5T2_qwen_retrieved_graded_annotator_1_An.csv', 'E5T2_qwen_retrieved_graded_annotator_2_reviewer2.csv', 'E5T2_qwen_retrieved_adjudicated.csv'),
    5: ('independent_grading_20261211', 'E5T2_graded_annotator_1_An_before_fix.csv', 'E5T2_graded_annotator_1_An.csv', 'E5T2_graded_annotator_2_reviewer2.csv', 'E5T2_adjudicated.csv'),
    6: ('gemini_gold_grading_20261211', 'E5T2_gemini_gold_graded_annotator_1_An.csv', 'E5T2_gemini_gold_graded_annotator_1_An.csv', 'E5T2_gemini_gold_graded_annotator_2_reviewer2.csv', 'E5T2_gemini_gold_adjudicated.csv'),
    7: (B.FULL_GOLD, 'E5T2_fullpods_gold_grading_annotator_1_An.csv', 'E5T2_fullpods_gold_grading_annotator_1_An.csv', 'E5T2_fullpods_gold_grading_annotator_2_reviewer2.csv', 'E5T2_fullpods_gold_adjudicated.csv'),
}
META = {
    3: ('B, C and D answers (D vs B, D vs C)', 'All distinct answers to the 15 questions where D disagreed with B or C, plus 3 randomly drawn concordant questions; blind ids, shuffled.'),
    4: ('A-D answers (D vs B, D vs C)', 'All distinct answers to questions where D disagreed with B or C, plus sampled concordant questions; blind ids, shuffled.'),
    5: ('C and D answers (D vs C), both Gemini generators', 'All distinct C/D answers to questions where D and C disagreed, plus sampled concordant questions; blind ids, shuffled.'),
    6: ('B, C and D answers, gemini-3.5-flash-lite and gemini-3.5-flash', 'All distinct B/C/D answers to discordant questions, plus sampled concordant questions; blind ids, shuffled.'),
    7: ('D answers only (Full Pods gold rerun), lite and flash', 'Every distinct new Full Pods gold D answer on the human-graded questions whose text had no human label yet (31); blind ids, shuffled (seed 20261212).'),
}
for row, (gd, f1, f1c, f2, fa) in HG.items():
    rd = lambda f: {r['blind_id']: r for r in csv.DictReader(open(E5T2 / gd / 'human' / f, encoding='utf-8-sig'))}
    a1, a1c, a2, adj = rd(f1), rd(f1c), rd(f2), rd(fa)
    ids = sorted(set(a1) & set(a2) & set(adj))
    l1, l1c, l2 = [a1[i]['label'] for i in ids], [a1c[i]['label'] for i in ids], [a2[i]['label'] for i in ids]
    fin = [adj[i]['final_label'] for i in ids]
    po, kap = B.kappa(l1, l2)
    key = json.loads((E5T2 / gd / 'key.json').read_text(encoding='utf-8'))['human']
    tb = sum(adj[i].get('source', '').startswith('tie-break') for i in ids)
    if row == 7:
        for col, v in {1: 'Gemini Gold (Full Pods D rerun)', 2: 'Gold', 3: 'gemini-3.5-flash-lite + gemini-3.5-flash'}.items():
            ws.cell(row, col).value = v
            ws.cell(row, col)._style = ws.cell(6, col)._style
        for col in range(4, 19): ws.cell(row, col)._style = ws.cell(6, col)._style
    vals = {3: {6: 'gemini-3.5-flash-lite + gemini-3.5-flash', 5: 'gemini-3.5-flash-lite + gemini-3.5-flash'}.get(row, ws.cell(row, 3).value),
            4: META[row][0], 5: len({key[i]['question_id'] for i in ids}), 6: len(ids),
            7: sum(x == y for x, y in zip(l1, l2)), 8: sum(x == y for x, y in zip(l1c, l2)), 9: round(po, 4), 10: round(kap, 4),
            11: sum(x == y for x, y in zip(fin, l1c)), 12: sum(x == y for x, y in zip(fin, l2)), 13: tb,
            14: 'Agreement -> that label; disagreement -> annotator 1 (An) tie-break; entry errors corrected only by the annotator who made them',
            15: META[row][1], 16: f'E5T2_package_20261212_Dfull/blind_id_mapping.csv; {gd}/key.json',
            17: f'{gd}/human/{f1}; {f2}; {fa}' + (f'; corrected: {f1c}' if f1c != f1 else ''),
            18: ('Kappa from independent labels before any correction or adjudication. K/L = final labels equal to annotator 1 (after own corrections) / annotator 2. '
                 + {3: 'Annotator 1 corrected Q010, Q016 as entry errors.', 5: 'Annotator 1 corrected H01 as an entry error.',
                    6: 'Includes both Gemini variants; one blind id can cover both generators when the answer text is identical.',
                    7: 'Kappa is low at high raw agreement because almost all answers are correct (high chance agreement).'}.get(row, ''))}
    for col, v in vals.items(): ws.cell(row, col).value = v
ws.cell(3, 3).value = QWEN; ws.cell(4, 3).value = QWEN

# ---------- 04_Subgroup_Analysis (primary configuration C01) ----------
ws = wb['04_Subgroup_Analysis']
strat = {r['question_id']: r['stratum'] for r in rows_of('run_qwen/E5_raw_results.jsonl')}
code = {'MLH': 'MLH', 'MC': 'MC', 'FN': 'FN', 'HS': 'heading_scope'}
h_rows = copy_rows(ws, 3, 7, lambda c: c + ' (H)')
for row, cid in [(r, 'C01') for r in range(3, 8)] + [(r, 'C01-H') for r in h_rows]:
    rows, label = data[cid]; ok = {k: v == 'correct' for k, v in label.items()}
    c = ws.cell(row, 1).value.replace(' (H)', '')
    qs = sorted(strat) if c == 'TOTAL' else sorted(q for q, s in strat.items() if s == code[c])
    assert len(qs) == ws.cell(row, 4).value, (c, len(qs))
    vals = {3: 'Y', 5: sum(ok[('E5-A', q)] for q in qs), 7: sum(ok[('E5-B', q)] for q in qs), 9: sum(ok[('E5-C', q)] for q in qs), 11: sum(ok[('E5-D', q)] for q in qs)}
    for base, cols in (('E5-B', (13, 14, 15, 16)), ('E5-C', (17, 18, 19, 20))):
        b = sum(ok[('E5-D', q)] and not ok[(base, q)] for q in qs); cc = sum(ok[(base, q)] and not ok[('E5-D', q)] for q in qs)
        vals[cols[0]], vals[cols[1]], vals[cols[2]] = b, cc, round(mcnemar(b, cc), 4)
        vals[cols[3]] = round(HOLM[cid][base], 4) if c == 'TOTAL' else None
    vals[21] = (f'{cid} (Qwen 7B, gold, ' + ('L labels: protocol grader' if cid == 'C01' else 'H labels: final human-adjudicated')
                + '); build_final_results.py; stratum from run_qwen/E5_raw_results.jsonl')
    vals[22] = (STATUS(cid) + ': ' + ('family Holm over D vs B, D vs C.' if c == 'TOTAL' else
                'per-stratum comparisons per PROTOCOL.md, no correction: Holm left blank.') + (' Heading scope is not a protocol stratum (5 questions).' if c == 'HS' else ''))
    for col, v in vals.items(): ws.cell(row, col).value = v

# ---------- 05_Retrieval_Cost ----------
ws = wb['05_Retrieval_Cost']
for row in range(3, 35):
    cid, f = ws.cell(row, 1).value, 'E5-' + ws.cell(row, 4).value
    rows, _ = data[cid]; _, mode, gen, *_r = CFG[cid]
    fr = [r for r in rows if r['config_id'] == f]; toks = [r['prompt_tokens'] or 0 for r in fr]; regs = [regions(cid, r) for r in fr]
    byq = {}
    for r in rows: byq.setdefault(r['question_id'], set()).add(tuple(r['evidence_ids']))
    same = all(len(v) == 1 for v in byq.values())   # checked per question, not by design
    assert same == (mode in ('Gold', 'Retrieved (protocol, same evidence)')), (cid, f)
    vals = {2: mode, 3: gen, 6: round(st.mean(toks), 1), 7: st.median(toks), 8: round(st.stdev(toks), 1),
            9: round(st.mean(regs), 2), 10: st.median(regs),
            11: 'Y' if same else 'N',
            12: None if same else ('A-C receive the retrieval seeds only; D receives all retrieved sources plus typed one-hop expansion and graph source links.'),
            13: ('frozen E5_gold_evidence.jsonl' if mode == 'Gold' else 'retrieve_hybrid top 12, frozen in E5_gold_evidence.jsonl (PROTOCOL.md)') + '; per-question ids: audit/E5T2_evidence_ids.csv',
            14: ('vLLM usage.prompt_tokens (Qwen tokenizer, whole chat incl. system prompt)' if gen == QWEN else
                 'Gemini API usage prompt tokens (OpenAI-compatible endpoint, whole chat incl. system prompt)'),
            15: (None if all(r['evidence_ids_source'] == 'logged' for r in fr) else 'This run did not log evidence ids: ids reconstructed from the freeze it read; the reconstruction equals the logged ids on every row that has them.')}
    if mode == 'Gold' and f == 'E5-D':
        vals[15] = 'D built from the same gold regions as A-C; graph links between gold regions exist for 2/75 questions (E5T2_088, E5T2_090).'
    for col, v in vals.items(): ws.cell(row, col).value = v

# ---------- 06_Audit_and_Metadata ----------
ws = wb['06_Audit_and_Metadata']
qids = {r['question_id'] for r in csv.DictReader(open(E5T2 / B.AMENDED / 'E5_questions.csv', encoding='utf-8-sig'))}
cand = sum(1 for _ in csv.DictReader(open(E5T2 / 'E5T2_questions.csv', encoding='utf-8-sig')))
ident = {cid: all(len({tuple(r['evidence_ids']) for r in d[0] if r['question_id'] == q}) == 1 for q in qids) for cid, d in data.items()}
n300 = all(len(d[0]) == 300 and len({(r['config_id'], r['question_id']) for r in d[0]}) == 300 for d in data.values())
AUD = {
    'AUD-01': (f'{len(qids)} unique question ids in the frozen set (frozen_20261213/E5_questions.csv, identical ids and rows in frozen_20261128); the same 75 in every configuration. E5T2_questions.csv holds {cand} drafted candidates, of which these 75 were frozen', 'Pass' if len(qids) == 75 and all({r['question_id'] for r in d[0]} == qids for d in data.values()) else 'Fail', 'frozen_20261128/E5_questions.csv; frozen_20261213/E5_questions.csv; audit/E5T2_freeze_changes.csv'),
    'AUD-02': ('Gold answers/evidence used as frozen; not re-verified in this workbook (reviewed by two annotators before freeze, see TechDatasheetQA provenance)', 'Not re-run', 'E5T2_gold_evidence.jsonl'),
    'AUD-03': (f'Each of C01-C08 has 300 rows = 75 questions x 4 formats, no duplicates: {n300}', 'Pass' if n300 else 'Fail', 'predictions/*.jsonl; audit/E5T2_labels_per_answer.csv'),
    'AUD-04': ('Paired outcomes and exact two-sided McNemar recomputed from per-question labels; self-check mcnemar(0,3)=0.25, mcnemar(11,2)=0.0225', 'Pass', 'final_results_20261212/E5T2_final_paired_tests.csv'),
    'AUD-05': ('Family E5T2-PRIMARY = {D vs C, D vs B}, Qwen 7B, gold, Holm, alpha .05 (PROTOCOL.md). Holm .016 / .092 for Gemini retrieved (H labels) in the manuscript is a post hoc family; Sensitivity-H rows repeat the primary family on H labels', 'Pass (flag post hoc Holm)', 'PROTOCOL.md'),
    'AUD-06': ('Independent labels, own entry-error corrections, adjudicated labels kept as separate files per grading round; final round on the 63 disputed answers (58 texts, third human annotator review3, blind, H = majority with An and reviewer2) in final_grading_20261213', 'Pass', '*_grading_*/human/'),
    'AUD-07': ('Kappa recomputed from independent labels before correction/adjudication (see 03_Human_Evaluation)', 'Pass', '*_annotator_1_An_before_fix.csv / *_annotator_2_reviewer2.csv'),
    'AUD-08': (f"Checked per question from evidence ids (logged, or reconstructed from the freeze the run read; the reconstruction equals every logged row): identical across A-D in {', '.join(c for c in sorted(ident) if ident[c])}; not identical by design in {', '.join(c for c in sorted(ident) if not ident[c])} (system comparison: A-C seeds only, D expanded)", 'Pass' if all(ident[c] for c in ('C01', 'C03', 'C05', 'C07', 'C08')) else 'Fail', 'audit/E5T2_evidence_ids.csv'),
    'AUD-09': ('prompt_tokens from the serving API usage field (vLLM for Qwen, Gemini API); whole chat incl. system prompt; no truncation observed (max_tokens 2048 output)', 'Pass', 'evaluation/runners/e6_generate_qwen.py; probes/e5t2_fullpods_rerun.py'),
    'AUD-10': ('Qwen/Qwen2.5-VL-7B-Instruct-AWQ (vLLM, temp 0, seed 0); gemini-3.5-flash-lite and gemini-3.5-flash (API, temp 0, not deterministic: 34/75 lite D answers changed on identical prompts)', 'Pass', 'run_*/E5_raw_results.jsonl; fullpods*_*/raw.jsonl; logs'),
    'AUD-11': ('Each question has exactly one stratum: MLH 32, FN 24, MC 14, heading scope 5 (mutually exclusive)', 'Pass', 'run_qwen/E5_raw_results.jsonl (stratum)'),
    'AUD-12': ('No question excluded. Failed API calls (ok=false) were retried until 75/75 ok; last ok row used. flash gold E5T2_033 truncated JSON: answer field parsed, original kept in raw_unparsed. Grader audit 2026-12-13: run_gemini-3.5-flash_ocrfix had been graded by flash (40 answers) or not at all (150 rows, fallback no_answer); all regraded with the protocol grader flash-lite (probes/e5t2_flash_ocrfix_regrade.py, backups *_before_regrade_20261213); H labels unchanged, L of C05 and C08 corrected', 'Pass', 'fullpods*.log; raw_before_answer_parse_fix.jsonl'),
}
for row in range(3, 15):
    v, s, src = AUD[ws.cell(row, 1).value]
    for col, x in {5: v, 6: s, 7: 'Technical team (An)', 8: 'PaperSourceCode 95c624a; frozen runner 4c59c36', 9: src, 10: f'Analysis date {date.today().isoformat()}'}.items():
        ws.cell(row, col).value = x
wb.save(OUT)
print('saved', OUT)
