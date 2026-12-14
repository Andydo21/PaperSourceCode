"""Titles whose depth heading_depth() sets (printed number or back matter), with the level Surya gave, on every latest run.
Usage (from MultiModelAndExtract): $PY -X utf8 ../paper_journal/probes/heading_depth_audit.py"""
import os, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from django.db.models import Max
from extraction.models import LayoutExtractionRun
from extraction.services.document_structure_service import heading_depth
latest = LayoutExtractionRun.objects.filter(status='COMPLETED').values('version__contract__contract_code').annotate(id=Max('id'))
seen = Counter()
for row in latest:
    for n in (LayoutExtractionRun.objects.get(id=row['id']).structure or {}).get('nodes', []):
        if n.get('kind') in ('document',) or n.get('structure_source') == 'surya_source_parent':
            continue
        depth = heading_depth(n['title'])
        seen[(depth is not None, n.get('heading_level') == depth)] += 1
        if depth is not None:
            print(row['version__contract__contract_code'], depth, n.get('heading_level'), '|', n['title'][:90].replace('\n', ' '))
print('# (printed depth?, same as Surya level?):', dict(seen), file=sys.stderr)
