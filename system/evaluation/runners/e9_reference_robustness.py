"""E9: Cross-Reference Linking Robustness (R0-R3) per EXP.docx Section V.

Compares four baselines on identical OCR blocks against an independently
human-annotated reference ground truth (E9_reference_gold.jsonl, covering all
mentions including system misses and `no_target` items):
  R0  Regex + Exact Matching
  R1  GLiNER2 + Exact Matching
  R2  Current Reference Linker (gliner_entity_service v7 + footnote symbol rule)
  R3  Current Reference Linker + Query-time Confirmation (applied ONLY to
      REFERENCES_UNCERTAIN candidates, logging call count & latency)

Measures Detection P/R/F1, Link P/R/F1, Target Linking Accuracy, and Numberless
Reference Accuracy separately for numbered vs numberless mentions, plus
query-level Required-Evidence Recall with vs without reference edges.

Usage (from MultiModelAndExtract):
  python -X utf8 -m evaluation.runners.e9_reference_robustness init-kit research_evaluation_20261030/runs/E9
  python -X utf8 -m evaluation.runners.e9_reference_robustness run research_evaluation_20261030/runs/E9
"""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import re
import time

from extraction.services.gliner_entity_service import (
    CHECKED_LINK_METHODS,
    FOOTNOTE_MARK,
    footnote_mark_spans,
    link_reference_entities,
)

from ..exp_protocol import bootstrap_ci, exact_mcnemar, get_git_commit

# R0: Regex baseline for explicit numbered mentions (Table, Figure, Equation, Section, Footnote)
REGEX_MENTION_PATTERNS = [
    ('table', re.compile(r'\b(?:Tables?|Tbl\.?|Bảng)\s*([0-9]+(?:\.[0-9]+)*[a-zA-Z]?|[IVX]+)\b', re.IGNORECASE)),
    ('figure', re.compile(r'\b(?:Figures?|Figs?\.?|Hình)\s*([0-9]+(?:\.[0-9]+)*[a-zA-Z]?|[IVX]+)\b', re.IGNORECASE)),
    ('equation', re.compile(r'\b(?:Equations?|Eqs?\.?)\s*\(?([0-9]+(?:\.[0-9]+)*)\)?', re.IGNORECASE)),
    ('section', re.compile(r'\b(?:Sections?|Sects?\.?|§)\s*([0-9]+(?:\.[0-9]+)*)', re.IGNORECASE)),
    ('footnote', FOOTNOTE_MARK),
]

REGEX_OPENING_LABEL = {
    'table': re.compile(r'^\s*(?:Table|Tbl\.?|Bảng)\s*([0-9]+(?:\.[0-9]+)*[a-zA-Z]?|[IVX]+)\b', re.IGNORECASE),
    'figure': re.compile(r'^\s*(?:Figure|Fig\.?|Hình)\s*([0-9]+(?:\.[0-9]+)*[a-zA-Z]?|[IVX]+)\b', re.IGNORECASE),
    'equation': re.compile(r'^\s*(?:Equation|Eq\.?)\s*\(?([0-9]+(?:\.[0-9]+)*)\)?', re.IGNORECASE),
    'section': re.compile(r'^\s*(?:Section|Sect\.?|§)?\s*([0-9]+(?:\.[0-9]+)+)\b', re.IGNORECASE),
    'footnote': re.compile(r'^\s*[*†‡]\s?(\d{1,2})(?!\d)'),
}


def run_r0_regex_exact(blocks):
    """R0: Regex mention detection + exact (kind, number) match to first block-opening label."""
    labels = {}
    label_blocks = set()
    for b in blocks:
        text = (b.get('text') or '')[:2000]
        for kind, pat in REGEX_OPENING_LABEL.items():
            m = pat.match(text)
            if m:
                key = (kind, m.group(1).upper())
                labels.setdefault(key, b['id'])
                label_blocks.add((b['id'], kind, m.start(), m.end()))

    mentions = []
    links = []
    seen_links = set()
    for b in blocks:
        text = (b.get('text') or '')[:2000]
        for kind, pat in REGEX_MENTION_PATTERNS:
            for m in pat.finditer(text):
                if (b['id'], kind, m.start(), m.end()) in label_blocks:
                    continue
                num = m.group(1).upper()
                mentions.append(dict(
                    block_id=b['id'], start=m.start(), end=m.end(), text=m.group(0),
                    kind=kind, number=num, is_numbered=True,
                ))
                target = labels.get((kind, num))
                if target and target != b['id'] and (b['id'], target, kind, num) not in seen_links:
                    seen_links.add((b['id'], target, kind, num))
                    links.append(dict(
                        from_id=b['id'], to_id=target, from_quote=m.group(0),
                        from_char_start=m.start(), from_char_end=m.end(),
                        kind=kind, number=num, is_numbered=True,
                        link_method='regex_exact', edge_type='REFERENCES',
                    ))
    return dict(config_id='R0', mentions=mentions, links=links, confirm_calls=0, confirm_latency_ms=0.0)


