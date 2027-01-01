"""OCR-fix rerun: per set, correct counts per format before (without *_ocrfix sources) and after, and the questions
whose final label changed. Run from final_results_20261212. argv: set-name prefixes (default all)."""
import sys
sys.path.insert(0, '.')
import build_final_results as b
names = [n for n in b.SETS if not sys.argv[1:] or any(n.startswith(p) for p in sys.argv[1:])]
new = {n: b.load_set(n) for n in names}
for n in names:
    raw, *rest = b.SETS[n]
    b.SETS[n] = ([s for s in raw if '_ocrfix' not in s[0]] if isinstance(raw, list) else raw, *rest)
old = {n: b.load_set(n) for n in names}
for n in names:
    o, w = old[n], new[n]
    acc = lambda s, f: sum(s['correct'][(f, q)] for q in s['qids'])
    print(n, ' '.join(f"{f[-1]} {acc(o, f)}->{acc(w, f)}" for f in b.FMTS))
    ch = [(f[-1], q[-3:], o['label'][(f, q)], w['label'][(f, q)]) for f in b.FMTS for q in w['qids'] if o['label'][(f, q)] != w['label'][(f, q)]]
    print('   changed:', ch)
