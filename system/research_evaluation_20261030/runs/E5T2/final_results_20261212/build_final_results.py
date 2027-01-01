"""E5-T2 final results: accuracy, paired tests, human agreement, token cost, subgroups.

Final label of an answer = flash-lite auto label, replaced by the Claude label where that set
was Claude-graded, then by the adjudicated human label where humans graded it
(matched by question_id + answer text).
Retrieved rows use the same seed tables for all formats, with D = Full Pods (graph links).
Run: python -I build_final_results.py   (from any folder; paths are relative to this file)
"""
import csv, json, math
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
E5T2 = HERE.parent
FMTS = ['E5-A', 'E5-B', 'E5-C', 'E5-D']
FMT_NAME = {'E5-A': 'Flat Text', 'E5-B': 'Flat Header-path', 'E5-C': 'Markdown + Breadcrumb', 'E5-D': 'Hierarchical Evidence Pods'}
LITE, FLASH = 'gemini-3.5-flash-lite', 'gemini-3.5-flash'
ABC = {'E5-A': 'E5-A', 'E5-B': 'E5-B', 'E5-C': 'E5-C'}


def with_full_d(abc_raw, fullpods_dir):
    """A/B/C from abc_raw, D from the Full Pods run (graph links); the frozen-run D is used only until that run exists."""
    full = E5T2 / fullpods_dir / 'raw.jsonl'
    return with_relink([(abc_raw, ABC), (f'{fullpods_dir}/raw.jsonl', {'E5-D-full': 'E5-D'})] if full.exists() else abc_raw,
                       fullpods_dir)


def with_relink(raw, fullpods_dir):
    """After the footnote-mark relink (FINDINGS 2026-12-12) the D answers of the questions whose Full Pods prompt changed
    were rerun into <fullpods_dir>_relink; those rows replace the earlier D rows of the same questions."""
    relink = f'{fullpods_dir}_relink/raw.jsonl'
    if not (E5T2 / relink).exists():
        return raw
    return (raw if isinstance(raw, list) else [(raw, None)]) + [(relink, {'E5-D-full': 'E5-D'})]


def with_ocrfix(raw, abc_raw, fullpods_dir, abc_rename=ABC):
    """After the OCR-text fix (FINDINGS 2026-12-13, frozen_20261213) the changed (question, mode) pairs were rerun into
    *_ocrfix dirs: A/B/C from <abc run>_ocrfix, D from <fullpods_dir>_ocrfix; they replace the same (format, question)."""
    raw = raw if isinstance(raw, list) else [(raw, None)]
    run_dir, name = abc_raw.split('/', 1)
    for path, rename in ((f'{run_dir}_ocrfix/{name}', abc_rename), (f'{fullpods_dir}_ocrfix/raw.jsonl', {'E5-D-full': 'E5-D'})):
        if (E5T2 / path).exists():
            raw = raw + [(path, rename)]
    return raw


