"""E9 reference-linking audit (advisor checklist item 2).

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e9_audit.py build    # worksheet + reproduce metrics
  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e9_audit.py score    # metrics on audited gold

build: rescore the stored live predictions (E9_link_predictions.jsonl, no re-run) against E9_reference_gold.jsonl,
       assert the result reproduces E9_metrics.csv, then write E9/audit/E9_audit_worksheet.csv with every gold mention
       plus every predicted link / R0 mention that matches no gold item, each with block and target text.
score: apply audit verdicts (E9/audit/E9_audit_verdicts.json) to a COPY of the gold and rescore. Original gold untouched.
"""
import ast
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.exp_protocol import exact_mcnemar  # noqa: E402
from evaluation.runners.e9_reference_robustness import evaluate_predictions  # noqa: E402

E9 = Path('research_evaluation_20261030/runs/E9')
OUT = E9 / 'audit'
CFGS = ('R0', 'R1', 'R2', 'R3')


def load():
    gold_docs = [json.loads(l) for l in (E9 / 'E9_reference_gold.jsonl').open(encoding='utf-8') if l.strip()]
    blocks = {}
    for l in (E9 / 'E9_live_blocks_and_spans.jsonl').open(encoding='utf-8'):
        d = json.loads(l)
        blocks[d['document_id']] = {b['id']: b for b in d['blocks']}
    preds = {}
    for l in (E9 / 'E9_link_predictions.jsonl').open(encoding='utf-8'):
        r = json.loads(l)
        lit = lambda v: ast.literal_eval(v) if isinstance(v, str) else v
        preds[(r['document_id'], r['config_id'])] = dict(mentions=lit(r['mentions']), links=lit(r['links']),
                                                         confirm_calls=int(r['confirm_calls']), confirm_latency_ms=float(r['confirm_latency_ms']))
    return gold_docs, blocks, preds


def scoped(gold_docs, preds):
    """Prefix ids with the document so blocks from different documents never collide (same as run_e9)."""
    golds, agg = [], {c: dict(config_id=c, mentions=[], links=[], confirm_calls=0, confirm_latency_ms=0.0) for c in CFGS}
    for doc in gold_docs:
        d = doc['document_id']
        for g in doc['gold_mentions']:
            t = g['gold_target_block_id']
            golds.append(dict(g, block_id=f"{d}::{g['block_id']}", gold_target_block_id=t if t == 'no_target' else f'{d}::{t}'))
        for c in CFGS:
            p = preds[(d, c)]
            agg[c]['mentions'] += [dict(m, block_id=f"{d}::{m['block_id']}") for m in p['mentions']]
            agg[c]['links'] += [dict(l, from_id=f"{d}::{l['from_id']}", to_id=f"{d}::{l['to_id']}") for l in p['links']]
            agg[c]['confirm_calls'] += p['confirm_calls']
            agg[c]['confirm_latency_ms'] += p['confirm_latency_ms']
    return golds, agg


def metrics(golds, agg):
    rows, ok = [], {}
    for subset in ('all', 'numbered', 'numberless'):
        for c in CFGS:
            m = evaluate_predictions(golds, agg[c], subset=subset)
            ok[(subset, c)] = m.pop('per_gold_ok')
            rows.append(m)
    return rows, ok


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def overlap(a0, a1, b0, b1):
    return None not in (a0, a1, b0, b1) and min(a1, b1) > max(a0, b0)


