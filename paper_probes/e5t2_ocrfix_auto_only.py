"""E5T2 after the OCR amendment (frozen_20261213): accuracy + exact McNemar with protocol-grader (flash-lite) labels only,
i.e. build_final_results sets with the Claude/human overrides switched off. Run with the windows env python, -I not needed."""
import csv, os, sys
sys.path.insert(0, os.path.join(os.environ.get('E5T2_DIR', r'D:/Django_project/Contract_DL/MultiModelAndExtract/research_evaluation_20261030/runs/E5T2'), 'final_results_20261212'))
import build_final_results as b
out = []
for name, spec in b.SETS.items():
    b.SETS[name] = (spec[0], spec[1], spec[2], None, spec[4], spec[5])
    s = b.load_set(name); qs, ok = s['qids'], s['correct']
    acc = {f: sum(ok[(f, q)] for q in qs) for f in b.FMTS}
    row = {'set': name, **{f[-1]: acc[f] for f in b.FMTS}}
    p = {}
    for base in ('E5-C', 'E5-B'):
        d_only = sum(ok[('E5-D', q)] and not ok[(base, q)] for q in qs); b_only = sum(ok[(base, q)] and not ok[('E5-D', q)] for q in qs)
        p[base] = b.mcnemar(d_only, b_only); row[f'D_vs_{base[-1]}'] = f'{d_only}/{b_only}'; row[f'p_{base[-1]}'] = round(p[base], 4)
    lo, hi = sorted(p.values()); row['holm_small'] = round(min(1, 2 * lo), 4); row['holm_big'] = round(max(min(1, 2 * lo), hi), 4)
    row.update({f'tok_{f[-1]}': round(s['tokens'][f]) for f in b.FMTS})
    out.append(row); print(row)
with open(b.HERE / 'E5T2_ocrfix_auto_only.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