QWEN_GOLD_H = ('E5T2_qwen_graded_annotator_1_An_before_fix.csv', 'E5T2_qwen_graded_annotator_2_reviewer2.csv', 'E5T2_qwen_adjudicated.csv')
GEM_GOLD_H = ('E5T2_gemini_gold_graded_annotator_1_An.csv', 'E5T2_gemini_gold_graded_annotator_2_reviewer2.csv', 'E5T2_gemini_gold_adjudicated.csv')
GEM_RET_H = ('E5T2_graded_annotator_1_An_before_fix.csv', 'E5T2_graded_annotator_2_reviewer2.csv', 'E5T2_adjudicated.csv')
# set -> (raw predictions, evidence mode, model filter, grading folder or None, annotator files, key prefix)
# kappa uses An's labels before self-corrections, so agreement stays independent.
# retrieved = same seed tables for every format: A/B/C seeds only, D = Full Pods with expansion + graph links
SETS = {
    'Qwen Gold': (with_ocrfix(with_full_d('run_qwen/E5_raw_results.jsonl', 'fullpods_gold_Qwen2.5-VL-7B-Instruct-AWQ'), 'run_qwen/E5_raw_results.jsonl', 'fullpods_gold_Qwen2.5-VL-7B-Instruct-AWQ'), 'gold', None,
                  'qwen_gold_grading_20261211', QWEN_GOLD_H, ''),
    'Qwen Retrieved': (with_ocrfix(with_relink('corrected_qwen/raw.jsonl', 'fullpods_Qwen2.5-VL-7B-Instruct-AWQ'), 'corrected_qwen/raw.jsonl', 'fullpods_Qwen2.5-VL-7B-Instruct-AWQ'), 'retrieved', None, 'qwen_retrieved_grading_20261211',
                       ('E5T2_qwen_retrieved_graded_annotator_1_An.csv', 'E5T2_qwen_retrieved_graded_annotator_2_reviewer2.csv', 'E5T2_qwen_retrieved_adjudicated.csv'), ''),
    'Gemini Lite Gold': (with_ocrfix(with_full_d('run_gemini/E5_raw_results.jsonl', f'fullpods_gold_{LITE}'), 'run_gemini/E5_raw_results.jsonl', f'fullpods_gold_{LITE}'), 'gold', LITE,
                         'gemini_gold_grading_20261211', GEM_GOLD_H, LITE + '|'),
    'Gemini Lite Retrieved': (with_ocrfix(with_full_d(f'seedbase_{LITE}/raw.jsonl', f'fullpods_{LITE}'), f'seedbase_{LITE}/raw.jsonl', f'fullpods_{LITE}'), 'retrieved', None,
                              'independent_grading_20261211', GEM_RET_H, LITE + '|'),
    'Gemini Flash Gold': (with_ocrfix(with_full_d('run_gemini-3.5-flash/E5_raw_results.jsonl', f'fullpods_gold_{FLASH}'), 'run_gemini-3.5-flash/E5_raw_results.jsonl', f'fullpods_gold_{FLASH}'), 'gold', FLASH,
                          'gemini_gold_grading_20261211', GEM_GOLD_H, FLASH + '|'),
    'Gemini Flash Retrieved': (with_ocrfix(with_full_d(f'seedbase_{FLASH}/raw.jsonl', f'fullpods_{FLASH}'), f'seedbase_{FLASH}/raw.jsonl', f'fullpods_{FLASH}'), 'retrieved', None,
                               'independent_grading_20261211', GEM_RET_H, FLASH + '|'),
}
RELINK = 'relink_grading_20261212'  # D answers rerun after the relink, new texts graded on their own page (blind ids L..)
FULL_GOLD = 'fullpods_gold_grading_20261212'  # two annotators, disagreements resolved by annotator 1 as in the other rounds
OCRFIX = 'ocrfix_grading_20261213'  # all formats rerun after the OCR-text fix, new texts graded on their own page (blind ids O..)
ok_key = json.loads((E5T2 / OCRFIX / 'key.json').read_text(encoding='utf-8'))['human']
oadj = {r['blind_id']: r['final_label'] for r in csv.DictReader(open(E5T2 / OCRFIX / 'human' / 'E5T2_ocrfix_adjudicated.csv', encoding='utf-8-sig'))}
o1 = {r['blind_id']: r['label'] for r in csv.DictReader(open(E5T2 / OCRFIX / 'human' / 'E5T2_ocrfix_grading_annotator_1_An_clean.csv', encoding='utf-8-sig'))}
o2 = {r['blind_id']: r['label'] for r in csv.DictReader(open(E5T2 / OCRFIX / 'human' / 'E5T2_ocrfix_grading_annotator_2_reviewer2_filled.csv', encoding='utf-8-sig'))}
# final round: the 58 items on which An / reviewer2 / L / Claude disagreed on correct vs not, graded blind by a third grader
# (review3); H = majority of An, reviewer2 and review3 on correct vs not, review3 decides a tie or an item no human graded
FINAL = 'final_grading_20261213'
fk_key = json.loads((E5T2 / FINAL / 'key.json').read_text(encoding='utf-8'))
r3 = {r['blind_id']: r['label'] for r in csv.DictReader(open(E5T2 / FINAL / 'human' / 'E5T2_final_grading_review3.csv', encoding='utf-8-sig'))}
assert set(r3) == set(fk_key) and set(r3.values()) <= {'correct', 'partial', 'wrong', 'no_answer'}