def build():
    gold_docs, blocks, preds = load()
    golds, agg = scoped(gold_docs, preds)
    rows, _ = metrics(golds, agg)
    old = {(r['config_id'], r['subset']): r for r in csv.DictReader((E9 / 'E9_metrics.csv').open(encoding='utf-8'))}
    for r in rows:  # self-check: stored predictions + stored gold reproduce the published metrics
        o = old[(r['config_id'], r['subset'])]
        assert (r['det_tp'], r['link_tp'], r['pred_links']) == (int(o['det_tp']), int(o['link_tp']), int(o['pred_links'])), (r, o)
    txt = lambda d, bid: (blocks[d].get(bid) or {}).get('text', '')[:400].replace('\n', ' ')
    W = []
    for doc in gold_docs:
        d = doc['document_id']
        P = {c: preds[(d, c)] for c in CFGS}
        for g in doc['gold_mentions']:
            row = dict(item_id=g['mention_id'], item_type='gold_mention', document_id=d, block_id=g['block_id'],
                       start=g['start'], end=g['end'], text=g['text'], kind=g['kind'], is_numbered=g['is_numbered'],
                       target_block_id=g['gold_target_block_id'])
            for c in CFGS:
                det = any(m['block_id'] == g['block_id'] and overlap(m['start'], m['end'], g['start'], g['end']) for m in P[c]['mentions'])
                lk = [l['to_id'] for l in P[c]['links'] if l['from_id'] == g['block_id']
                      and (overlap(l.get('from_char_start'), l.get('from_char_end'), g['start'], g['end'])
                           or (l.get('from_quote') or '').strip().lower() == g['text'].strip().lower())]
                row[f'{c}_detected'] = int(det)
                row[f'{c}_link'] = 'correct' if g['gold_target_block_id'] in lk else ('wrong:' + lk[0] if lk else 'none')
            row['focus'] = ';'.join(f for f, cond in (
                ('regex_ok_gliner_missed', row['R0_link'] == 'correct' and row['R1_detected'] == 0),
                ('numberless', not g['is_numbered']),
                ('wrong_link', any(row[f'{c}_link'].startswith('wrong') for c in CFGS))) if cond)
            row.update(block_text=txt(d, g['block_id']), target_text=txt(d, g['gold_target_block_id']))
            W.append(row)
        gl = [g for g in doc['gold_mentions']]
        seen = set()
        for c in CFGS:  # predicted links that match no gold mention -> either a wrong link or a reference missing from gold
            for l in P[c]['links']:
                if any(g['block_id'] == l['from_id'] and g['gold_target_block_id'] == l['to_id'] for g in gl):
                    continue
                key = (l['from_id'], l.get('from_char_start'), l['to_id'])
                if key in seen:
                    continue
                seen.add(key)
                cfgs = [k for k in CFGS if any((x['from_id'], x.get('from_char_start'), x['to_id']) == key for x in P[k]['links'])]
                W.append(dict(item_id=f"{d}_link{len(seen):03d}", item_type='unmatched_pred_link', document_id=d, block_id=l['from_id'],
                              start=l.get('from_char_start'), end=l.get('from_char_end'), text=l.get('from_quote', ''), kind=l.get('kind', ''),
                              is_numbered=l.get('is_numbered'), target_block_id=l['to_id'], focus='wrong_link_or_missing_gold',
                              predicted_by=','.join(cfgs), block_text=txt(d, l['from_id']), target_text=txt(d, l['to_id'])))
        for m in P['R0']['mentions']:  # regex mentions not in gold: false positive of regex or reference missing from gold
            if not any(g['block_id'] == m['block_id'] and overlap(m['start'], m['end'], g['start'], g['end']) for g in gl):
                W.append(dict(item_id=f"{d}_r0m_{m['block_id']}_{m['start']}", item_type='unmatched_R0_mention', document_id=d,
                              block_id=m['block_id'], start=m['start'], end=m['end'], text=m['text'], kind=m['kind'],
                              is_numbered=m['is_numbered'], focus='regex_mention_not_in_gold', block_text=txt(d, m['block_id'])))
    keys = list(dict.fromkeys(k for r in W for k in r))
    write_csv(OUT / 'E9_audit_worksheet.csv', [{k: r.get(k, '') for k in keys} for r in W])
    print(len(W), 'worksheet rows;', {t: sum(r['item_type'] == t for r in W) for t in ('gold_mention', 'unmatched_pred_link', 'unmatched_R0_mention')})
    print('focus:', {f: sum(f in (r.get('focus') or '') for r in W) for f in ('regex_ok_gliner_missed', 'numberless', 'wrong_link')})
    print('metrics reproduced from stored predictions: OK')


def apply_verdicts(gold_docs, V, W):
    """Copy of the gold with the audit verdicts applied, plus the change log."""
    audited, log = json.loads(json.dumps(gold_docs)), []
    for doc in audited:
        d = doc['document_id']
        keep = []
        for g in doc['gold_mentions']:
            v = V[g['mention_id']]
            if v['verdict'] == 'not_a_reference':
                log.append(dict(item_id=g['mention_id'], change='removed', **v)); continue
            if v['verdict'] == 'wrong_target':
                log.append(dict(item_id=g['mention_id'], change=f"target {g['gold_target_block_id']} -> {v['correct_target']}", **v))
                g = dict(g, gold_target_block_id=v['correct_target'])
            keep.append(g)
        for iid, v in V.items():  # references the gold missed
            w = W[iid]
            if w['document_id'] != d or w['item_type'] == 'gold_mention' or v['verdict'] != 'missing_gold_reference':
                continue
            same = [g for g in keep if g['block_id'] == w['block_id'] and overlap(g['start'], g['end'], int(w['start']), int(w['end']))]
            if same:  # span already in gold (or added from another row): fix its target if the audit says it is wrong
                tgt = v.get('correct_target') or w['target_block_id']
                if tgt and same[0]['gold_target_block_id'] != tgt:
                    log.append(dict(item_id=iid, change=f"target of {same[0]['mention_id']} {same[0]['gold_target_block_id']} -> {tgt}", **v))
                    keep[keep.index(same[0])] = dict(same[0], gold_target_block_id=tgt)
                continue
            keep.append(dict(mention_id=iid, document_id=d, block_id=w['block_id'], start=int(w['start']), end=int(w['end']),
                             text=w['text'], kind=w['kind'] or 'other', is_numbered=w['is_numbered'] == 'True',
                             gold_target_block_id=v.get('correct_target') or w['target_block_id'] or 'no_target',
                             reason='added by AI audit'))
            log.append(dict(item_id=iid, change='added', **v))
        doc['gold_mentions'] = keep
    return audited, log


