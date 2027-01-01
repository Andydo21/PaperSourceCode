"""Probe: why RELATED_PASSAGE (bge-related-passages-v5: BGE-M3 top-5 -> reranker logit >= 0, top 2 -> GLiNER2 topic
review) rarely links an E5T2 table to its footnote block. Reranker logit both ways and BGE-M3 cosine per gold pair."""
import json
from pathlib import Path
import torch
from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer
RR = 'scratch/a3-models/bge-reranker-v2-m3'; EM = '../Contract_DL/runtime/models/bge-m3'
rt = AutoTokenizer.from_pretrained(RR, local_files_only=True)
rn = AutoModelForSequenceClassification.from_pretrained(RR, local_files_only=True, torch_dtype=torch.float16).eval().to('cuda')
et = AutoTokenizer.from_pretrained(EM, local_files_only=True)
en = AutoModel.from_pretrained(EM, local_files_only=True, torch_dtype=torch.float16).eval().to('cuda')
T2 = Path('research_evaluation_20261030/runs/E5T2/frozen_20261128/E5_gold_evidence.jsonl')
@torch.inference_mode()
def logit(a, b):
    x = rt([[a, b]], truncation=True, max_length=1024, return_tensors='pt').to('cuda'); return rn(**x).logits.item()
@torch.inference_mode()
def cos(a, b):
    x = et([a, b], padding=True, truncation=True, max_length=1024, return_tensors='pt').to('cuda')
    v = torch.nn.functional.normalize(en(**x).last_hidden_state[:, 0].float(), dim=1); return (v[0] @ v[1]).item()
for r in map(json.loads, T2.open(encoding='utf-8')):
    g = [x['production_source'] for x in r['gold_evidence']]
    t = [x for x in g if x.get('layout_type') == 'table']; f = [x for x in g if x.get('layout_type') != 'table']
    if len(g) < 2 or not t or not f or not t[0]['text'].strip(): continue
    a, b = t[0]['text'], f[0]['text']
    print(r['question_id'], f'table->fn {logit(a, b):+.2f}  fn->table {logit(b, a):+.2f}  cos {cos(a, b):.2f}', '|', b[:50].replace('\n', ' '))