def final_label(an, kh, rv):
    """Majority on correct vs not of the human labels present plus review3; a non-correct result keeps the first
    non-correct label among review3, An, reviewer2."""
    votes = [x for x in (an, kh) if x] + [rv]
    nc = sum(x == 'correct' for x in votes)
    if 2 * nc == len(votes): return rv
    if 2 * nc > len(votes): return 'correct'
    return next(x for x in (rv, an, kh) if x and x != 'correct')


assert final_label('correct', 'partial', 'partial') == 'partial' and final_label('partial', 'correct', 'correct') == 'correct'
assert final_label(None, None, 'partial') == 'partial' and final_label('correct', None, 'wrong') == 'wrong'
SET_FILE = {'Qwen Gold': 'qwen_gold', 'Qwen Retrieved': 'qwen_retrieved', 'Gemini Lite Gold': 'gemini_lite_gold',
            'Gemini Lite Retrieved': 'gemini_lite_retrieved', 'Gemini Flash Gold': 'gemini_flash_gold',
            'Gemini Flash Retrieved': 'gemini_flash_retrieved'}  # set names used in the relink key
KEY_FMT = {'C_seed': 'E5-C', 'D_full': 'E5-D'}  # format names used in independent_grading key
norm = lambda s: ' '.join((s or '').split())
# same 75 questions in every set; corrected_qwen/raw.jsonl lacks the stratum column
STRATUM = {r['question_id']: r['stratum'] for r in map(json.loads, open(E5T2 / 'run_qwen/E5_raw_results.jsonl', encoding='utf-8'))}
read_csv = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig')))
FIRST, AMENDED = 'frozen_20261128', 'frozen_20261213'
FREEZE = {n: {g['question_id']: g for g in map(json.loads, open(E5T2 / n / 'evidence_ids.jsonl', encoding='utf-8'))}
          for n in (FIRST, AMENDED)}


def frozen_ids(src, qid, mode, fmt):
    """Evidence ids a run received, from the freeze it read: *_ocrfix runs read the amended freeze, all others the first.
    Retrieved A-C of the system comparison get the query_match seeds; D and protocol A-C get all retrieved items."""
    items = FREEZE[AMENDED if '_ocrfix' in src else FIRST][qid][f'{mode}_evidence']
    if mode == 'retrieved' and fmt != 'E5-D' and ('seedbase' in src or 'corrected_qwen' in src):
        items = [i for i in items if (i.get('production_source') or {}).get('expansion_reason') == 'query_match']
    return [i['evidence_id'] for i in items]


def attach_evidence(r, src, mode):
    """Logged evidence ids must equal the freeze reconstruction; runs that did not log them get the reconstruction."""
    rec = frozen_ids(src, r['question_id'], mode, r['config_id'])
    if r.get('evidence_ids') is not None:
        assert r['evidence_ids'] == rec, (src, r['question_id'], r['config_id'])
        r['evidence_ids_source'] = 'logged'
    else:
        assert r.get('n_sources') in (None, len(rec)), (src, r['question_id'], r['config_id'])
        r['evidence_ids'], r['evidence_ids_source'] = rec, f'reconstructed from {AMENDED if "_ocrfix" in src else FIRST}'
    return r


def mcnemar(b, c):
    """Exact two-sided McNemar p (binomial on discordant pairs)."""
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n)


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; m = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return m - h, m + h


def kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b); pe = sum(ca[k] * cb[k] for k in ca) / n / n
    return po, (1.0 if pe == 1 else (po - pe) / (1 - pe))


