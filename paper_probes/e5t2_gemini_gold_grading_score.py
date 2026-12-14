"""E5T2 Gemini gold: An vs reviewer2 agreement, adjudication (An tie-break), accuracy + exact McNemar per model.
Works with An only (provisional) until reviewer2's CSV exists.
Run from MultiModelAndExtract: python -X utf8 ../paper_journal/probes/e5t2_gemini_gold_grading_score.py"""
import csv, json
from math import comb
from collections import Counter
from pathlib import Path

D = Path("research_evaluation_20261030/runs/E5T2/gemini_gold_grading_20261211")
H = D / "human"
key = json.loads((D / "key.json").read_text(encoding="utf-8"))
read = lambda p: {r["blind_id"]: r["label"].strip() for r in csv.DictReader(open(p, encoding="utf-8-sig"))}
ids = sorted(key["human"])
an = read(H / "E5T2_gemini_gold_graded_annotator_1_An.csv")
assert set(an) == set(ids)
kh_path = H / "E5T2_gemini_gold_graded_annotator_2_reviewer2.csv"
res = {"n_items": len(ids)}
if kh_path.exists():
    kh = read(kh_path)
    assert set(kh) == set(ids)
    a, b = [an[i] for i in ids], [kh[i] for i in ids]
    po = sum(x == y for x, y in zip(a, b)) / len(ids)
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[l] * cb[l] for l in set(a) | set(b)) / len(ids) ** 2
    res.update(agreement=po, kappa=(po - pe) / (1 - pe), disagreements=[(i, an[i], kh[i]) for i in ids if an[i] != kh[i]])
    with open(H / "E5T2_gemini_gold_adjudicated.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["blind_id", "final_label", "source"])
        for i in ids:
            w.writerow([i, an[i], "agree" if an[i] == kh[i] else "tie-break: first annotator (An)"])
    res["status"] = "final (An + reviewer2)"
else:
    res["status"] = "provisional (An only)"

hmap = {(key["human"][i]["question_id"], key["human"][i]["answer"]): an[i] for i in ids}
label, changed = {}, Counter()
for k, (ans, lab) in key["answers"].items():
    model, cfg, qid = k.split("|")
    new = hmap.get((qid, ans), lab)
    changed[model] += new != lab
    label[(model, cfg, qid)] = new
res["flash_lite_labels_changed"] = dict(changed)

def mcnemar(x, y):
    b_ = sum(p and not q for p, q in zip(x, y)); c_ = sum(q and not p for p, q in zip(x, y))
    m = b_ + c_
    return b_, c_, (min(1.0, 2 * sum(comb(m, k) for k in range(min(b_, c_) + 1)) / 2 ** m) if m else 1.0)

for model in sorted({m for m, _, _ in label}):
    qids = sorted({q for m, _, q in label if m == model})
    ok = {c: [label[(model, c, q)] == "correct" for q in qids] for c in ("E5-A", "E5-B", "E5-C", "E5-D")}
    pc, pb = mcnemar(ok["E5-D"], ok["E5-C"]), mcnemar(ok["E5-D"], ok["E5-B"])
    lo, hi = sorted([pc[2], pb[2]])
    holm = lambda p: min(1, 2 * lo) if p == lo else min(1, max(2 * lo, hi))
    res[model] = {"n": len(qids), "accuracy": {c: round(sum(v) / len(v), 4) for c, v in ok.items()},
                  "D_vs_C": [*pc, holm(pc[2])], "D_vs_B": [*pb, holm(pb[2])]}
(D / "summary_human.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=1))
