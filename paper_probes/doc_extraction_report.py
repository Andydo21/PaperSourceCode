"""Extraction and reference-link report for one ingested document (latest completed run of a contract code).
Same automatic rule as scratch/eval_references.py: a numbered link is right when the target block opens with the same
label and number; other links are listed for reading. Usage (from MultiModelAndExtract, after `. scratch/host.env.sh`):
  $PY -X utf8 ../paper_journal/probes/doc_extraction_report.py MMLB-01"""
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django  # noqa: E402

django.setup()
from extraction.models import LayoutExtractionRun  # noqa: E402

LABEL = re.compile(r'\b(Table|Fig\.?|Figure|Eq\.?|Equation)\s*\(?([IVX]+|\d+[a-z]?)\)?', re.I)
OPEN = re.compile(r'\s*(?:\([a-z]\)\s*)*(Table|Fig\.?|Figure)\s*([IVX]+|\d+[a-z]?)\b', re.I)
EQ_END = re.compile(r'\((\d+[a-z]?)\)\s*$')
KIND = {'tab': 'table', 'fig': 'figure', 'eq': 'equation', 'equ': 'equation'}


def label_of(text, layout):
    m = OPEN.match(text)
    if m:
        return KIND.get(m.group(1)[:3].lower()), m.group(2).upper()
    m = EQ_END.search(text.strip())
    return ('equation', m.group(1).upper()) if m and layout in ('formula', 'equation') else None


def short(text, n=110):
    return ' '.join(text.split())[:n]


code = sys.argv[1]
run = LayoutExtractionRun.objects.filter(version__contract__contract_code=code, status='COMPLETED').latest('id')
tree = run.structure
leaves = sorted(tree['leaves'], key=lambda l: l.get('reading_document_position') or 0)
by_id = {l['chunk_id']: l for l in leaves}
layouts = Counter(l.get('layout_type') for l in leaves)
print(f'== {code} run {run.id}: {run.total_pages} pages, {len(leaves)} chunks ({len(leaves)/max(run.total_pages,1):.1f}/page)')
print('   layout types:', dict(layouts.most_common()))
tables = [l for l in leaves if l.get('layout_type') == 'table']
status = Counter((l.get('structure_metadata') or {}).get('table_structure_status') or 'grid' for l in tables)
print('   tables:', len(tables), dict(status))
for t in tables:
    m = t.get('structure_metadata') or {}
    rows = m.get('table_rows') or []
    print(f"     p{t.get('page_number')} {m.get('table_structure_status') or 'grid'} rows={len(rows)} "
          f"cols={max((len(r) for r in rows), default=0)} merged={sum(1 for c in m.get('table_cells', []) if c.get('rowspan', 1) > 1 or c.get('colspan', 1) > 1)} | {short(t['text'], 90)}")
headings = [n for n in tree.get('nodes', []) if n.get('kind') not in ('document',)]
print('   heading nodes:', len(headings), '| e.g.', [short(n.get('title', ''), 40) for n in headings[:6]])
failed = [l for l in leaves if (l.get('ocr_status') or '') == 'failed']
print('   failed OCR regions:', len(failed))

relations = (tree.get('knowledge_graph') or {}).get('document_relations') or {}
links = relations.get('reference_proposals', [])
print(f"\n== reference links: {len(links)} (status {relations.get('status')}) by method {dict(Counter(l['link_method'] for l in links))}")
right = wrong = 0
manual = []
for link in links:
    src, tgt = by_id.get(link['from_id']), by_id.get(link['to_id'])
    if not src or not tgt:
        manual.append(('MISSING ENDPOINT', link, src, tgt))
        continue
    m = LABEL.search(link['from_quote'])
    want = (KIND.get(m.group(1)[:3].lower()), m.group(2).upper()) if m else None
    have = label_of(tgt['text'], tgt.get('layout_type'))
    if link.get('reference_type') == 'references_footnote':
        n = ''.join(c for c in link['from_quote'] if c.isalnum())
        ok = bool(n) and ('*' + n) in tgt['text'].replace(' ', '')
        right += ok
        wrong += not ok
        if not ok:
            manual.append(('AUTO WRONG', link, src, tgt))
    elif want and have:
        right += want == have
        wrong += want != have
        if want != have:
            manual.append(('AUTO WRONG', link, src, tgt))
    else:
        manual.append(('READ', link, src, tgt))
print(f'   auto-checked right {right}, wrong {wrong}; to read {sum(1 for m in manual if m[0] == "READ")}')
for tag, link, src, tgt in manual:
    print(f"   [{tag}] {link['link_method']}: {link['from_quote']!r} -> {link['to_quote']!r}")
    if src and tgt:
        print(f"        FROM p{src.get('page_number')} [{src.get('layout_type')}] {short(src['text'])}")
        print(f"        TO   p{tgt.get('page_number')} [{tgt.get('layout_type')}] {short(tgt['text'])}")
captions = {}
for leaf in leaves:
    lab = label_of(leaf['text'], leaf.get('layout_type'))
    if lab and lab[0] in ('table', 'figure'):
        captions.setdefault(lab, leaf['chunk_id'])
linked = {(l['from_id'], l['to_id']) for l in links}
found = missed = 0
misses = []
for leaf in leaves:
    if label_of(leaf['text'], leaf.get('layout_type')) or leaf.get('layout_type') in ('page_header', 'page_footer'):
        continue
    for k, n in set(re.findall(r'\b(Table|Fig\.?|Figure)\s+([IVX]+|\d+[a-z]?)\b', leaf['text'], re.I)):
        target = captions.get((KIND.get(k[:3].lower()), n.upper()))
        if target and target != leaf['chunk_id']:
            if (leaf['chunk_id'], target) in linked:
                found += 1
            else:
                missed += 1
                misses.append(f'{k} {n}: p{leaf.get("page_number")} {short(leaf["text"], 90)}')
print(f'\n== coverage of numbered Table/Fig mentions whose caption exists: {found}/{found + missed}')
for m in misses:
    print('   MISSED', m)
print('   captions found:', sorted(f'{k} {n}' for k, n in captions))