def load_set(name):
    raw, mode, model, gdir, files, prefix = SETS[name]
    by_key, label = {}, {}
    for path, rename in (raw if isinstance(raw, list) else [(raw, None)]):
        got = {}
        for r in map(json.loads, open(E5T2 / path, encoding='utf-8')):
            if r['evidence_mode'] != mode or (model and r.get('model_id', model) != model) or r.get('ok') is False: continue
            if rename is not None and r['config_id'] not in rename: continue
            r['config_id'] = rename[r['config_id']] if rename else r['config_id']
            r['_src'] = path
            attach_evidence(r, path, mode)
            got[(r['config_id'], r['question_id'])] = r  # retried runs: last ok row wins
        # some raw files have no grade column; their auto labels sit in blind_grades.json (qid||answer)
        bg = {}
        if any('grade' not in r for r in got.values()):
            bg = {(k.split('||', 1)[0], norm(k.split('||', 1)[1])): v['label']
                  for k, v in json.loads((E5T2 / path).with_name('blind_grades.json').read_text(encoding='utf-8')).items()}
        for key_, r in got.items():
            # None = auto grader never labelled it; Claude/human labels must cover it (checked below)
            label[key_] = r.get('grade') or bg.get((r['question_id'], norm(r['final_answer'])))
        by_key.update(got)  # a later source (relink rerun) replaces the same (format, question)
    L = dict(label)  # protocol-grader (flash-lite) labels before any Claude/human override
    G = defaultdict(dict)  # per (format, qid): Claude / An / reviewer2 labels and the round that set H
    rows = list(by_key.values())
    meta = {r['question_id']: r for r in rows}
    cur = {(r['config_id'], r['question_id']): norm(r['final_answer']) for r in rows}
    d_source = ' + '.join(p for p, rn in raw if rn is None or 'E5-D-full' in rn) if isinstance(raw, list) else raw
    tokens = defaultdict(list)
    for r in rows: tokens[r['config_id']].append(r['prompt_tokens'] or 0)
    agree, n_over, changed = None, 0, 0
    if gdir:
        key = json.loads((E5T2 / gdir / 'key.json').read_text(encoding='utf-8'))
        fix = lambda k: '|'.join([KEY_FMT.get(p, p) for p in k[len(prefix):].split('|')])
        # keep only key entries whose answer is the one in use now; a rerun answer with other text keeps its auto label
        live = {fix(k): v for k, v in key['answers'].items()
                if k.startswith(prefix) and cur.get(tuple(fix(k).split('|'))) == norm(v[0])}
        ans = {k: v[0] for k, v in live.items()}
        # the key's auto labels must be the ones in the raw file, else the override base is wrong
        auto = {k: v[1] for k, v in live.items()}
        # a rerun answer with the same text may get another auto label (grader noise); Claude/human labels replace both
        drift = [k for k, v in auto.items() if label[tuple(k.split('|'))] not in (v, None)]
        if drift: print(f'note: {name}: {len(drift)} auto labels differ from the earlier grading key: {drift}')
        adj = {r['blind_id']: r['final_label'] for r in read_csv(E5T2 / gdir / 'human' / files[2])}
        a1 = {r['blind_id']: r['label'] for r in read_csv(E5T2 / gdir / 'human' / files[0])}
        a2 = {r['blind_id']: r['label'] for r in read_csv(E5T2 / gdir / 'human' / files[1])}
        a1c_path = E5T2 / gdir / 'human' / files[0].replace('_before_fix', '')  # An after own entry-error corrections
        a1c = {r['blind_id']: r['label'] for r in read_csv(a1c_path)} if a1c_path.exists() else a1
        # sets graded by Claude first: Claude labels are the base, humans re-checked a subset
        claude = {}
        for f in sorted((E5T2 / gdir / 'claude').glob('grades_batch_*.json')):
            claude.update({b: v['label'] for b, v in json.loads(f.read_text(encoding='utf-8')).items()})
        for bid, e in key.get('claude', {}).items():
            for k in [k for k, a in ans.items() if k.endswith('|' + e['question_id']) and norm(a) == norm(e['answer'])]:
                label[tuple(k.split('|'))] = claude[bid]
                G[tuple(k.split('|'))].update(Claude=claude[bid], claude_blind_id=bid)
        for bid, e in key['human'].items():
            hits = [k for k, a in ans.items() if k.endswith('|' + e['question_id']) and norm(a) == norm(e['answer'])]
            for k in hits:
                fmt, qid = k.split('|'); n_over += 1
                changed += label[(fmt, qid)] != adj[bid]; label[(fmt, qid)] = adj[bid]
                G[(fmt, qid)].update(An_independent=a1.get(bid), An=a1c.get(bid), reviewer2=a2.get(bid), H_round=gdir, H_blind_id=bid)
        # Full Pods gold rerun: new D answers graded on their own page (blind ids F..), matched by generator + question + text
        if mode == 'gold':
            fk = json.loads((E5T2 / FULL_GOLD / 'key.json').read_text(encoding='utf-8'))['human']
            fadj = {r['blind_id']: r['final_label'] for r in read_csv(E5T2 / FULL_GOLD / 'human' / 'E5T2_fullpods_gold_adjudicated.csv')}
            f1 = {r['blind_id']: r['label'] for r in read_csv(E5T2 / FULL_GOLD / 'human' / 'E5T2_fullpods_gold_grading_annotator_1_An.csv')}
            f2 = {r['blind_id']: r['label'] for r in read_csv(E5T2 / FULL_GOLD / 'human' / 'E5T2_fullpods_gold_grading_annotator_2_reviewer2.csv')}
            for bid, e in fk.items():
                if model in e['uses'] and cur.get(('E5-D', e['question_id'])) == norm(e['answer']):
                    n_over += 1; changed += label[('E5-D', e['question_id'])] != fadj[bid]
                    label[('E5-D', e['question_id'])] = fadj[bid]
                    G[('E5-D', e['question_id'])] = dict(An_independent=f1.get(bid), An=f1.get(bid), reviewer2=f2.get(bid), H_round=FULL_GOLD, H_blind_id=bid)
        # relink rerun: new D texts graded on the relink page; a text equal to another answer of this set for the same
        # question takes that answer's final label (the relink page did not show it again)
        rk = json.loads((E5T2 / RELINK / 'key.json').read_text(encoding='utf-8'))['human']
        radj = {r['blind_id']: r['final_label'] for r in read_csv(E5T2 / RELINK / 'human' / 'E5T2_relink_adjudicated.csv')}
        r1 = {r['blind_id']: r['label'] for r in read_csv(E5T2 / RELINK / 'human' / 'E5T2_relink_grading_annotator_1_An_filled.csv')}
        r2 = {r['blind_id']: r['label'] for r in read_csv(E5T2 / RELINK / 'human' / 'E5T2_relink_grading_annotator_2_reviewer2_filled.csv')}
        set_name = SET_FILE[name]
        for bid, e in rk.items():
            if set_name in e['uses'] and cur.get(('E5-D', e['question_id'])) == norm(e['answer']):
                n_over += 1; changed += label[('E5-D', e['question_id'])] != radj[bid]
                label[('E5-D', e['question_id'])] = radj[bid]
                G[('E5-D', e['question_id'])] = dict(An_independent=r1.get(bid), An=r1.get(bid), reviewer2=r2.get(bid), H_round=RELINK, H_blind_id=bid)
        relinked = {r['question_id'] for r in rows if r.get('config_id') == 'E5-D' and '_relink' in str(r.get('_src', ''))}
        for q in relinked:
            same = [f for f in ('E5-A', 'E5-B', 'E5-C') if cur.get((f, q)) == cur[('E5-D', q)]]
            if same and not any(cur[('E5-D', q)] == norm(e['answer']) and e['question_id'] == q for e in rk.values()):
                label[('E5-D', q)] = label[(same[0], q)]
                G[('E5-D', q)] = dict(G.get((same[0], q), {}), H_round=f'same text as {same[0]}')
        # OCR-fix rerun: new texts of any format graded on their own page (blind ids O..), matched by set|format + text
        for bid, e in ok_key.items():
            for fmt in [u.split('|')[1] for u in e['uses'] if u.split('|')[0] == set_name]:
                if cur.get((fmt, e['question_id'])) == norm(e['answer']):
                    n_over += 1; changed += label[(fmt, e['question_id'])] != oadj[bid]
                    label[(fmt, e['question_id'])] = oadj[bid]
                    G[(fmt, e['question_id'])] = dict(An_independent=o1.get(bid), An=o1.get(bid), reviewer2=o2.get(bid), H_round=OCRFIX, H_blind_id=bid)
        # final round (review3): matched by config|format + text
        cid = f'C{list(SETS).index(name) + 1:02d}'
        for bid, e in fk_key.items():
            for fmt in [u.split('|')[1] for u in e['uses'] if u.split('|')[0] == cid]:
                k = (fmt, e['question_id'])
                assert cur.get(k) == norm(e['answer']), (name, bid, k)
                g = G[k]
                g.update(review3=r3[bid], H_before_final=label[k], H_round=f'{FINAL} ({g.get("H_round") or "auto/Claude"})', final_blind_id=bid)
                label[k] = final_label(g.get('An'), g.get('reviewer2'), r3[bid])
        ids = sorted(set(a1) & set(a2) & set(adj))
        po, k = kappa([a1[i] for i in ids], [a2[i] for i in ids])
        tb = Counter(r['source'] for r in read_csv(E5T2 / gdir / 'human' / files[2]))
        agree = {'n_items': len(ids), 'agreement': po, 'kappa': k, 'answers_overridden': n_over, 'labels_changed': changed,
                 'tie_breaks': sum(v for s, v in tb.items() if s.startswith('tie-break'))}
    qids = sorted(meta)
    assert all((f, q) in label for f in FMTS for q in qids), f'{name}: missing predictions'
    assert all(label[(f, q)] is not None for f in FMTS for q in qids), f'{name}: answer with no label from any grader'
    return {'qids': qids, 'meta': meta, 'correct': {(f, q): label[(f, q)] == 'correct' for f in FMTS for q in qids},
            'tokens': {f: sum(v) / len(v) for f, v in tokens.items()}, 'agree': agree, 'd_source': d_source,
            'label': label, 'rows': rows, 'L': L, 'layers': G}


