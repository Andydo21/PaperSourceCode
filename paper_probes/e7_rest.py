"""Remaining E7 items for human grading: all E3 and E6 items of the 232-item pool not yet in sample60.
E5 items are skipped because every E5 answer was human-graded in runs/E5/human_grading_20261128 (key question||answer).
Re-shuffled (seed fixed); blank sheets only; the sealed key is never sent to annotators.

  python -X utf8 paper_journal/probes/e7_rest.py
"""
import csv
import json
import random
from collections import Counter
from pathlib import Path

E7 = Path(r'D:\Django_project\Contract_DL\MultiModelAndExtract\research_evaluation_20261030\runs\E7')
OUT = E7 / 'rest132'
SEED = 20261129
key = json.loads((E7 / 'E7_blind_key.json').read_text(encoding='utf-8'))['key']
done = set(json.loads((E7 / 'sample60/SAMPLE_MANIFEST.json').read_text(encoding='utf-8'))['blind_ids'])
pick = sorted(b for b, k in key.items() if b not in done and not k['source_run'].startswith('E5'))
random.Random(SEED).shuffle(pick)
order = {b: i for i, b in enumerate(pick)}
OUT.mkdir(exist_ok=True)
for name in ('E7_annotator_1.csv', 'E7_annotator_2.csv'):
    rows = list(csv.DictReader((E7 / name).open(encoding='utf-8-sig')))
    assert all(not r['label'] for r in rows)
    sel = sorted((r for r in rows if r['blind_id'] in order), key=lambda r: order[r['blind_id']])
    assert len(sel) == len(pick)
    with (OUT / name).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(sel)
alloc = Counter(f"{key[b]['source_run']}|{key[b]['arm']}" for b in pick)
e3 = Counter(key[b]['question_id'] for b in list(done) + pick if key[b]['source_run'] == 'E3_qwen7b')
assert all(v == 2 for v in e3.values()) and len(e3) == 50  # after this round every E3 Qwen question has F and B graded
(OUT / 'MANIFEST.json').write_text(json.dumps(dict(seed=SEED, n=len(pick), allocation=dict(sorted(alloc.items())),
    excluded=dict(sample60=len(done), e5_graded_elsewhere=sum(k['source_run'].startswith('E5') for b, k in key.items() if b not in done)),
    blind_ids_in_order=pick), indent=1), encoding='utf-8')
print(len(pick), dict(sorted(alloc.items())))
