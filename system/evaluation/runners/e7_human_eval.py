"""E7: Independent Human Evaluation pipeline per EXP.docx Section IV.

Subcommands:
  prepare     Build blind, shuffled grading packets (E7_blind_answers.csv,
              E7_annotator_1.csv, E7_annotator_2.csv, sealed E7_blind_key.json)
              from E3 (Qwen & Gemini) and optional E5/E6 runs. Prioritizes all
              disagreement / differing-answer pairs plus a seeded random sample
              of matching pairs for rubric stability.
  adjudicate  Compare completed E7_annotator_1.csv & E7_annotator_2.csv and
              write E7_adjudication.csv preserving both initial judgments.
  score       Compute Human Strict Accuracy, Human ALR, Citation Faithfulness,
              inter-annotator Cohen's kappa, Human-LLM agreement, and exact
              paired McNemar tests -> E7_agreement_report.md.

Usage (from MultiModelAndExtract):
  python -X utf8 -m evaluation.runners.e7_human_eval prepare research_evaluation_20261030/runs/E7
  python -X utf8 -m evaluation.runners.e7_human_eval adjudicate research_evaluation_20261030/runs/E7
  python -X utf8 -m evaluation.runners.e7_human_eval score research_evaluation_20261030/runs/E7
"""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import random
import re

from ..exp_protocol import EVAL_DIR, bootstrap_ci, cohen_kappa, exact_mcnemar

VALID_LABELS = ('correct', 'partial', 'wrong', 'no_answer')

BLIND_FIELDS = [
    'blind_id',
    'question_id',
    'stratum',
    'question',
    'reference_answer',
    'source_evidence_excerpt',
    'candidate_answer',
    'citations',
]

ANNOTATOR_FIELDS = BLIND_FIELDS + [
    'label',
    'leaked_claims',
    'missing_info_items',
    'unsupported_citations',
    'cited_claims_total',
    'note',
]

ADJUDICATION_FIELDS = [
    'blind_id',
    'question_id',
    'question',
    'reference_answer',
    'candidate_answer',
    'annotator_1_label',
    'annotator_2_label',
    'annotator_1_leaked',
    'annotator_2_leaked',
    'annotator_1_note',
    'annotator_2_note',
    'adjudicated_label',
    'adjudicated_leaked_claims',
    'adjudicated_unsupported_citations',
    'adjudicated_cited_claims_total',
    'adjudication_note',
]


# Pods ids (a1:v1:r1:block:...) and flat-chunk ids (flat:v1:c3) differ in shape, which would reveal the arm.
_EVIDENCE_ID = re.compile(r'\b(?:flat:v\d+:c\d+|a\d+:v\d+(?::r\d+)?:block(?::\d+)+)')


def _neutral_ids(row):
    """Replace evidence ids by S1, S2, ... per row, consistently across excerpt, answer and citations."""
    names = {}
    def sub(m):
        return names.setdefault(m.group(0), f'S{len(names) + 1}')
    for field in ('source_evidence_excerpt', 'candidate_answer', 'citations'):
        row[field] = _EVIDENCE_ID.sub(sub, row.get(field) or '')
    return row