# C07/C08 protocol retrieved: same retrieved evidence for every format (A-C from the protocol run, D = Full Pods); L only
PROTOCOL = {'C07': ('run_gemini/E5_raw_results.jsonl', LITE, f'fullpods_{LITE}'),
            'C08': ('run_gemini-3.5-flash/E5_raw_results.jsonl', FLASH, f'fullpods_{FLASH}')}


def protocol_retrieved(abc_file, model, full_dir):
    """Rows and protocol-grader labels; (format, qid) pairs with no grader label are returned in `missing`, never inferred."""
    run_dir, name = abc_file.split('/', 1)
    by_key = {}
    for f in (abc_file, f'{run_dir}_ocrfix/{name}'):  # pairs rerun on the amended freeze replace their earlier rows
        if (E5T2 / f).exists():
            for r in map(json.loads, open(E5T2 / f, encoding='utf-8')):
                if r['evidence_mode'] == 'retrieved' and r['config_id'] in FMTS[:3] and r.get('model_id') == model and r.get('ok') is not False:
                    by_key[(r['config_id'], r['question_id'])] = attach_evidence({**r, '_src': f}, f, 'retrieved')
    for d in (full_dir, f'{full_dir}_relink', f'{full_dir}_ocrfix'):  # D reruns replace earlier D rows
        if not (E5T2 / d / 'raw.jsonl').exists():
            continue
        bg = {(k.split('||', 1)[0], norm(k.split('||', 1)[1])): v['label'] for k, v in json.loads((E5T2 / d / 'blind_grades.json').read_text(encoding='utf-8')).items()}
        for r in map(json.loads, open(E5T2 / d / 'raw.jsonl', encoding='utf-8')):
            if r['config_id'] == 'E5-D-full' and r.get('ok') is not False and r['evidence_mode'] == 'retrieved':
                r = {**r, 'config_id': 'E5-D', '_src': d, 'grade': bg.get((r['question_id'], norm(r['final_answer'])))}
                by_key[('E5-D', r['question_id'])] = attach_evidence(r, d, 'retrieved')
    rows = list(by_key.values())
    label = {(r['config_id'], r['question_id']): r['grade'] for r in rows}
    assert len(label) == 300, (full_dir, len(label))
    missing = sorted(k for k, v in label.items() if v is None)
    return rows, {k: v for k, v in label.items() if v is not None}, missing


