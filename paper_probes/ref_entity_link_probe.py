"""Probe: GLiNER2 identifies the entities, a relation step links them.

1  GLiNER2 extract_entities finds reference-like spans in every block, one label set for all blocks.
   A span opening a caption/table/figure/footnote block (closing it, for an equation), or opening a step/section, is the
   block's own label and goes into the document registry. Every other span is a reference.
2  GLiNER2 extract_json reads each span as (kind, number).
3  Relation: a reference with a number links to the registered block with the same (kind, number), the nearest one in
   reading order if several; a reference without a number ("the previous step") links to the nearest block of the same
   kind in the direction GLiNER2 classifies (earlier / later).
Evaluation only: "Table N"/"Fig. N" mentions matched to the caption with the same label and number.
Run from MultiModelAndExtract with Contract_DL/runtime/windows-env python:
    ref_entity_link_probe.py scratch/ref_probe_input.json"""
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

from gliner2 import GLiNER2

MENTION_LABELS = ['reference to a table', 'reference to a figure', 'reference to an equation or section',
                  'reference to a footnote', 'reference to an earlier step, instruction or passage']
LABELLED_LAYOUTS = {'figure_caption', 'caption', 'table', 'figure', 'footnote', 'formula', 'equation'}
SELF_KINDS = {'step', 'section', 'clause'}  # items that may label any block they open (Step 2:, 3.1, Điều 5)
SCHEMA = {'identifier': [
    'kind::[table|figure|equation|section|step|footnote|clause|reference]::str::what kind of item the label names',
    'number::str::the number or code of the item, e.g. 3, 3a, IV, 5.2.3, (4), [12], *1']}
DIRECTION = {'earlier': 'points back to something stated before it', 'later': 'points ahead to something that follows'}

docs = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
model = GLiNER2.from_pretrained('scratch/a3-models/gliner2-multi-v1', map_location='cuda', quantize=True,
                                local_files_only=True).eval()
_read = {}


def read(span):
    """(kind, number) of one short span, read by GLiNER2."""
    if span not in _read:
        rows = model.extract_json(span, SCHEMA, threshold=.3).get('identifier', [])
        row = rows[0] if rows else {}
        number = str(row['number']).strip('()[]*. ').upper() if row.get('number') else None
        _read[span] = (row.get('kind'), number)
    return _read[span]


def direction(span, text):
    raw = model.classify_text(f'Reference: {span}\nPassage: {text[:400]}',
                              {'direction': dict(labels=DIRECTION, multi_label=True, class_act='softmax',
                                                 cls_threshold=0., top_k=2)}, include_confidence=True)
    rows = raw['direction'] if isinstance(raw['direction'], list) else [raw['direction']]
    return max(rows, key=lambda r: r['confidence'])['label']


CAPTION = re.compile(r'\s*(Table|Fig\.?|Figure)\s+([IVX\d]+)\s*[:.]', re.I)
MENTION = re.compile(r'\b(Table|Fig\.?|Figure)\s+([IVX\d]+)', re.I)
summary = Counter()
links_out = {}
started = time.perf_counter()
for doc, blocks in docs.items():
    registry = defaultdict(list)          # (kind, number) -> blocks that carry it as their own label
    kind_of = {}                          # block -> kind of its own label
    references = []                       # (block, span text)
    for i, b in enumerate(blocks):
        if b['layout'] in ('page_header', 'page_footer'):
            continue
        text = b['text'][:2000]
        found = model.extract_entities(text, MENTION_LABELS, threshold=.4, include_spans=True, include_confidence=True)
        spans = sorted({(s['start'], s['end'], s['text']) for rows in found.get('entities', {}).values() for s in rows})
        for start, end, span in spans:
            kind, number = read(span)
            opens = start <= 3 or (b['layout'] in ('formula', 'equation') and end >= len(text.rstrip()) - 3)
            if opens and (b['layout'] in LABELLED_LAYOUTS or kind in SELF_KINDS) and number:
                registry[(kind, number)].append(i)
                kind_of[i] = kind
                summary['registered'] += 1
            else:
                references.append((i, span, kind, number))
    links = []
    for i, span, kind, number in references:
        if number:
            targets = [j for j in registry.get((kind, number), []) if j != i]
            how = 'identifier'
        else:
            later = direction(span, blocks[i]['text']) == 'later'
            targets = [j for j, k in kind_of.items() if k == kind and (j > i if later else j < i)]
            how = 'order_' + ('later' if later else 'earlier')
        if targets:
            j = min(targets, key=lambda t: abs(t - i))
            links.append(dict(source=i, target=j, span=span, kind=kind, number=number, how=how,
                              source_text=blocks[i]['text'][:80], target_text=blocks[j]['text'][:80]))
    links = list({(l['source'], l['target']): l for l in links}.values())
    caps = {}
    for j, b in enumerate(blocks):
        m = CAPTION.match(b['text'])
        if m:
            caps.setdefault((m.group(1)[:3].lower(), m.group(2)), j)
    linked = {(l['source'], l['target']) for l in links}
    sources = {l['source'] for l in links}
    for i, b in enumerate(blocks):
        if b['layout'] in ('page_header', 'page_footer') or CAPTION.match(b['text']):
            continue
        for k, n in set(MENTION.findall(b['text'])):
            target = caps.get((k[:3].lower(), n))
            if target is None or target == i:
                continue
            summary['gold'] += 1
            summary['gold_linked_right'] += (i, target) in linked
            summary['gold_source_linked_elsewhere'] += (i, target) not in linked and i in sources
            summary['gold_caption_registered'] += any(target in v for v in registry.values())
    summary['links'] += len(links)
    summary.update('links_' + l['how'] for l in links)
    links_out[doc] = links
    print(doc, len(links), 'liên kết |', len(registry), 'nhãn trong bảng đăng ký', flush=True)
Path(sys.argv[1]).with_name('ref_probe_links_entity.json').write_text(json.dumps(links_out, ensure_ascii=False, indent=1), encoding='utf-8')
print(dict(summary), 'thời gian %.0fs' % (time.perf_counter() - started))
