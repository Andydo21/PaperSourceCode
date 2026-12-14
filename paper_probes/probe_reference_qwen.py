"""Probe: Qwen reference_check (confirm_described_references) on every numberless reference edge of the evaluation
runs, against the manual review. Run from MultiModelAndExtract after `. scratch/host.env.sh`, Qwen gateway up:
$PY -X utf8 scratch/probe_reference_qwen.py"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django  # noqa: E402

django.setup()
from django.test import override_settings  # noqa: E402
from extraction.models import LayoutExtractionRun  # noqa: E402
from extraction.services.contract_pipeline_service import confirm_described_references  # noqa: E402

# manual review: (document, from_quote) -> is the edge right?  (EVAL-1000142 'Figs. 1 and 2' is numbered, not here)
TRUTH = {('EVAL-1000154', 'table'): True, ('EVAL-1000079', 'tabella precedente'): True,
         ('EVAL-1000059', 'decision table'): True}
right = total = 0
with override_settings(A2_INFERENCE_CACHE_ENABLED=False):
    for run in LayoutExtractionRun.objects.filter(version__contract__contract_code__startswith='EVAL-', status='COMPLETED').order_by('id'):
        tree = run.structure
        proposals = [p for p in ((tree.get('knowledge_graph') or {}).get('document_relations') or {}).get('reference_proposals', [])
                     if p.get('link_method') == 'described_similarity']
        if not proposals:
            continue
        code = run.version.contract.contract_code
        checks = [(p['from_id'], p['to_id']) for p in proposals]
        confirmed, state = confirm_described_references(tree, checks)
        for p, pair in zip(proposals, checks):
            expected = TRUTH.get((code, p['from_quote']), False)
            said = pair in confirmed
            total += 1
            right += said == expected
            print(f"{'ok ' if said == expected else 'BAD'} {state} qwen={'giữ' if said else 'bỏ'} "
                  f"tay={'đúng' if expected else 'sai'} {code} {p['from_quote']!r} -> {p['to_quote']!r}")
print(f'{right}/{total}')
