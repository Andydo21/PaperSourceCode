"""Probe: when the query gate drops a CORRECT numberless reference edge, does single-document retrieval still reach
the referenced table (its caption or the table block after it) without the edge?
Run from MultiModelAndExtract after `. scratch/host.env.sh`, runtime + Qdrant + Neo4j up:
$PY -X utf8 scratch/probe_reference_direct_hit.py"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django  # noqa: E402

django.setup()
from extraction.models import LayoutExtractionRun  # noqa: E402
from extraction.services.contract_pipeline_service import retrieve_hybrid  # noqa: E402

CASES = [  # correct numberless edges, questions that need the referenced table
    ('EVAL-1000154', 'table', ['How do the total cost values compare across the three control strategies?',
                               'Which control strategy gives the lowest total cost?',
                               'What is the cost function value for MPC?']),
    ('EVAL-1000079', 'tabella precedente', ['Quali tempi di contatto si ottengono campionando il video di 21 secondi?',
                                            'Quali sono gli intertempi misurati sulle righe parallele?']),
    ('EVAL-1000059', 'decision table', ['How did the revised type-D values change the ranges in the decision table?',
                                        'What does the decision table using revised type-D values conclude?']),
]
for code, quote, questions in CASES:
    run = LayoutExtractionRun.objects.filter(version__contract__contract_code=code, status='COMPLETED').latest('id')
    tree = run.structure
    leaves = sorted(tree['leaves'], key=lambda l: l.get('reading_document_position') or 0)
    link = next(l for l in tree['knowledge_graph']['document_relations']['reference_proposals']
                if l['link_method'] == 'described_similarity' and l['from_quote'] == quote)
    ids = [l['chunk_id'] for l in leaves]
    i = ids.index(link['to_id'])
    wanted = {link['to_id']} | {l['chunk_id'] for l in leaves[i:i + 3] if l.get('layout_type') == 'table'}
    print(f'{code} {quote!r}: đích = {sorted(wanted)}')
    for q in questions:
        selected, coverage = retrieve_hybrid(q, tree, run.version)
        got = [s['chunk_id'] for s in selected]
        hit = sorted(wanted & set(got))
        print(f"   {'CÓ ' if hit else 'MẤT'} {hit} (nguồn có trong kết quả: {link['from_id'] in got}, {len(got)} đoạn) | {q}")
