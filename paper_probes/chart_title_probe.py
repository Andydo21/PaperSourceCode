"""Which title blocks sit directly above a figure region in the same column (Surya layout labels and boxes only)?
Prints the split and examples; also Surya heading levels per page for slide-like documents.
Usage (from MultiModelAndExtract): $PY -X utf8 ../paper_journal/probes/chart_title_probe.py RUN_ID"""
import os, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from extraction.models import LayoutExtractionRun
run = LayoutExtractionRun.objects.get(id=int(sys.argv[1]))
blocks = {}
for l in run.structure['leaves']:
    blocks.setdefault(l['source_chunk_id'], l)
by_page = defaultdict(list)
for b in blocks.values():
    if b.get('bbox'):
        by_page[b['page_number']].append(b)
def below(title, page):
    x0, y0, x1, y1 = title['bbox']
    best = None
    for b in page:
        if b is title or b['bbox'][1] < y1 - 2:
            continue
        overlap = min(x1, b['bbox'][2]) - max(x0, b['bbox'][0])
        if overlap > .5 * min(x1 - x0, b['bbox'][2] - b['bbox'][0]) and (best is None or b['bbox'][1] < best['bbox'][1]):
            best = b
    return best
split = Counter()
for page, items in sorted(by_page.items()):
    for t in items:
        if t.get('layout_type') != 'title':
            continue
        nxt = below(t, items)
        kind = nxt.get('layout_type') if nxt else None
        chart = kind == 'figure' and nxt['bbox'][1] - t['bbox'][3] < 60
        split['chart' if chart else 'heading'] += 1
        if len(sys.argv) > 2 or page in (9, 24, 26, 27, 55, 56):
            print(page, 'CHART  ' if chart else 'HEADING', f"next={kind}", '|', t['text'][:60].replace('\n', ' '))
print('#', dict(split))
levels = Counter((b['page_number'], (b.get('structure_metadata') or {}).get('heading_level')) for b in blocks.values() if b.get('layout_type') == 'title')
pages = defaultdict(Counter)
for (p, lv), n in levels.items():
    pages[p][lv] += n
print('# titles per page by Surya level (first 8 pages):', {p: dict(c) for p, c in list(sorted(pages.items()))[:8]})
