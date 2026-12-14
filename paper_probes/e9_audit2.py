"""E9: second, independent AI audit of the reference gold, this time with the PDF page images (strengthens checklist item 2).

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e9_audit2.py build    # page images + blind input with image paths
  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/e9_audit2.py compare  # after E9/audit2/E9_audit2_verdicts.json exists

build: renders the PDF pages that hold each audited mention and its target (PyMuPDF, 110 dpi) and writes
       E9/audit2/E9_audit2_input_blind.csv = the same 149 blind items as audit 1 + page numbers and image paths.
       Auditor 2 never sees audit 1's verdicts.
compare: agreement between auditor 1 (text only) and auditor 2 (text + page images); metrics on the gold changed by
       auditor 2 alone and by the consensus (a change is applied only when both auditors make the same change).
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
sys.path.insert(0, str(Path(__file__).parent))
import e9_audit as A  # noqa: E402
from evaluation.exp_protocol import exact_mcnemar  # noqa: E402

DOCS = Path('research_evaluation_20261030/benchmark/mmlongbench_doc/documents')
PDF = {'MMLB-01': 'tacl_a_00660.pdf', 'MMLB-05': '2005.12872v3.pdf', 'MMLB-08': '2405.09818v1.pdf', 'MMLB-16': 'STEPBACK.pdf'}
OUT = A.E9 / 'audit2'


def build():
    import pymupdf
    _, blocks, _ = A.load()
    rows = list(csv.DictReader((A.OUT / 'E9_audit_input_blind.csv').open(encoding='utf-8-sig')))
    for d, f in PDF.items():  # page count must match the OCR run, else the mapping is wrong
        assert len(pymupdf.open(DOCS / f)) == max(b['page_number'] for b in blocks[d].values()), d
    (OUT / 'pages').mkdir(parents=True, exist_ok=True)
    need = set()
    for r in rows:
        d = r['document_id']
        for k, bid in (('mention', r['block_id']), ('target', r['target_block_id'])):
            b = blocks[d].get(bid)
            r[f'{k}_page'] = b['page_number'] if b else ''
            r[f'{k}_page_image'] = str((OUT / 'pages' / f"{d}_p{b['page_number']:03d}.png").resolve()) if b else ''
            if b:
                need.add((d, b['page_number']))
    for d, p in sorted(need):
        img = OUT / 'pages' / f'{d}_p{p:03d}.png'
        if not img.exists():
            pymupdf.open(DOCS / PDF[d])[p - 1].get_pixmap(dpi=110).save(img)
    A.write_csv(OUT / 'E9_audit2_input_blind.csv', rows)
    print(len(rows), 'items,', len(need), 'page images')


def kappa(a, b):
    n, cats = len(a), set(a) | set(b)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def change(v):  # what a verdict does to the gold
    return (v['verdict'], v.get('correct_target') or '') if v['verdict'] in ('wrong_target', 'missing_gold_reference') else (v['verdict'], '')


def compare():
    gold_docs, _, preds = A.load()
    W = {r['item_id']: r for r in csv.DictReader((A.OUT / 'E9_audit_worksheet.csv').open(encoding='utf-8'))}
    V1 = json.loads((A.OUT / 'E9_audit_verdicts.json').read_text(encoding='utf-8'))
    V2 = json.loads((OUT / 'E9_audit2_verdicts.json').read_text(encoding='utf-8'))
    assert set(V1) == set(V2) == set(W), sorted(set(W) ^ set(V2))[:5]
    ids = sorted(W)
    agree_v = [i for i in ids if V1[i]['verdict'] == V2[i]['verdict']]
    agree_c = [i for i in ids if change(V1[i]) == change(V2[i])]
    k = kappa([V1[i]['verdict'] for i in ids], [V2[i]['verdict'] for i in ids])
    dis = [dict(item_id=i, item_type=W[i]['item_type'], text=W[i]['text'], gold_target=W[i]['target_block_id'],
                a1_verdict=V1[i]['verdict'], a1_target=V1[i].get('correct_target', ''), a1_reason=V1[i]['reason'],
                a2_verdict=V2[i]['verdict'], a2_target=V2[i].get('correct_target', ''), a2_reason=V2[i]['reason'],
                a2_image_observation=V2[i].get('image_observation', '')) for i in ids if i not in agree_c]
    A.write_csv(OUT / 'E9_audit1_vs_audit2_disagreements.csv', dis or [dict(item_id='')])
    cons = {i: (V1[i] if i in agree_c else dict(verdict='ok' if W[i]['item_type'] == 'gold_mention' else 'wrong_prediction', correct_target='', reason='auditors disagree: gold kept'))
            for i in ids}
    old = {(r['config_id'], r['subset']): r for r in csv.DictReader((A.E9 / 'E9_metrics.csv').open(encoding='utf-8'))}
    md = ['# E9 gold: second independent AI audit with page images', '',
          'Auditor 1: Claude Sonnet subagent, OCR text only. Auditor 2: a fresh Claude Sonnet subagent, OCR text + rendered PDF page images, '
          'blind to auditor 1 and to which configuration predicted each item. Both are AI; no human audit is recorded.', '',
          f'Items: {len(ids)}. Same verdict: {len(agree_v)}/{len(ids)} ({len(agree_v) / len(ids):.3f}), Cohen kappa (verdict) {k:.3f}. '
          f'Same change to the gold (verdict and corrected target): {len(agree_c)}/{len(ids)}.', '',
          '| verdict | auditor 1 | auditor 2 |', '|---|---|---|']
    c1, c2 = Counter(v['verdict'] for v in V1.values()), Counter(v['verdict'] for v in V2.values())
    md += [f'| {v} | {c1[v]} | {c2[v]} |' for v in sorted(set(c1) | set(c2))]
    md += ['', '## Link and detection metrics under each gold', '',
           '| gold | config | gold mentions | det F1 | link P | link R | link F1 |', '|---|---|---|---|---|---|---|']
    res = {}
    for name, V in (('original', None), ('auditor 1', V1), ('auditor 2', V2), ('consensus', cons)):
        g = gold_docs if V is None else A.apply_verdicts(gold_docs, V, W)[0]
        golds, agg = A.scoped(g, preds)
        rows, ok = A.metrics(golds, agg)
        res[name] = ok
        for r in rows:
            if r['subset'] == 'all':
                md.append(f"| {name} | {r['config_id']} | {r['gold_mentions']} | {r['det_f1']:.3f} | {r['link_precision']:.3f} | "
                          f"{r['link_recall']:.3f} | {r['link_f1']:.3f} |")
    md += ['', '## Paired exact McNemar on link recall, per gold', '']
    for name, ok in res.items():
        md.append(f'- {name}: ' + '; '.join(
            f"{a} vs {b}: {a}-only {exact_mcnemar(ok[('all', a)], ok[('all', b)])['a_only']}, {b}-only {exact_mcnemar(ok[('all', a)], ok[('all', b)])['b_only']}, "
            f"p = {exact_mcnemar(ok[('all', a)], ok[('all', b)])['p_value']:.3f}" for a, b in (('R2', 'R0'), ('R3', 'R0'), ('R3', 'R2'))))
    md += ['', f'Disagreements: `E9_audit1_vs_audit2_disagreements.csv` ({len(dis)} rows). '
           'Consensus gold applies a change only when both auditors make the same change; otherwise the original gold item is kept.',
           '', 'Limits: both auditors are the same model family (Claude Sonnet); pooling bias as in audit 1; no human audit.']
    (OUT / 'E9_audit2_report.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    print('\n'.join(md))


assert round(kappa(list('aabb'), list('abab')), 3) == 0.0 and kappa(list('ab'), list('ab')) == 1.0

if __name__ == '__main__':
    {'build': build, 'compare': compare}[sys.argv[1]]()
