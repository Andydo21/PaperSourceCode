"""Material for drafting test questions (TEST_PROTOCOL.md): for unused arXiv documents, print headings, every table,
caption and footnote in full, and the first paragraph of each section, each chunk with a short id (D<doc>.<n>).
Documents with tables come first. Usage (from MultiModelAndExtract, after `. scratch/host.env.sh`):
  $PY -X utf8 ../paper_journal/probes/question_material.py <batch_number> [<batch_size>=10]
Writes ../paper_journal/question_drafts/material/batch_<n>.md and appends short id -> chunk_id to chunk_key.json."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django  # noqa: E402

django.setup()
from extraction.models import LayoutExtractionRun  # noqa: E402

DRAFTS = Path('../paper_journal/question_drafts')
seen = set(json.loads((DRAFTS/'arxiv_seen_during_development.json').read_text()))
batch, size = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 10
runs = {}
for run in LayoutExtractionRun.objects.filter(status='COMPLETED', version__contract__contract_code__startswith='EVAL-') \
        .select_related('version__contract').order_by('id'):
    vid = run.version.contract.contract_code[5:]
    if int(vid) >= 1000021 and vid not in seen:
        runs[vid] = run
order = sorted(runs, key=lambda v: (-sum(l.get('layout_type') == 'table' for l in runs[v].structure['leaves']), v))
chosen = order[(batch-1)*size: batch*size]
key_path = DRAFTS/'chunk_key.json'
key = json.loads(key_path.read_text(encoding='utf-8')) if key_path.exists() else {}
FULL = {'table', 'caption', 'figure_caption', 'footnote', 'formula', 'equation'}
lines = [f'# Material batch {batch} ({len(chosen)} documents)', '']
for vid in chosen:
    run = runs[vid]
    leaves = sorted(run.structure['leaves'], key=lambda l: (type(l.get('reading_document_position')) is not int,
                                                             l.get('reading_document_position') or 0))
    lines += [f'## D{vid}  {run.version.contract.title[:120]}  (run {run.id}, {len(leaves)} chunks)', '']
    paragraphs_after_title = 0
    for n, leaf in enumerate(leaves):
        sid = f'D{vid}.{n}'
        key[sid] = dict(version_id=int(vid), run_id=run.id, chunk_id=leaf['chunk_id'])
        text = ' '.join(leaf['text'].split())
        layout = leaf.get('layout_type') or ''
        if layout in FULL:
            lines.append(f'- **{sid}** [{layout}] {text[:2500]}')
        elif layout in ('title', 'section_header'):
            lines.append(f'- {sid} [{layout}] {text[:160]}')
            paragraphs_after_title = 0
        elif layout in ('page_header', 'page_footer') or len(text) < 60:
            continue  # figure labels, axis ticks and running heads are not question material
        elif paragraphs_after_title < 2 or n < 3:
            lines.append(f'- {sid} [{layout}] {text[:600]}')
            paragraphs_after_title += 1
    lines.append('')
(DRAFTS/'material').mkdir(exist_ok=True)
(DRAFTS/'material'/f'batch_{batch}.md').write_text('\n'.join(lines), encoding='utf-8')
key_path.write_text(json.dumps(key, ensure_ascii=False), encoding='utf-8')
print('batch', batch, 'documents', chosen, 'of', len(order), 'unused;', len('\n'.join(lines)), 'chars')
