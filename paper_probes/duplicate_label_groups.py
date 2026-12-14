"""For each (document, label) opening more than one block: the layouts, pages and openings of those blocks, to tell a
caption repeated inside its own table/figure region from two different items with one number."""
import os, re, sys
from collections import defaultdict, Counter
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from django.db.models import Max
from extraction.models import LayoutExtractionRun
OPEN = re.compile(r'\s*(?:\([a-z]\)\s*)*(Table|Tab\.|Fig\.?|Figure)\s*([IVX]+|\d+[a-z]?)\b', re.I)
kinds = Counter()
for row in LayoutExtractionRun.objects.filter(status='COMPLETED').values('version__contract__contract_code').annotate(id=Max('id')):
    tree = LayoutExtractionRun.objects.get(id=row['id']).structure or {}
    groups = defaultdict(dict)
    for l in tree.get('leaves', []):
        m = OPEN.match(l['text'])
        if m:
            groups[(m.group(1)[:3].lower(), m.group(2).upper())].setdefault(l.get('source_chunk_id') or l['chunk_id'], l)
    for label, blocks in groups.items():
        if len(blocks) > 1:
            same_text = len({re.sub(r'\W+', '', b['text'][:60].lower()) for b in blocks.values()}) == 1
            pages = {b.get('page_number') for b in blocks.values()}
            kinds['same opening' if same_text else 'different opening'] += 1
            print(row['version__contract__contract_code'], label, 'SAME' if same_text else 'DIFF', sorted(pages),
                  ' || '.join(f"{b.get('layout_type')}: {b['text'][:55]!r}" for b in blocks.values()))
print('#', dict(kinds))