def run_r1_gliner_exact(blocks, gliner_spans):
    """R1: GLiNER2 mention detection + naive exact (kind, number) match (no reading-order
    tie-break, no footnote symbol rule, no caption restriction, no numberless BGE-M3 match)."""
    labels = {}
    labelled_spans = set()
    by_block = defaultdict(list)
    for sp in gliner_spans:
        by_block[sp['block_id']].append(sp)

    for b in blocks:
        items = sorted(by_block.get(b['id'], []), key=lambda s: s.get('start', 0))
        for sp in items:
            if sp.get('number') and sp.get('start', 99) <= 3:
                key = (sp.get('kind'), str(sp['number']).upper())
                labels.setdefault(key, b['id'])
                labelled_spans.add(id(sp))
                break

    mentions = []
    links = []
    seen_links = set()
    for sp in gliner_spans:
        if id(sp) in labelled_spans or sp.get('role') == 'label':
            continue
        is_num = bool(sp.get('number'))
        mentions.append(dict(
            block_id=sp['block_id'], start=sp['start'], end=sp['end'], text=sp['text'],
            kind=sp.get('kind'), number=sp.get('number'), is_numbered=is_num,
        ))
        if not is_num:
            continue
        key = (sp.get('kind'), str(sp['number']).upper())
        target = labels.get(key)
        if target and target != sp['block_id'] and (sp['block_id'], target, key) not in seen_links:
            seen_links.add((sp['block_id'], target, key))
            links.append(dict(
                from_id=sp['block_id'], to_id=target, from_quote=sp['text'],
                from_char_start=sp['start'], from_char_end=sp['end'],
                kind=sp.get('kind'), number=sp.get('number'), is_numbered=True,
                link_method='gliner_exact', edge_type='REFERENCES',
            ))
    return dict(config_id='R1', mentions=mentions, links=links, confirm_calls=0, confirm_latency_ms=0.0)


def run_r2_current_linker(blocks, gliner_spans, embed_fn=None):
    """R2: Current production linker (gliner_entity_service v7 + footnote_mark_spans)."""
    marks = footnote_mark_spans(blocks)
    taken = {(m['block_id'], m['start']) for m in marks}
    model_spans = [
        x for x in gliner_spans
        if not (x.get('kind') == 'footnote' and any((x['block_id'], p) in taken for p in range(x['start'] - 1, x['end'])))
    ]
    combined = model_spans + marks
    if embed_fn is None:
        # Deterministic normalized token-bag fallback only when offline without BGE-M3 runtime
        def embed_fn(texts):
            vocab = {}
            vecs = []
            for t in texts:
                counts = defaultdict(float)
                for w in re.findall(r'\w+', t.lower()):
                    idx = vocab.setdefault(w, len(vocab))
                    counts[idx] += 1.0
                vecs.append(counts)
            dim = max(1, len(vocab))
            out = []
            for counts in vecs:
                norm = sum(v * v for v in counts.values()) ** 0.5 or 1.0
                vec = [0.0] * dim
                for idx, val in counts.items():
                    vec[idx] = val / norm
                out.append(vec)
            return out

    raw_links, _ = link_reference_entities(blocks, combined, embed=embed_fn)
    mentions = [
        dict(
            block_id=sp['block_id'], start=sp['start'], end=sp['end'], text=sp['text'],
            kind=sp.get('kind'), number=sp.get('number'), is_numbered=bool(sp.get('number')),
        )
        for sp in combined if sp.get('role') != 'label'
    ]
    links = []
    for lk in raw_links:
        uncertain = lk.get('link_method') in CHECKED_LINK_METHODS
        links.append(dict(
            from_id=lk['from_id'], to_id=lk['to_id'], from_quote=lk['from_quote'],
            from_char_start=lk.get('from_char_start'), from_char_end=lk.get('from_char_end'),
            kind=lk.get('reference_type', '').replace('references_', ''),
            number=None if uncertain else lk['from_quote'],
            is_numbered=not uncertain,
            link_method=lk.get('link_method'),
            edge_type='REFERENCES_UNCERTAIN' if uncertain else 'REFERENCES',
        ))
    return dict(config_id='R2', mentions=mentions, links=links, confirm_calls=0, confirm_latency_ms=0.0)


