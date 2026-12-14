"""Probe: the GLiNER2 passage-pair classifier (/rag/gliner2_passages, the RELATED_PASSAGE review) on the numberless
reference edges: source sentence vs target, and source sentence vs target + the table after a caption.
Run from MultiModelAndExtract after `. scratch/host.env.sh`, runtime up: $PY -X utf8 scratch/probe_reference_gliner_pairs.py"""
import os
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django  # noqa: E402

django.setup()
from extraction.models import LayoutExtractionRun  # noqa: E402

CASES = [('EVAL-1000154', 'table', True), ('EVAL-1000079', 'tabella precedente', True),
         ('EVAL-1000059', 'decision table', True), ('EVAL-1000048', 'quantization index tables', False),
         ('EVAL-1000059', 'Decision table', False), ('EVAL-1000123', 'WMH volumes and Cognition', False),
         ('EVAL-1000024', 'pooled table', False), ('EVAL-1000037', 'figure', False),
         ('EVAL-1000039', 'digital portrait', False), ('EVAL-1000079', 'tabella di Word', False),
         ('EVAL-1000142', 'Figure2', False), ('EVAL-1000185', 'PostgreSQL metadata store', False),
         ('EVAL-1000185', 'PostgreSQL DB heartbeat table', False)]


def sentence(text, quote):
    text = ' '.join(text.split())
    at = max(text.find(quote), 0)
    start = text.rfind('. ', 0, at) + 1
    end = text.find('. ', at + len(quote))
    return text[start:end + 1 if end >= 0 else len(text)].strip()


pairs, meta = [], []
for code, quote, correct in CASES:
    tree = LayoutExtractionRun.objects.filter(version__contract__contract_code=code, status='COMPLETED').latest('id').structure
    leaves = sorted(tree['leaves'], key=lambda l: l.get('reading_document_position') or 0)
    by_id = {l['chunk_id']: l for l in leaves}
    link = next(l for l in tree['knowledge_graph']['document_relations']['reference_proposals']
                if l['link_method'] == 'described_similarity' and l['from_quote'] == quote)
    ids = [l['chunk_id'] for l in leaves]
    after = leaves[ids.index(link['to_id']) + 1:ids.index(link['to_id']) + 3]
    table = next((l['text'] for l in after if l.get('layout_type') == 'table'), '')
    src, target = sentence(by_id[link['from_id']]['text'], quote), by_id[link['to_id']]['text'][:1500]
    for variant, tgt in (('cap', target), ('cap+tab', (target + '\n' + table)[:2500])):
        pairs.append(dict(id=f'{len(pairs)}', source=src, target=tgt))
        meta.append((code, quote, correct, variant))
decisions = requests.post('http://127.0.0.1:8010/rag/gliner2_passages', json=dict(pairs=pairs), timeout=1800).json()['decisions']
right = {'cap': 0, 'cap+tab': 0}
for (code, quote, correct, variant), d in zip(meta, decisions):
    s = [round(x['specific_subject_link'], 2) for x in d['scores']]
    top = [max(x, key=x.get) for x in d['scores']]
    right[variant] += d['accepted'] == correct
    print(f"{'ĐÚNG' if correct else 'SAI '} {variant:7} accepted={d['accepted']!s:5} specific={s} top={top} {code} {quote!r}")
print('quyết định đúng /13:', right)
