"""Protocol-grader (flash-lite auto) rows of Table e5t2, from the same raw sources as build_final_results.py, with and
without the relink D rows. Prints accuracy A-D, D vs C / D vs B (b/c, exact p) per set."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'MultiModelAndExtract/research_evaluation_20261030/runs/E5T2/final_results_20261212'))
import build_final_results as b

def auto(name, relink):
    raw, mode, model = b.SETS[name][:3]
    raw = raw if isinstance(raw, list) else [(raw, None)]
    if not relink: raw = [x for x in raw if '_relink' not in x[0]]
    lab = {}
    for path, rename in raw:
        got = {}
        for r in map(json.loads, open(b.E5T2 / path, encoding='utf-8')):
            if r['evidence_mode'] != mode or (model and r.get('model_id', model) != model) or r.get('ok') is False: continue
            if rename is not None and r['config_id'] not in rename: continue
            got[(rename[r['config_id']] if rename else r['config_id'], r['question_id'])] = r
        bg = {}
        p = (b.E5T2 / path).with_name('blind_grades.json')
        if p.exists():
            bg = {(k.split('||', 1)[0], b.norm(k.split('||', 1)[1])): v['label'] for k, v in json.loads(p.read_text(encoding='utf-8')).items()}
        for k, r in got.items():
            lab[k] = r.get('grade') or bg.get((r['question_id'], b.norm(r['final_answer'])))
    return lab

for name in b.SETS:
    for relink in (False, True):
        lab = auto(name, relink); qs = sorted({q for _, q in lab})
        ok = {k: v == 'correct' for k, v in lab.items()}
        acc = [sum(ok[(f, q)] for q in qs) / len(qs) for f in b.FMTS]
        t = []
        for base in ('E5-C', 'E5-B'):
            x = sum(ok[('E5-D', q)] and not ok[(base, q)] for q in qs); y = sum(ok[(base, q)] and not ok[('E5-D', q)] for q in qs)
            t.append(f'{x}/{y} p={b.mcnemar(x, y):.3f}')
        print(f"{name:24s} {'relink' if relink else 'before':6s} n={len(qs)} " + ' '.join(f'{a:.3f}' for a in acc), '| D vs C', t[0], '| D vs B', t[1])
