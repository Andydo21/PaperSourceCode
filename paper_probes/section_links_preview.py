"""Preview the section/page/name reference links on a stored run, without GLiNER2 (numbered model spans not included).
Usage (from MultiModelAndExtract): $PY -X utf8 ../paper_journal/probes/section_links_preview.py RUN_ID"""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from extraction.models import LayoutExtractionRun
from extraction.services.gliner_entity_service import (link_reference_entities, page_and_name_links, section_reference_spans,
                                                        source_layout_excluded, source_text_eligible)
tree = LayoutExtractionRun.objects.get(id=int(sys.argv[1])).structure
leaves = sorted([l for l in tree['leaves'] if source_text_eligible(l) and not source_layout_excluded(l)],
                key=lambda l: l.get('reading_document_position') or 0)
blocks = [dict(id=l['chunk_id'], text=l['text'], layout=l.get('layout_type'), page=l.get('page_number')) for l in leaves]
by = {b['id']: b for b in blocks}
links, labels = link_reference_entities(blocks, section_reference_spans(blocks), embed=lambda t: [[1.]] * len(t))
links += page_and_name_links(blocks)
print('numbered section labels:', labels, '| links:', len(links))
for l in links:
    print(f"p{by[l['from_id']]['page']:>3} {l['link_method']:<12} {l['from_quote'][:40]!r:<44} -> p{by[l['to_id']]['page']} {by[l['to_id']]['text'][:70]!r}")