def score():
    gold_docs, blocks, preds = load()
    V = json.loads((OUT / 'E9_audit_verdicts.json').read_text(encoding='utf-8'))
    W = {r['item_id']: r for r in csv.DictReader((OUT / 'E9_audit_worksheet.csv').open(encoding='utf-8'))}
    assert set(V) == set(W), (len(V), len(W), sorted(set(W) - set(V))[:5])
    audited, log = apply_verdicts(gold_docs, V, W)
    with (OUT / 'E9_reference_gold_audited.jsonl').open('w', encoding='utf-8') as f:
        for doc in audited:
            f.write(json.dumps(dict(doc, provenance='Gemini Neon gold, re-audited by Claude Sonnet (AI); no human audit recorded'), ensure_ascii=False) + '\n')
    if log:
        write_csv(OUT / 'E9_audit_changes.csv', [{k: str(r.get(k, '')) for k in ('item_id', 'change', 'verdict', 'correct_target', 'reason')} for r in log])
    golds, agg = scoped(audited, preds)
    rows, ok = metrics(golds, agg)
    write_csv(OUT / 'E9_metrics_audited.csv', rows)
    old = {(r['config_id'], r['subset']): r for r in csv.DictReader((E9 / 'E9_metrics.csv').open(encoding='utf-8'))}
    md = ['# E9 metrics before and after the AI audit of the gold', '',
          'Gold: Gemini Neon draft, audited by a Claude Sonnet subagent (AI). No human audit is recorded, so this gold is not independently human-verified.',
          f'Changes: {len(log)} (see `E9_audit_changes.csv`). Predictions are the stored live run (no re-run).', '',
          '| subset | config | gold | det P | det R | det F1 | link P | link R | link F1 | det F1 before | link F1 before |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        o = old[(r['config_id'], r['subset'])]
        md.append(f"| {r['subset']} | {r['config_id']} | {r['gold_mentions']} | {r['det_precision']:.3f} | {r['det_recall']:.3f} | {r['det_f1']:.3f} | "
                  f"{r['link_precision']:.3f} | {r['link_recall']:.3f} | {r['link_f1']:.3f} | {float(o['det_f1']):.3f} | {float(o['link_f1']):.3f} |")
    md += ['', '## Paired exact McNemar on link recall (all linkable gold)', '']
    for a, b in (('R2', 'R0'), ('R2', 'R1'), ('R3', 'R0'), ('R3', 'R1'), ('R3', 'R2')):
        mc = exact_mcnemar(ok[('all', a)], ok[('all', b)])
        md.append(f"- {a} vs {b}: {a}-only {mc['a_only']}, {b}-only {mc['b_only']}, p = {mc['p_value']:.4f}")
    Wl = list(W.values())
    md += ['', '## Focus cases (advisor list)', '',
           f"- Regex links correctly but GLiNER2 misses the mention: {', '.join(r['item_id'] for r in Wl if 'regex_ok_gliner_missed' in r['focus'])}.",
           f"- Numberless references in gold: {sum(r['is_numbered'] == 'False' for r in Wl if r['item_type'] == 'gold_mention')}; "
           'no configuration links any of them (link recall 0 in every row above).',
           f"- Wrong links (a configuration links a gold mention to another block): {sum('wrong_link' in r['focus'] and r['item_type'] == 'gold_mention' for r in Wl)} gold mentions; "
           f"predicted links that match no gold item: {sum(r['item_type'] == 'unmatched_pred_link' for r in Wl)}, of which the audit judged "
           f"{sum(V[r['item_id']]['verdict'] == 'missing_gold_reference' for r in Wl if r['item_type'] == 'unmatched_pred_link')} correct (missing from gold) and "
           f"{sum(V[r['item_id']]['verdict'] == 'wrong_prediction' for r in Wl if r['item_type'] == 'unmatched_pred_link')} wrong.",
           '', '## Limits', '',
           '- Pooling bias: the audit could only add references that some configuration (or the regex) had predicted. References no system found are not searched, '
           'so recall is an upper bound and precision of the predicting systems rises after the audit.',
           '- Audit by one AI (Claude Sonnet), from the OCR text, without the PDF page images. No human audit.',
           '- 4 documents, 122 mentions, 3 numberless: too few for conclusions on numberless references.']
    cc = {c: (agg[c]['confirm_calls'], agg[c]['confirm_latency_ms']) for c in CFGS}
    md += ['', f"LLM confirmation in this 4-document gold subset: R3 {cc['R3'][0]} calls (stored cache-lookup time {cc['R3'][1]:.2f} ms). "
           'Real API cost is reported separately in `E6_E9_LATENCY_REPORT.md` (cold runs).']
    (OUT / 'E9_audit_report.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    print('\n'.join(md))


if __name__ == '__main__':
    {'build': build, 'score': score}[sys.argv[1]]()
