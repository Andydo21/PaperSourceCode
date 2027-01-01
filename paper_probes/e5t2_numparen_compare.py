"""Number-paren relink: final D labels per changed (set, question) before vs after appending the rerun rows
(the before state = the relink raw files without their last rows). Run from final_results_20261212."""
import io, sys, builtins
sys.path.insert(0, '.')
import build_final_results as b
NEW = {'gold': 6, 'retrieved': 19}   # rows appended by the number-paren rerun per model
MODELS = {'Gemini Lite': 'gemini-3.5-flash-lite', 'Gemini Flash': 'gemini-3.5-flash'}
real = builtins.open
def run(cut):
    def op(p, *a, **k):
        f = real(p, *a, **k); s = str(p).replace('\\', '/')
        if cut and s.endswith('_relink/raw.jsonl') and 'r' == (a[0] if a else k.get('mode', 'r')):
            lines = f.readlines(); f.close(); n = NEW['gold' if '/fullpods_gold_' in s else 'retrieved']
            return io.StringIO(''.join(lines[:-n]))
        return f
    b.open = op
    return {n: b.load_set(n) for n in b.SETS }
old, new = run(True), run(False)
for n in new:
    o, w = old[n], new[n]
    ch = [q for q in w['qids'] if w['label'][('E5-D', q)] != o['label'][('E5-D', q)] or
          b.norm(next(r['final_answer'] for r in w['rows'] if r['config_id']=='E5-D' and r['question_id']==q)) !=
          b.norm(next(r['final_answer'] for r in o['rows'] if r['config_id']=='E5-D' and r['question_id']==q))]
    acc = lambda s: sum(s['correct'][('E5-D', q)] for q in s['qids'])
    print(n, f"D correct {acc(o)} -> {acc(w)};", [(q[-3:], o['label'][('E5-D', q)], w['label'][('E5-D', q)]) for q in ch])