def main(labels='H'):
    """labels='H': final labels (auto -> Claude -> human), files E5T2_final_*.csv (Sensitivity-H);
    labels='L': protocol-grader labels only, files E5T2_final_*_L.csv (Primary-L, as registered)."""
    acc_rows, test_rows, agree_rows, sub_rows = [], [], [], []
    for name in SETS:
        s = load_set(name); qs = s['qids']; n = len(qs)
        ok = s['correct'] if labels == 'H' else {(f, q): s['L'][(f, q)] == 'correct' for f in FMTS for q in qs}
        for f in FMTS:
            k = sum(ok[(f, q)] for q in qs); lo, hi = wilson(k, n)
            acc_rows.append({'set': name, 'format': f, 'format_name': FMT_NAME[f], 'n': n, 'correct': k, 'accuracy': round(k / n, 4),
                             'ci95_low': round(lo, 4), 'ci95_high': round(hi, 4), 'mean_prompt_tokens': round(s['tokens'][f], 1),
                             'tokens_vs_C': round(s['tokens'][f] / s['tokens']['E5-C'], 2),
                             'labels': ('auto + human' if s['agree'] else 'auto only') if labels == 'H' else 'protocol grader only (L)',
                             'D_source': s['d_source'] if f == 'E5-D' else ''})
        # strata as recorded per question; "all" first
        groups = {'all': qs}
        for q in qs: groups.setdefault(STRATUM[q], []).append(q)
        for g, gq in groups.items():
            pvals = {}
            for base in ('E5-C', 'E5-B', 'E5-A'):
                b = sum(ok[('E5-D', q)] and not ok[(base, q)] for q in gq); c = sum(ok[(base, q)] and not ok[('E5-D', q)] for q in gq)
                pvals[base] = (b, c, mcnemar(b, c))
            # Holm over the 2 primary tests (D vs C, D vs B), as in PROTOCOL
            p1, p2 = sorted([pvals['E5-C'][2], pvals['E5-B'][2]])
            h_small = min(1.0, 2 * p1); h_big = max(h_small, p2)
            for base in ('E5-C', 'E5-B', 'E5-A'):
                b, c, p = pvals[base]
                ph = (h_small if p == p1 else h_big) if base != 'E5-A' else None
                row = {'set': name, 'subset': g, 'n': len(gq), 'comparison': f'D vs {base[-1]}', 'd_correct': sum(ok[('E5-D', q)] for q in gq),
                       'base_correct': sum(ok[(base, q)] for q in gq), 'd_only': b, 'base_only': c, 'p_exact': round(p, 4),
                       'p_holm': '' if ph is None or g != 'all' else round(ph, 4)}
                if g == 'all': test_rows.append(row)
            if g != 'all':  # one wide row per (set, stratum); subgroup p-values are exploratory, no correction
                sub_rows.append({'set': name, 'stratum': g, 'n': len(gq),
                                 **{f'acc_{f[-1]}': round(sum(ok[(f, q)] for q in gq) / len(gq), 4) for f in FMTS},
                                 **{f'D_vs_{b[-1]} (d_only/base_only)': f'{pvals[b][0]}/{pvals[b][1]}' for b in ('E5-C', 'E5-B', 'E5-A')},
                                 **{f'p_D_vs_{b[-1]}': round(pvals[b][2], 4) for b in ('E5-C', 'E5-B', 'E5-A')}})
        if labels == 'L':
            continue
        if s['agree']:
            agree_rows.append({'set': name, **{k: round(v, 4) if isinstance(v, float) else v for k, v in s['agree'].items()}})
        else:
            agree_rows.append({'set': name, 'n_items': 0, 'agreement': '', 'kappa': '', 'answers_overridden': 0, 'labels_changed': 0, 'tie_breaks': ''})
    if labels == 'L':
        out = {'E5T2_final_accuracy_tokens_L.csv': acc_rows, 'E5T2_final_paired_tests_L.csv': test_rows, 'E5T2_final_subgroups_L.csv': sub_rows}
        for fn, rows in out.items():
            with open(HERE / fn, 'w', newline='', encoding='utf-8-sig') as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        print('ok L', {k: len(v) for k, v in out.items()})
        return
    # Full Pods gold rerun: its own grading round (31 new Gemini D answers, lite + flash)
    fh = E5T2 / FULL_GOLD / 'human'
    a1 = {r['blind_id']: r['label'] for r in read_csv(fh / 'E5T2_fullpods_gold_grading_annotator_1_An.csv')}
    a2 = {r['blind_id']: r['label'] for r in read_csv(fh / 'E5T2_fullpods_gold_grading_annotator_2_reviewer2.csv')}
    ids = sorted(set(a1) & set(a2)); po, k = kappa([a1[i] for i in ids], [a2[i] for i in ids])
    agree_rows.append({'set': 'Gemini Gold, Full Pods D rerun', 'n_items': len(ids), 'agreement': round(po, 4), 'kappa': round(k, 4),
                       'answers_overridden': len(ids), 'labels_changed': '', 'tie_breaks': sum(a1[i] != a2[i] for i in ids)})
    # relink rerun: new D texts of the questions whose prompt changed after the footnote-mark relink (all sets)
    rh = E5T2 / RELINK / 'human'
    a1 = {r['blind_id']: r['label'] for r in read_csv(rh / 'E5T2_relink_grading_annotator_1_An_filled.csv')}
    a2 = {r['blind_id']: r['label'] for r in read_csv(rh / 'E5T2_relink_grading_annotator_2_reviewer2_filled.csv')}
    ids = sorted(set(a1) & set(a2)); po, k = kappa([a1[i] for i in ids], [a2[i] for i in ids])
    agree_rows.append({'set': 'All sets, relink D rerun', 'n_items': len(ids), 'agreement': round(po, 4), 'kappa': round(k, 4),
                       'answers_overridden': len(ids), 'labels_changed': '', 'tie_breaks': sum(a1[i] != a2[i] for i in ids)})
    oh = E5T2 / OCRFIX / 'human'
    a1 = {r['blind_id']: r['label'] for r in read_csv(oh / 'E5T2_ocrfix_grading_annotator_1_An_clean.csv')}
    a2 = {r['blind_id']: r['label'] for r in read_csv(oh / 'E5T2_ocrfix_grading_annotator_2_reviewer2_filled.csv')}
    ids = sorted(set(a1) & set(a2)); po, k = kappa([a1[i] for i in ids], [a2[i] for i in ids])
    agree_rows.append({'set': 'All sets, OCR-fix rerun (A-D)', 'n_items': len(ids), 'agreement': round(po, 4), 'kappa': round(k, 4),
                       'answers_overridden': len(ids), 'labels_changed': '', 'tie_breaks': sum(a1[i] != a2[i] for i in ids)})
    out = {'E5T2_final_accuracy_tokens.csv': acc_rows, 'E5T2_final_paired_tests.csv': test_rows,
           'E5T2_final_human_agreement.csv': agree_rows, 'E5T2_final_subgroups.csv': sub_rows}
    for fn, rows in out.items():
        with open(HERE / fn, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    json.dump(out, open(HERE / 'E5T2_final_results.json', 'w', encoding='utf-8'), indent=1)
    # self-check: exact McNemar on known cases
    assert mcnemar(0, 3) == 0.25 and abs(mcnemar(11, 2) - 0.0225) < 1e-4
    print('ok', {k: len(v) for k, v in out.items()})


if __name__ == '__main__':
    main('H')
    main('L')