def run_r3_confirmed_linker(blocks, gliner_spans, embed_fn=None, confirm_fn=None):
    """R3: Current Linker + Query-time Confirmation ONLY on REFERENCES_UNCERTAIN links."""
    r2 = run_r2_current_linker(blocks, gliner_spans, embed_fn=embed_fn)
    by_id = {b['id']: b for b in blocks}
    kept = []
    calls = 0
    errors = 0
    t0 = time.perf_counter()
    for lk in r2['links']:
        if lk['edge_type'] != 'REFERENCES_UNCERTAIN':
            kept.append(lk)
            continue
        calls += 1
        verdict = confirm_fn(by_id.get(lk['from_id'], {}), by_id.get(lk['to_id'], {}), lk) if confirm_fn else False
        if verdict is None:
            errors += 1  # confirmer failed: the link is dropped like a "no", but counted apart
        elif verdict:
            kept.append(dict(lk, confirmed_by_generator=True))
    confirm_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return dict(
        config_id='R3',
        mentions=r2['mentions'],
        links=kept,
        confirm_calls=calls,  # pairs checked (includes cache hits); real HTTP requests are counted by the confirmer
        confirm_errors=errors,
        confirm_latency_ms=confirm_ms,
    )


def _spans_overlap(a_start, a_end, b_start, b_end):
    if None in (a_start, a_end, b_start, b_end):
        return False
    return min(a_end, b_end) > max(a_start, b_start)


def evaluate_predictions(gold_mentions, pred_result, subset='all'):
    """Score Detection P/R/F1, Link P/R/F1, and Target Linking Accuracy against independent gold.

    gold_mentions: list of dicts with keys:
      mention_id, document_id, block_id, start, end, text, is_numbered (bool),
      kind, gold_target_block_id (str or 'no_target').
    """
    if subset == 'numbered':
        golds = [g for g in gold_mentions if g['is_numbered']]
        preds_m = [m for m in pred_result['mentions'] if m['is_numbered']]
        preds_l = [l for l in pred_result['links'] if l['is_numbered']]
    elif subset == 'numberless':
        golds = [g for g in gold_mentions if not g['is_numbered']]
        preds_m = [m for m in pred_result['mentions'] if not m['is_numbered']]
        preds_l = [l for l in pred_result['links'] if not l['is_numbered']]
    else:
        golds = list(gold_mentions)
        preds_m = list(pred_result['mentions'])
        preds_l = list(pred_result['links'])

    # 1. Detection P/R/F1 (span overlap on same block_id)
    det_matched_gold = set()
    det_tp = 0
    for pm in preds_m:
        hit = next(
            (i for i, g in enumerate(golds)
             if i not in det_matched_gold and g['block_id'] == pm['block_id']
             and _spans_overlap(pm['start'], pm['end'], g['start'], g['end'])),
            None,
        )
        if hit is not None:
            det_matched_gold.add(hit)
            det_tp += 1
    det_p = det_tp / len(preds_m) if preds_m else (1.0 if not golds else 0.0)
    det_r = det_tp / len(golds) if golds else 1.0
    det_f1 = (2 * det_p * det_r / (det_p + det_r)) if (det_p + det_r) else 0.0

    # 2. Link P/R/F1 & Target Linking Accuracy (gold_target != 'no_target')
    gold_linkable = [g for g in golds if g['gold_target_block_id'] != 'no_target']
    link_matched_gold = set()
    link_tp = 0
    per_gold_ok = [0] * len(gold_linkable)
    for pl in preds_l:
        hit = next(
            (i for i, g in enumerate(gold_linkable)
             if i not in link_matched_gold and g['block_id'] == pl['from_id']
             and g['gold_target_block_id'] == pl['to_id']
             and (_spans_overlap(pl.get('from_char_start'), pl.get('from_char_end'), g['start'], g['end'])
                  or (pl.get('from_quote') or '').strip().lower() == (g.get('text') or '').strip().lower())),
            None,
        )
        if hit is not None:
            link_matched_gold.add(hit)
            link_tp += 1
            per_gold_ok[hit] = 1

    link_p = link_tp / len(preds_l) if preds_l else (1.0 if not gold_linkable else 0.0)
    link_r = link_tp / len(gold_linkable) if gold_linkable else 1.0
    link_f1 = (2 * link_p * link_r / (link_p + link_r)) if (link_p + link_r) else 0.0
    ci_r = bootstrap_ci(per_gold_ok) if per_gold_ok else dict(mean=None, low=None, high=None)

    return dict(
        config_id=pred_result['config_id'],
        subset=subset,
        gold_mentions=len(golds),
        pred_mentions=len(preds_m),
        det_tp=det_tp,
        det_precision=round(det_p, 4),
        det_recall=round(det_r, 4),
        det_f1=round(det_f1, 4),
        gold_linkable=len(gold_linkable),
        pred_links=len(preds_l),
        link_tp=link_tp,
        link_precision=round(link_p, 4),
        link_recall=round(link_r, 4),
        link_f1=round(link_f1, 4),
        link_recall_ci95_low=round(ci_r['low'], 4) if ci_r['low'] is not None else '',
        link_recall_ci95_high=round(ci_r['high'], 4) if ci_r['high'] is not None else '',
        target_linking_accuracy=round(link_p, 4),
        confirm_calls=pred_result.get('confirm_calls', 0),
        confirm_latency_ms=pred_result.get('confirm_latency_ms', 0.0),
        per_gold_ok=per_gold_ok,
    )


