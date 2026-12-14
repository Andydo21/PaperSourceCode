"""Score the labelled pairs of rerank_reference_pairs.json with bge-reranker-v2-m3 (runtime /rag/rerank, pairs mode) as
(query = sentence holding the mention, passage = target) and as (query = mention only, passage = target).
Usage (from MultiModelAndExtract, runtime up, GPU free): $PY -X utf8 ../paper_journal/probes/rerank_reference_score.py"""
import json, sys
import requests
pairs = json.load(open('../paper_journal/probes/rerank_reference_pairs.json', encoding='utf-8'))
for p in pairs:
    if p['mention'] == 'Decision table':   # inside the caption of Table 4, linked to Table 2: wrong
        p['right'] = False
def score(query_key):
    body = dict(pairs=[[p[query_key], p['passage']] for p in pairs])
    response = requests.post('http://127.0.0.1:8010/rag/rerank', json=body, timeout=600)
    response.raise_for_status()
    return response.json()['scores']
for key in ('sentence', 'mention'):
    scores = score(key)
    print(f'\n== query = {key}')
    for p, s in sorted(zip(pairs, scores), key=lambda t: -t[1]):
        print(f"{s:8.3f}  {str(p['right']):5}  {p['code']}  {p['mention'][:35]!r}")
    right = [s for p, s in zip(pairs, scores) if p['right'] is True]
    wrong = [s for p, s in zip(pairs, scores) if p['right'] is False]
    print(f'right: min {min(right):.3f}  wrong: max {max(wrong):.3f}  separable: {min(right) > max(wrong)}')
