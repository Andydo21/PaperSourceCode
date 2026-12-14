"""Rank every candidate of rerank_candidates.json with bge-reranker-v2-m3 on CPU (runtime env, cached model): does the
reranker's top candidate equal the linked target for right links, and do top score / margin separate right from wrong?
Usage: <runtime>/windows-env/Scripts/python.exe rerank_candidates_score.py rerank_candidates.json"""
import json, sys
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer
items = json.load(open(sys.argv[1], encoding='utf-8'))
tok = AutoTokenizer.from_pretrained('BAAI/bge-reranker-v2-m3', local_files_only=True)
net = AutoModelForSequenceClassification.from_pretrained('BAAI/bge-reranker-v2-m3', local_files_only=True).eval()
torch.set_num_threads(4)
def scores(query, passages):
    out = []
    for i in range(0, len(passages), 8):
        batch = tok([[query, p] for p in passages[i:i+8]], padding=True, truncation=True, max_length=512, return_tensors='pt')
        with torch.inference_mode():
            out += net(**batch).logits.view(-1).float().tolist()
    return out
for form in ('sentence', 'mention: sentence'):
    print(f'\n== query = {form}')
    for it in items:
        query = it['sentence'] if form == 'sentence' else f"{it['mention']}: {it['sentence']}"
        s = scores(query, [c['text'] for c in it['candidates']])
        ranked = sorted(zip(s, it['candidates']), key=lambda t: -t[0])
        top, second = ranked[0][0], ranked[1][0] if len(ranked) > 1 else float('-inf')
        linked_rank = next(i for i, (_, c) in enumerate(ranked, 1) if c['linked'])
        print(f"{str(it['right']):5} top {top:7.2f} margin {top-second:6.2f} n={len(ranked):2} linked@{linked_rank} "
              f"{it['code']} {it['mention'][:28]!r} -> top: {ranked[0][1]['text'][:50]!r}")
