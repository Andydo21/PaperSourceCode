"""Probe: BGE reranker scores of (sentence holding a numberless reference, each same-kind caption of the document)
for every described_similarity link. Run from MultiModelAndExtract after `. scratch/host.env.sh`, runtime up."""
import os
import re
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django  # noqa: E402

django.setup()
from extraction.models import LayoutExtractionRun  # noqa: E402

OPEN = re.compile(r'\s*(?:\(\w\)\s*)*(Table|TABLE|Fig\.?|Figure|FIGURE)\s*([IVX]+|\d+)', re.I)
for run in LayoutExtractionRun.objects.filter(version__contract__contract_code__startswith='EVAL-').order_by('id'):
    tree = run.structure or {}
    relations = (tree.get('knowledge_graph') or {}).get('document_relations') or {}
    links = [l for l in relations.get('reference_proposals', []) if l.get('link_method') == 'described_similarity']
    if not links:
        continue
    leaves = {l['chunk_id']: l for l in tree['leaves']}
    for link in links:
        src = ' '.join(leaves[link['from_id']]['text'].split())
        at = src.find(link['from_quote'])
        start = max(src.rfind('. ', 0, at) + 2, 0) if at >= 0 else 0
        end = src.find('. ', at + len(link['from_quote'])) if at >= 0 else -1
        sentence = src[start:end + 1 if end > 0 else len(src)][:400]
        kind = 'tab' if 'table' in link.get('reference_type', '') else 'fig'
        captions = [(cid, ' '.join(l['text'].split())[:300]) for cid, l in leaves.items()
                    if cid != link['from_id'] and (m := OPEN.match(l['text'])) and m.group(1)[:3].lower() == kind]
        scores = requests.post('http://127.0.0.1:8010/rag/rerank', timeout=300,
                               json=dict(pairs=[[sentence, c] for _, c in captions])).json()['scores'] if captions else []
        ranked = sorted(zip(scores, captions), reverse=True)
        print(f"{run.version.contract.contract_code} {link['from_quote']!r} -> {link['to_quote']!r}")
        print(f"   SENT: {sentence[:160]!r}")
        for s, (cid, c) in ranked[:3]:
            print(f"   {s:6.2f} {'*' if cid == link['to_id'] else ' '} {c[:90]!r}")