def mask_e7(out_dir):
    """Rewrite the blind sheets in place so evidence ids no longer reveal the arm; refuses filled sheets."""
    out_dir = Path(out_dir)
    for name in ('E7_blind_answers.csv', 'E7_annotator_1.csv', 'E7_annotator_2.csv'):
        path = out_dir / name
        with path.open(encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            fields, rows = reader.fieldnames, list(reader)
        if any((r.get('label') or '').strip() for r in rows):
            raise ValueError(f'{name} already has labels; mask before sending the sheets out')
        with path.open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(_neutral_ids(r) for r in rows)
    return len(rows)


def _load_evidence_lookup(frozen_dir):
    lookup = {}
    for fname in ('evidence.jsonl', 'graph_leaves.jsonl'):
        p = Path(frozen_dir) / fname
        if p.exists():
            for line in p.open(encoding='utf-8'):
                if line.strip():
                    row = json.loads(line)
                    lookup.setdefault(row['evidence_id'], row.get('text', ''))
    chunks_p = EVAL_DIR / 'runs' / 'E3' / 'chunks.jsonl'
    if chunks_p.exists():
        for line in chunks_p.open(encoding='utf-8'):
            if line.strip():
                row = json.loads(line)
                lookup.setdefault(row['id'], row.get('text', ''))
    return lookup


def _format_evidence(ids, lookup, max_chars=2400):
    parts = []
    used = 0
    for eid in ids or []:
        txt = ' '.join((lookup.get(eid) or '').split())
        if not txt:
            continue
        snippet = f'[{eid}] {txt[:500]}'
        if used + len(snippet) > max_chars and parts:
            parts.append(f'... (+{len(ids) - len(parts)} more sources)')
            break
        parts.append(snippet)
        used += len(snippet)
    return ' || '.join(parts)


def _load_e3_pairs(run_dir, grading_csv, source_tag, generator_name, q_meta, ev_lookup):
    ans_path = Path(run_dir) / 'answers.jsonl'
    grade_path = Path(run_dir) / grading_csv
    if not ans_path.exists() or not grade_path.exists():
        return []

    answers = {}
    for line in ans_path.open(encoding='utf-8'):
        if line.strip():
            row = json.loads(line)
            answers[(row['question_id'], row['arm'])] = row

    grades = {}
    for row in csv.DictReader(grade_path.open(encoding='utf-8-sig')):
        grades[(row['question_id'], row['arm'])] = row

    pairs = []
    qids = sorted({qid for qid, _ in grades})
    for qid in qids:
        if (qid, 'F') not in grades or (qid, 'B') not in grades:
            continue
        gf, gb = grades[(qid, 'F')], grades[(qid, 'B')]
        af, ab = answers.get((qid, 'F'), {}), answers.get((qid, 'B'), {})
        ans_f = (gf.get('answer') or '').strip()
        ans_b = (gb.get('answer') or '').strip()
        lbl_f = (gf.get('label') or '').strip().lower()
        lbl_b = (gb.get('label') or '').strip().lower()
        differs = (lbl_f != lbl_b) or (ans_f != ans_b)
        meta = q_meta.get(qid, {})
        gold_ids = meta.get('gold_evidence_ids') or []
        for arm, g_row, a_row in (('F', gf, af), ('B', gb, ab)):
            cited = a_row.get('cited_evidence_ids') or []
            ev_ids = list(dict.fromkeys(list(gold_ids) + list(cited)))
            pairs.append(dict(
                source_run=source_tag,
                config_id=f'{source_tag}:{arm}',
                arm=arm,
                generator=generator_name,
                question_id=qid,
                stratum=meta.get('stratum', g_row.get('stratum', '')),
                question=g_row.get('question', meta.get('question', '')),
                reference_answer=g_row.get('reference_answer', meta.get('reference_answer', '')),
                source_evidence_excerpt=_format_evidence(ev_ids, ev_lookup),
                candidate_answer=(g_row.get('answer') or '').strip(),
                citations=', '.join(cited),
                llm_grade=(g_row.get('label') or '').strip().lower(),
                llm_leaked_claims=g_row.get('leaked_claims', ''),
                pair_differs=differs,
                pair_label_differs=(lbl_f != lbl_b),
            ))
    return pairs


def prepare_e7(out_dir, *, same_sample=10, seed=20261127, include_gemini=True, extra_raw_jsonl=None):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    frozen_dir = EVAL_DIR / 'frozen_20261030'
    ev_lookup = _load_evidence_lookup(frozen_dir)

    q_meta = {}
    strata = {}
    strata_p = EVAL_DIR / 'strata.json'
    if strata_p.exists():
        strata = json.loads(strata_p.read_text(encoding='utf-8')).get('questions', {})
    for line in (frozen_dir / 'gold_questions.jsonl').open(encoding='utf-8'):
        if line.strip():
            q = json.loads(line)
            q['stratum'] = strata.get(q['question_id'], {}).get('stratum', '')
            q_meta[q['question_id']] = q

    all_items = []
    # 1. E3 Qwen 7B (F vs B)
    all_items.extend(_load_e3_pairs(
        EVAL_DIR / 'runs' / 'E3',
        'E3_grading_sheet_gemini_blind.csv',
        'E3_qwen7b',
        'Qwen2.5-VL-7B-Instruct-AWQ',
        q_meta,
        ev_lookup,
    ))
    # 2. E3 Gemini 3.5 (F vs B)
    if include_gemini:
        all_items.extend(_load_e3_pairs(
            EVAL_DIR / 'runs' / 'E3_gemini35',
            'E3_gemini35_grading_sheet_blind.csv',
            'E3_gemini35',
            'gemini-3.5-flash-lite',
            q_meta,
            ev_lookup,
        ))
    # 3. Optional extra E5 / E6 raw JSONL runs
    for extra_path in (extra_raw_jsonl or []):
        p = Path(extra_path)
        if not p.exists():
            continue
        for line in p.open(encoding='utf-8'):
            if not line.strip():
                continue
            r = json.loads(line)
            if not r.get('final_answer'):
                continue
            all_items.append(dict(
                source_run=r.get('experiment_id', p.stem),
                config_id=r.get('config_id', ''),
                arm=r.get('config_id', ''),
                generator=r.get('model_id', ''),
                question_id=r['question_id'],
                stratum=r.get('stratum', ''),
                question=r.get('question', ''),
                reference_answer=r.get('gold_answer', ''),
                source_evidence_excerpt=_format_evidence(r.get('evidence_ids') or [], ev_lookup),
                candidate_answer=r.get('final_answer', ''),
                citations=', '.join(r.get('citations') or []),
                llm_grade=(r.get('grade') or '').strip().lower(),
                llm_leaked_claims='',
                pair_differs=True,
                pair_label_differs=True,
            ))

    # Group by (source_run, question_id): keep ALL pairs where LLM grade differs,
    # PLUS all pairs where answer text differs on Qwen E3, PLUS a random sample of matching pairs.
    by_pair = defaultdict(list)
    for item in all_items:
        by_pair[(item['source_run'], item['question_id'])].append(item)

    selected_pairs = []
    matching_pairs = []
    for key, rows in sorted(by_pair.items()):
        source_run = key[0]
        if any(r['pair_label_differs'] for r in rows) or source_run == 'E3_qwen7b':
            selected_pairs.append((key, rows, 'priority_all_e3_qwen_or_label_disagreement'))
        else:
            matching_pairs.append((key, rows))

    rng = random.Random(seed)
    rng.shuffle(matching_pairs)
    for key, rows in matching_pairs[:same_sample]:
        selected_pairs.append((key, rows, 'random_stability_sample'))

    flat = []
    for key, rows, selection_reason in selected_pairs:
        for r in rows:
            flat.append(dict(r, selection_reason=selection_reason))

    rng.shuffle(flat)
    blind_rows = []
    annotator_rows = []
    key_map = {}

    for idx, item in enumerate(flat, 1):
        bid = f'E7_{idx:03d}'
        base = {f: item.get(f, '') for f in BLIND_FIELDS if f != 'blind_id'}
        base['blind_id'] = bid
        blind_rows.append(base)
        annotator_rows.append({
            **base,
            'label': '',
            'leaked_claims': '',
            'missing_info_items': '',
            'unsupported_citations': '',
            'cited_claims_total': '',
            'note': '',
        })
        key_map[bid] = dict(
            source_run=item['source_run'],
            config_id=item['config_id'],
            arm=item['arm'],
            generator=item['generator'],
            question_id=item['question_id'],
            stratum=item['stratum'],
            llm_grade=item['llm_grade'],
            llm_leaked_claims=item['llm_leaked_claims'],
            selection_reason=item['selection_reason'],
        )

    def _write_csv(path, fieldnames, rows):
        with path.open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(rows)

    _write_csv(out_dir / 'E7_blind_answers.csv', BLIND_FIELDS, blind_rows)
    _write_csv(out_dir / 'E7_annotator_1.csv', ANNOTATOR_FIELDS, annotator_rows)
    _write_csv(out_dir / 'E7_annotator_2.csv', ANNOTATOR_FIELDS, annotator_rows)
    mask_e7(out_dir)
    _write_csv(out_dir / 'E7_adjudication.csv', ADJUDICATION_FIELDS, [])
    (out_dir / 'E7_blind_key.json').write_text(
        json.dumps(dict(seed=seed, total_items=len(flat), key=key_map), ensure_ascii=False, indent=2),
        encoding='utf-8',
    )

    readme = [
        '# E7 Independent Human Evaluation Packet',
        '',
        f'- **Total blind items prepared:** `{len(flat)}` (shuffled with seed `{seed}`).',
        '- **Contents:** All 50 E3 Qwen 7B pairs (100 items: F vs B) + all E3 Gemini 3.5 label-disagreement pairs + seeded random stability sample of matching Gemini pairs.',
        '- **Blinding:** Method (`F`/`B`), generator, and LLM grades are stripped from `E7_annotator_1.csv` and `E7_annotator_2.csv` and sealed in `E7_blind_key.json`.',
        '',
        '## Instructions for the Two Independent Annotators',
        '1. Send `E7_annotator_1.csv` to Annotator 1 and `E7_annotator_2.csv` to Annotator 2 (do NOT share `E7_blind_key.json`).',
        '2. For each row, fill:',
        '   - `label`: one of `correct`, `partial`, `wrong`, `no_answer` (omitting any requested item => `partial`).',
        '   - `leaked_claims`: integer count of attribute-leakage claims (value attached to wrong subject/model/condition).',
        '   - `missing_info_items`: integer count of requested items omitted.',
        '   - `unsupported_citations`: integer count of claims whose cited evidence does not support them.',
        '   - `cited_claims_total`: total number of cited claims in the answer.',
        '3. After both annotators return their CSVs, run:',
        '   ```bash',
        '   python -X utf8 -m evaluation.runners.e7_human_eval adjudicate research_evaluation_20261030/runs/E7',
        '   ```',
        '   Resolve disagreements in `E7_adjudication.csv`, then run:',
        '   ```bash',
        '   python -X utf8 -m evaluation.runners.e7_human_eval score research_evaluation_20261030/runs/E7',
        '   ```',
    ]
    (out_dir / 'E7_README.md').write_text('\n'.join(readme) + '\n', encoding='utf-8')
    return len(flat)


def _norm_label(val):
    v = (val or '').strip().lower().replace(' ', '_')
    if v not in VALID_LABELS:
        raise ValueError(f'Invalid label {val!r}; expected one of {VALID_LABELS}')
    return v


def adjudicate_e7(out_dir):
    out_dir = Path(out_dir)
    with (out_dir / 'E7_annotator_1.csv').open(encoding='utf-8-sig') as f:
        a1 = {r['blind_id']: r for r in csv.DictReader(f)}
    with (out_dir / 'E7_annotator_2.csv').open(encoding='utf-8-sig') as f:
        a2 = {r['blind_id']: r for r in csv.DictReader(f)}
    if set(a1) != set(a2):
        raise ValueError('Annotator 1 and Annotator 2 blind_id sets do not match')

    disagreements = []
    for bid in sorted(a1):
        r1, r2 = a1[bid], a2[bid]
        l1, l2 = _norm_label(r1['label']), _norm_label(r2['label'])
        lk1, lk2 = (r1.get('leaked_claims') or '0').strip(), (r2.get('leaked_claims') or '0').strip()
        if l1 != l2 or lk1 != lk2:
            disagreements.append(dict(
                blind_id=bid,
                question_id=r1['question_id'],
                question=r1['question'],
                reference_answer=r1['reference_answer'],
                candidate_answer=r1['candidate_answer'],
                annotator_1_label=l1,
                annotator_2_label=l2,
                annotator_1_leaked=lk1,
                annotator_2_leaked=lk2,
                annotator_1_note=r1.get('note', ''),
                annotator_2_note=r2.get('note', ''),
                adjudicated_label='',
                adjudicated_leaked_claims='',
                adjudicated_unsupported_citations='',
                adjudicated_cited_claims_total='',
                adjudication_note='',
            ))
    with (out_dir / 'E7_adjudication.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=ADJUDICATION_FIELDS)
        w.writeheader()
        w.writerows(disagreements)
    return len(disagreements)


def score_e7(out_dir):
    out_dir = Path(out_dir)
    with (out_dir / 'E7_annotator_1.csv').open(encoding='utf-8-sig') as f:
        a1 = {r['blind_id']: r for r in csv.DictReader(f)}
    with (out_dir / 'E7_annotator_2.csv').open(encoding='utf-8-sig') as f:
        a2 = {r['blind_id']: r for r in csv.DictReader(f)}
    with (out_dir / 'E7_adjudication.csv').open(encoding='utf-8-sig') as f:
        adj = {r['blind_id']: r for r in csv.DictReader(f)}
    key = json.loads((out_dir / 'E7_blind_key.json').read_text(encoding='utf-8'))['key']

    bids = sorted(a1)
    l1 = [_norm_label(a1[b]['label']) for b in bids]
    l2 = [_norm_label(a2[b]['label']) for b in bids]
    kappa_4 = cohen_kappa(l1, l2)
    kappa_bin = cohen_kappa([x == 'correct' for x in l1], [x == 'correct' for x in l2])
    raw_agree = sum(x == y for x, y in zip(l1, l2)) / len(bids)

    resolved = {}
    llm_labels, hum_labels = [], []
    for b in bids:
        r1, r2 = a1[b], a2[b]
        if b in adj:
            label = _norm_label(adj[b]['adjudicated_label'])
            leaked = int(adj[b]['adjudicated_leaked_claims'] or 0)
            unsup = int(adj[b]['adjudicated_unsupported_citations'] or 0)
            cited_tot = int(adj[b]['adjudicated_cited_claims_total'] or 0)
        else:
            label = _norm_label(r1['label'])
            leaked = int(r1.get('leaked_claims') or 0)
            unsup = int(r1.get('unsupported_citations') or 0)
            cited_tot = int(r1.get('cited_claims_total') or 0)
        resolved[b] = dict(label=label, leaked=leaked, unsup=unsup, cited_tot=cited_tot, **key[b])
        if key[b].get('llm_grade') in VALID_LABELS:
            llm_labels.append(key[b]['llm_grade'])
            hum_labels.append(label)

    hum_llm_kappa = cohen_kappa(hum_labels, llm_labels) if hum_labels else None
    hum_llm_agree = (sum(x == y for x, y in zip(hum_labels, llm_labels)) / len(hum_labels)) if hum_labels else None

    # Per-config summary & paired McNemar for F vs B within each source_run
    by_cfg = defaultdict(list)
    by_run_q = defaultdict(dict)
    for b, rec in resolved.items():
        by_cfg[rec['config_id']].append(rec)
        by_run_q[(rec['source_run'], rec['question_id'])][rec['arm']] = rec

    lines = [
        '# E7 Independent Human Evaluation Agreement Report',
        '',
        f'- **Evaluated items:** `{len(bids)}` | **Adjudicated disagreements:** `{len(adj)}`',
        f'- **Inter-annotator exact agreement (4-class):** `{raw_agree:.4f}` | **Cohen\'s kappa (4-class):** `{kappa_4:.4f}` | **Cohen\'s kappa (Correct vs Not):** `{kappa_bin:.4f}`',
        f'- **Human vs. LLM grader agreement:** `{hum_llm_agree:.4f}` (kappa `{hum_llm_kappa:.4f}` on {len(hum_labels)} items)' if hum_labels else '- **Human vs. LLM grader agreement:** N/A',
        '- **Policy note:** Self-grading accuracy is excluded as a primary result per EXP.docx Section IV.4.',
        '',
        '## Per-Configuration Human Metrics',
        '',
        '| Config | n | Human Strict Acc. (95% CI) | Human ALR (q-share) | Citation Faithfulness |',
        '|---|---:|---:|---:|---:|',
    ]
    for cfg in sorted(by_cfg):
        rows = by_cfg[cfg]
        ci = bootstrap_ci([1 if r['label'] == 'correct' else 0 for r in rows])
        alr = sum(1 for r in rows if r['leaked'] > 0) / len(rows)
        tot_c = sum(r['cited_tot'] for r in rows)
        tot_u = sum(r['unsup'] for r in rows)
        cf = f'{(tot_c - tot_u) / tot_c:.4f} ({tot_c - tot_u}/{tot_c})' if tot_c > 0 else 'N/A'
        lines.append(f"| {cfg} | {len(rows)} | {ci['mean']:.4f} [{ci['low']:.4f}, {ci['high']:.4f}] | {alr:.4f} | {cf} |")

    lines += ['', '## Paired McNemar Tests (F vs B)', '']
    runs = sorted({sr for sr, _ in by_run_q})
    for sr in runs:
        f_ok, b_ok = [], []
        for (run_id, qid), arms in sorted(by_run_q.items()):
            if run_id == sr and 'F' in arms and 'B' in arms:
                f_ok.append(arms['F']['label'] == 'correct')
                b_ok.append(arms['B']['label'] == 'correct')
        if f_ok:
            mc = exact_mcnemar(f_ok, b_ok)
            lines.append(
                f"- **{sr}** (n={len(f_ok)} paired): F-only={mc['a_only']}, B-only={mc['b_only']}, "
                f"discordant={mc['discordant']}, exact two-sided McNemar **p = {mc['p_value']:.4f}**"
            )

    (out_dir / 'E7_agreement_report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return dict(n=len(bids), kappa_4=kappa_4, kappa_bin=kappa_bin, hum_llm_kappa=hum_llm_kappa)


def main():
    parser = argparse.ArgumentParser(description='E7 Independent Human Evaluation tool.')
    sub = parser.add_subparsers(dest='cmd', required=True)
    p_prep = sub.add_parser('prepare')
    p_prep.add_argument('out', nargs='?', default='research_evaluation_20261030/runs/E7')
    p_prep.add_argument('--same-sample', type=int, default=10)
    p_prep.add_argument('--seed', type=int, default=20261127)
    p_prep.add_argument('--no-gemini', action='store_true')
    p_prep.add_argument('--extra', nargs='*', default=[])

    p_adj = sub.add_parser('adjudicate')
    p_adj.add_argument('out', nargs='?', default='research_evaluation_20261030/runs/E7')

    p_score = sub.add_parser('score')
    p_score.add_argument('out', nargs='?', default='research_evaluation_20261030/runs/E7')

    p_mask = sub.add_parser('mask')
    p_mask.add_argument('out', nargs='?', default='research_evaluation_20261030/runs/E7')

    args = parser.parse_args()
    if args.cmd == 'mask':
        print(f'Masked evidence ids in {mask_e7(args.out)} rows per sheet')
    if args.cmd == 'prepare':
        n = prepare_e7(args.out, same_sample=args.same_sample, seed=args.seed,
                       include_gemini=not args.no_gemini, extra_raw_jsonl=args.extra)
        print(f'Prepared {n} blind items in {args.out}')
    elif args.cmd == 'adjudicate':
        n = adjudicate_e7(args.out)
        print(f'Wrote {n} disagreement rows to {args.out}/E7_adjudication.csv')
    elif args.cmd == 'score':
        res = score_e7(args.out)
        print('Scored E7:', res)


if __name__ == '__main__':
    main()
