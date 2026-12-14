"""E5T2 Qwen retrieved: agreement An vs reviewer2, adjudicate (An tie-break), accuracy + exact McNemar.
Run from MultiModelAndExtract: python -X utf8 ../paper_journal/probes/e5t2_qwen_retrieved_grading_score.py"""
import csv, json
from math import comb
from collections import Counter
from pathlib import Path

D = Path("research_evaluation_20261030/runs/E5T2/qwen_retrieved_grading_20261211")
H = D / "human"
key = json.loads((D / "key.json").read_text(encoding="utf-8"))
read = lambda p: {r["blind_id"]: r for r in csv.DictReader(open(p, encoding="utf-8-sig"))}
an = read(H / "E5T2_qwen_retrieved_graded_annotator_1_An.csv")
kh = read(H / "E5T2_qwen_retrieved_graded_annotator_2_reviewer2.csv")
ids = sorted(key["human"])
assert set(an) == set(kh) == set(ids), "blind ids differ"

a = [an[i]["label"].strip() for i in ids]
b = [kh[i]["label"].strip() for i in ids]
n = len(ids)
po = sum(x == y for x, y in zip(a, b)) / n
ca, cb = Counter(a), Counter(b)
pe = sum(ca[l] * cb[l] for l in set(a) | set(b)) / n / n
kappa = (po - pe) / (1 - pe)
dis = [(i, x, y) for i, x, y in zip(ids, a, b) if x != y]

with open(H / "E5T2_qwen_retrieved_adjudicated.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["blind_id", "final_label", "source"])
    for i, x, y in zip(ids, a, b):
        w.writerow([i, x, "agree" if x == y else "tie-break: first annotator (An)"])
final = dict(zip(ids, a))

# human override on flash-lite labels: match (qid, answer)
hmap = {(key["human"][i]["question_id"], key["human"][i]["answer"]): final[i] for i in ids}
label = {}
changed = 0
for k, (ans, lab) in key["answers"].items():
    cfg, qid = k.split("|")
    new = hmap.get((qid, ans), lab)
    changed += new != lab
    label[(cfg, qid)] = new
qids = sorted({q for _, q in label})
cfgs = sorted({c for c, _ in label})
ok = {c: [label[(c, q)] == "correct" for q in qids] for c in cfgs}

def mcnemar(x, y):
    b_ = sum(p and not q for p, q in zip(x, y)); c_ = sum(q and not p for p, q in zip(x, y))
    m = b_ + c_
    p = min(1.0, 2 * sum(comb(m, k) for k in range(min(b_, c_) + 1)) / 2 ** m) if m else 1.0
    return b_, c_, p

res = {"n_items": n, "agreement": po, "kappa": kappa, "disagreements": dis,
       "flash_lite_labels_changed": changed, "n_questions": len(qids),
       "accuracy": {c: sum(v) / len(v) for c, v in ok.items()}}
pc, pb = mcnemar(ok["E5-D"], ok["E5-C"]), mcnemar(ok["E5-D"], ok["E5-B"])
ps = sorted([pc[2], pb[2]])
holm = {ps[0]: min(1, 2 * ps[0]), ps[1]: min(1, max(2 * ps[0], ps[1]))}
res["D_vs_C"] = [*pc, holm[pc[2]]]
res["D_vs_B"] = [*pb, holm[pb[2]]]
(D / "summary_human.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=1))
