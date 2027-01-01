"""Probe: BGE reranker (BAAI/bge-reranker-v2-m3, production model) matches each footnote line to the table row that
carries its mark. Query = footnote line ("*2 : Cycle time based on ..."), passages = the table's rows; top-1 row and its
logit. E5T2 gold table+footnote pairs. Grading only (not pipeline): the top row is right when it contains the footnote's
own label as written ("*2", "1)", "(1)"); a footnote whose label is in no row is reported as "label not in table".

  HF_HUB_OFFLINE=1 ../Contract_DL/runtime/windows-env/Scripts/python.exe -X utf8 ../paper_journal/probes/e5t2_bge_footnote_rerank_probe.py
"""
import json
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

tok = AutoTokenizer.from_pretrained('scratch/a3-models/bge-reranker-v2-m3', local_files_only=True)
net = AutoModelForSequenceClassification.from_pretrained('scratch/a3-models/bge-reranker-v2-m3', local_files_only=True,
                                                         torch_dtype=torch.float16).eval().to('cuda')
T2 = Path('research_evaluation_20261030/runs/E5T2/frozen_20261128/E5_gold_evidence.jsonl')


@torch.inference_mode()
def scores(query, passages):
    out = []
    for i in range(0, len(passages), 16):
        batch = tok([[query, p] for p in passages[i:i + 16]], padding=True, truncation=True, max_length=512, return_tensors='pt').to('cuda')
        out += net(**batch).logits.view(-1).float().tolist()
    return out


right = wrong = absent = 0
for r in map(json.loads, T2.open(encoding='utf-8')):
    g = [x['production_source'] for x in r['gold_evidence']]
    t = [x for x in g if x.get('layout_type') == 'table']
    f = [x for x in g if x.get('layout_type') != 'table']
    if len(g) < 2 or not t or not f:
        continue
    rows = [x for x in t[0]['text'].split('\n') if x.strip()]
    if not rows:
        print(r['question_id'], 'table has no text'); continue
    for line in (l.strip() for x in f for l in x['text'].split('\n') if l.strip()):
        label = line.split()[0].rstrip(':.')
        if not any(c.isdigit() for c in label) or len(label) > 5:
            continue
        s = scores(line, rows)
        best = max(range(len(rows)), key=s.__getitem__)
        if not any(label in row for row in rows):
            absent += 1; verdict = 'label not in table'
        elif label in rows[best]:
            right += 1; verdict = 'RIGHT'
        else:
            wrong += 1; verdict = 'wrong'
        print(r['question_id'], label, f'{s[best]:+.2f}', verdict, '|', rows[best][:70].replace('\t', ' '))
print(f'right {right}  wrong {wrong}  label not in table {absent}')
