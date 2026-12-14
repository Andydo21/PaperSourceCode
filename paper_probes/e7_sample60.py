"""Stratified 60-item sample of the blind E7 sheets for independent human grading (seed fixed).
Strata = (arm, question stratum) from the sealed key; allocation proportional (largest remainder)."""
import csv, json, random, shutil, sys
from collections import defaultdict
from pathlib import Path
E7 = Path(sys.argv[1]); OUT = E7 / 'sample60'; N, SEED = 60, 20261128
key = json.loads((E7 / 'E7_blind_key.json').read_text(encoding='utf-8'))['key']
groups = defaultdict(list)
for b, k in sorted(key.items()): groups[(k['arm'], k['stratum'])].append(b)
quota = {g: N * len(v) / len(key) for g, v in groups.items()}
take = {g: int(q) for g, q in quota.items()}
for g in sorted(quota, key=lambda g: quota[g] - take[g], reverse=True)[:N - sum(take.values())]: take[g] += 1
rng = random.Random(SEED); pick = set()
for g in sorted(groups): pick |= set(rng.sample(groups[g], take[g]))
assert len(pick) == N
OUT.mkdir(exist_ok=True)
for name in ('E7_annotator_1.csv', 'E7_annotator_2.csv'):
    rows = list(csv.DictReader((E7 / name).open(encoding='utf-8-sig')))
    assert all(not r['label'] for r in rows)  # blank sheets only
    sel = [r for r in rows if r['blind_id'] in pick]; assert len(sel) == N
    w = csv.DictWriter((OUT / name).open('w', encoding='utf-8-sig', newline=''), list(rows[0])); w.writeheader(); w.writerows(sel)
shutil.copy(E7 / 'E7_blind_key.json', OUT / 'E7_blind_key.json')  # sealed; for scoring only, never sent to annotators
(OUT / 'SAMPLE_MANIFEST.json').write_text(json.dumps(dict(seed=SEED, n=N, allocation={f'{a}|{s}': n for (a, s), n in sorted(take.items())}, blind_ids=sorted(pick)), indent=1), encoding='utf-8')
print({f'{a}|{s}': n for (a, s), n in sorted(take.items())})