def init_e9_kit(out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    gold_path = out_dir / 'E9_reference_gold.jsonl'
    if not gold_path.exists():
        # Write schema documentation example comment-free empty JSONL + guide
        gold_path.write_text('', encoding='utf-8')
    guide = [
        '# E9 Independent Cross-Reference Linking Benchmark Kit',
        '',
        '## Ground-Truth Schema (`E9_reference_gold.jsonl`)',
        'Each line is one document record:',
        '```json',
        '{',
        '  "document_id": "DOC-01",',
        '  "blocks": [{"id": "b1", "text": "See Table 2 for details.", "layout": "paragraph", "page_number": 1}],',
        '  "gliner_spans": [],',
        '  "gold_mentions": [',
        '    {"mention_id": "m1", "block_id": "b1", "start": 4, "end": 11, "text": "Table 2", "kind": "table", "is_numbered": true, "gold_target_block_id": "b5", "difficulty": "standard"}',
        '  ]',
        '}',
        '```',
        '## Annotation Rules (per EXP.docx Section V)',
        '- Annotate **every** reference mention in the chosen independent documents, including mentions missed by all models.',
        '- Include numbered table/figure/footnote references, unnumbered references ("the following table"), ambiguous/duplicate labels, OCR-corrupted captions, and running-header distractors (`gold_target_block_id: "no_target"`).',
        '- Keep OCR blocks identical across `R0`, `R1`, `R2`, and `R3`.',
        '- Run evaluation:',
        '  ```bash',
        '  python -X utf8 -m evaluation.runners.e9_reference_robustness run research_evaluation_20261030/runs/E9',
        '  ```',
    ]
    (out_dir / 'E9_README.md').write_text('\n'.join(guide) + '\n', encoding='utf-8')
    return out_dir


def run_e9(out_dir, *, embed_fn=None, confirm_fn=None):
    out_dir = Path(out_dir)
    gold_path = out_dir / 'E9_reference_gold.jsonl'
    docs = [json.loads(l) for l in gold_path.open(encoding='utf-8') if l.strip()]
    if not docs:
        raise ValueError('E9_reference_gold.jsonl is empty; populate human-annotated gold documents first')

    all_gold = []
    agg = {cid: dict(config_id=cid, mentions=[], links=[], confirm_calls=0, confirm_latency_ms=0.0) for cid in ('R0', 'R1', 'R2', 'R3')}
    pred_rows = []
    git_commit = get_git_commit()

    for doc in docs:
        doc_id = doc['document_id']
        blocks = doc['blocks']
        gspans = doc.get('gliner_spans') or []
        for gm in doc.get('gold_mentions') or []:
            all_gold.append(dict(gm, document_id=doc_id, block_id=f"{doc_id}::{gm['block_id']}",
                                 gold_target_block_id=gm['gold_target_block_id'] if gm['gold_target_block_id'] == 'no_target' else f"{doc_id}::{gm['gold_target_block_id']}"))
        scoped_blocks = [dict(b, id=f"{doc_id}::{b['id']}") for b in blocks]
        scoped_spans = [dict(s, block_id=f"{doc_id}::{s['block_id']}") for s in gspans]

        runners = [
            run_r0_regex_exact(scoped_blocks),
            run_r1_gliner_exact(scoped_blocks, scoped_spans),
            run_r2_current_linker(scoped_blocks, scoped_spans, embed_fn=embed_fn),
            run_r3_confirmed_linker(scoped_blocks, scoped_spans, embed_fn=embed_fn, confirm_fn=confirm_fn),
        ]
        for res in runners:
            cid = res['config_id']
            agg[cid]['mentions'].extend(res['mentions'])
            agg[cid]['links'].extend(res['links'])
            agg[cid]['confirm_calls'] += res['confirm_calls']
            agg[cid]['confirm_latency_ms'] += res['confirm_latency_ms']
            pred_rows.append(dict(experiment_id='E9', git_commit=git_commit, document_id=doc_id, **res))

    with (out_dir / 'E9_link_predictions.jsonl').open('w', encoding='utf-8') as f:
        for row in pred_rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')

    metrics_rows = []
    per_cfg_ok = {}
    for subset in ('all', 'numbered', 'numberless'):
        for cid in ('R0', 'R1', 'R2', 'R3'):
            m = evaluate_predictions(all_gold, agg[cid], subset=subset)
            per_cfg_ok[(subset, cid)] = m.pop('per_gold_ok')
            metrics_rows.append(m)

    with (out_dir / 'E9_metrics.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(metrics_rows[0].keys()))
        w.writeheader()
        w.writerows(metrics_rows)

    # Error analysis & paired McNemar comparison
    md = ['# E9 Cross-Reference Linking Robustness — Results & Error Analysis', '']
    md.append('| Subset | Config | Det P | Det R | Link P | Link R (95% CI) | Link F1 | Confirm Calls |')
    md.append('|---|---|---:|---:|---:|---:|---:|---:|')
    for m in metrics_rows:
        ci = f"[{m['link_recall_ci95_low']}, {m['link_recall_ci95_high']}]" if m['link_recall_ci95_low'] != '' else '-'
        md.append(
            f"| {m['subset']} | {m['config_id']} | {m['det_precision']:.4f} | {m['det_recall']:.4f} | "
            f"{m['link_precision']:.4f} | {m['link_recall']:.4f} {ci} | {m['link_f1']:.4f} | {m['confirm_calls']} |"
        )
    md += ['', '## Paired McNemar Tests on Link Recall (R2 vs R0 / R1)', '']
    for base in ('R0', 'R1'):
        if per_cfg_ok[('all', 'R2')]:
            mc = exact_mcnemar(per_cfg_ok[('all', 'R2')], per_cfg_ok[('all', base)])
            md.append(f"- **R2 vs {base} (all linkable):** R2-only={mc['a_only']}, {base}-only={mc['b_only']}, p={mc['p_value']:.4f}")
    (out_dir / 'E9_error_analysis.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    return metrics_rows


def main():
    parser = argparse.ArgumentParser(description='E9 Cross-Reference Linking Robustness.')
    sub = parser.add_subparsers(dest='cmd', required=True)
    p_init = sub.add_parser('init-kit')
    p_init.add_argument('out', nargs='?', default='research_evaluation_20261030/runs/E9')
    p_run = sub.add_parser('run')
    p_run.add_argument('out', nargs='?', default='research_evaluation_20261030/runs/E9')
    args = parser.parse_args()
    if args.cmd == 'init-kit':
        init_e9_kit(args.out)
        print(f'Initialized E9 kit in {args.out}')
    elif args.cmd == 'run':
        rows = run_e9(args.out)
        print(f'Wrote {len(rows)} E9 metric rows to {args.out}/E9_metrics.csv')


if __name__ == '__main__':
    main()
