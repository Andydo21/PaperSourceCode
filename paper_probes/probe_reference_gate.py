"""Probe: which reranker input gates numberless (described_similarity) reference edges best at question time?
Each edge gets hand-written questions about its SOURCE sentence (the case where the source is retrieved and the edge
would pull its target in). A correct edge should admit the target (logit >= 0), a wrong one should not.
  A  question vs target text                       (current gate)
  B  question vs source sentence + target text
  C  question vs source sentence + target + the table block right after a caption
Run from MultiModelAndExtract after `. scratch/host.env.sh`, runtime up: $PY -X utf8 scratch/probe_reference_gate.py"""
import os
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django  # noqa: E402

django.setup()
from extraction.models import LayoutExtractionRun  # noqa: E402

# (document, from_quote, edge correct?, questions about the source sentence) — correctness from the manual review
CASES = [
    ('EVAL-1000154', 'table', True, ['How do the total cost values compare across the three control strategies?',
                                     'Which control strategy gives the lowest total cost?']),
    ('EVAL-1000079', 'tabella precedente', True, ['Quali tempi di contatto si ottengono campionando il video di 21 secondi?']),
    ('EVAL-1000059', 'decision table', True, ['How did the revised type-D values change the ranges in the decision table?']),
    ('EVAL-1000048', 'quantization index tables', False, ['How is each compressed cluster decoded?']),
    ('EVAL-1000059', 'Decision table', False, ['What is in the decision table that uses revised type-D values?']),
    ('EVAL-1000123', 'WMH volumes and Cognition', False, ['Which cognition scores are associated with WMH volumes?']),
    ('EVAL-1000024', 'pooled table', False, ['How does the estimator extend Bayesian shrinkage to a multi-site setting?']),
    ('EVAL-1000037', 'figure', False, ['Was AI assistance used in preparing the paper?']),
    ('EVAL-1000039', 'digital portrait', False, ['What is used as the reference when measuring production sensitivity?']),
    ('EVAL-1000079', 'tabella di Word', False, ['Su che cosa si può stampare la griglia per le misure?']),
    ('EVAL-1000142', 'Figure2', False, ['What does the full plot of the distribution function P_Q(r) show?']),
    ('EVAL-1000185', 'PostgreSQL metadata store', False, ['Where are subtasks and their execution metadata stored?']),
    ('EVAL-1000185', 'PostgreSQL DB heartbeat table', False, ['How often do executors send heartbeats and where are they stored?']),
]


def sentence(text, quote):
    text = ' '.join(text.split())
    at = max(text.find(quote), 0)
    start = text.rfind('. ', 0, at) + 1
    end = text.find('. ', at + len(quote))
    return text[start:end + 1 if end >= 0 else len(text)].strip()


def score(query, passages):
    return requests.post('http://127.0.0.1:8010/rag/rerank', json=dict(query=query, passages=passages), timeout=300).json()['scores']


hits = dict(A=0, B=0, C=0)
total = 0
for code, quote, correct, questions in CASES:
    run = LayoutExtractionRun.objects.filter(version__contract__contract_code=code, status='COMPLETED').latest('id')
    tree = run.structure
    leaves = sorted(tree['leaves'], key=lambda l: l.get('reading_document_position') or 0)
    by_id = {l['chunk_id']: l for l in leaves}
    link = next(l for l in tree['knowledge_graph']['document_relations']['reference_proposals']
                if l['link_method'] == 'described_similarity' and l['from_quote'] == quote)
    target = by_id[link['to_id']]['text']
    ids = [l['chunk_id'] for l in leaves]
    after = leaves[ids.index(link['to_id']) + 1:ids.index(link['to_id']) + 3]
    table = next((l['text'] for l in after if l.get('layout_type') == 'table'), '')
    src = sentence(by_id[link['from_id']]['text'], quote)
    passages = dict(A=target[:2000], B=(src + '\n' + target)[:2000], C=(src + '\n' + target + '\n' + table)[:2000])
    print(f"{'ĐÚNG' if correct else 'SAI '} {code} {quote!r}")
    for q in questions:
        logits = dict(zip(passages, score(q, list(passages.values()))))
        total += 1
        for k, v in logits.items():
            hits[k] += (v >= 0) == correct
        print('   ' + '  '.join(f'{k} {v:6.2f}{"+" if v >= 0 else "-"}' for k, v in logits.items()) + f'  | {q}')
print(f"quyết định đúng (đúng→giữ, sai→loại) trên {total} câu hỏi: " + ', '.join(f'{k} {v}' for k, v in hits.items()))
