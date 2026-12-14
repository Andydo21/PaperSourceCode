"""Probe: let GLiNER2 relation extraction find the reference itself.
For each block, one input = the block + the opening line of every caption/table/figure/equation/footnote block of the
document, each tagged [T<j>]. GLiNER2 extracts refers_to(head = the referring expression, tail = the target's label).
The tail span's position tells which listed block was chosen. No identifier matching, no pattern, no LLM.
Evaluation only: "Table N"/"Fig. N" mentions matched to the caption with the same label and number.
Run from MultiModelAndExtract with Contract_DL/runtime/windows-env python:
    ref_gliner_relation_probe.py scratch/ref_probe_input.json"""
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

from gliner2 import GLiNER2

FLOAT_LAYOUTS = {'figure_caption', 'caption', 'table', 'figure', 'footnote', 'formula', 'equation'}
RELATIONS = {'refers_to': 'The head is a reference in the passage (such as Figure 3, Table II, Eq. (4), Step 2, *1) '
                          'and the tail is the label of the listed item it points to.'}
docs = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
model = GLiNER2.from_pretrained('scratch/a3-models/gliner2-multi-v1', map_location='cuda', quantize=True,
                                local_files_only=True).eval()
schema = model.create_schema().relations({name: dict(description=d, threshold=.3) for name, d in RELATIONS.items()})

CAPTION = re.compile(r'\s*(Table|Fig\.?|Figure)\s+([IVX\d]+)\s*[:.]', re.I)
MENTION = re.compile(r'\b(Table|Fig\.?|Figure)\s+([IVX\d]+)', re.I)
summary = Counter()
links_out = {}
started = time.perf_counter()
for doc, blocks in docs.items():
    listed = [j for j, b in enumerate(blocks) if b['layout'] in FLOAT_LAYOUTS]
    links = []
    for i, block in enumerate(blocks):
        if block['layout'] in ('page_header', 'page_footer') or len(block['text']) < 20:
            continue
        text = 'Passage: ' + block['text'][:700] + '\n\nListed items:\n'
        ranges = {}
        for j in listed:
            if j == i:
                continue
            line = ' '.join(blocks[j]['text'].split())[:60]
            start = len(text) + len(f'[T{j}] ')
            text += f'[T{j}] {line}\n'
            ranges[j] = (start, start + len(line))
        raw = model.extract(text, schema, threshold=.3, include_confidence=True, include_spans=True)
        for rel in (raw.get('relation_extraction') or raw.get('relations') or {}).get('refers_to', []):
            head, tail = rel.get('head') or {}, rel.get('tail') or {}
            if not isinstance(head, dict) or not isinstance(tail, dict) or head.get('start') is None:
                continue
            if head['start'] >= len('Passage: ') + len(block['text'][:700]):
                continue  # the head must lie in the passage
            target = next((j for j, (a, b) in ranges.items() if a <= tail.get('start', -1) < b), None)
            if target is not None:
                links.append(dict(source=i, target=target, head=head.get('text'), tail=tail.get('text'),
                                  score=round(min(head.get('confidence', 0), tail.get('confidence', 0)), 3),
                                  source_text=block['text'][:80], target_text=blocks[target]['text'][:80]))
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
        for kind, num in set(MENTION.findall(b['text'])):
            target = caps.get((kind[:3].lower(), num))
            if target is None or target == i:
                continue
            summary['gold'] += 1
            summary['gold_linked_right'] += (i, target) in linked
            summary['gold_source_linked_elsewhere'] += (i, target) not in linked and i in sources
    summary['links'] += len(links)
    links_out[doc] = links
    print(doc, len(links), 'liên kết', flush=True)
Path(sys.argv[1]).with_name('ref_probe_links_relation.json').write_text(json.dumps(links_out, ensure_ascii=False, indent=1), encoding='utf-8')
print(dict(summary), 'thời gian %.0fs' % (time.perf_counter() - started))
