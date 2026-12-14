"""Probe: reference linking asked per pair instead of 1-of-8 target competition.

Step 1  GLiNER2 extract_entities finds reference expressions in each block ("Figure 3", "the previous step").
Step 2  For each block holding one, GLiNER2 classify_text asks independently, per candidate block:
        does this expression point to this candidate? (refers / does_not_refer), presented in both label orders.
Step 3  The best candidate above the threshold is the target.
Evaluation only: "Table N"/"Fig. N" mentions matched to the caption starting with the same label (not used by the method).
Run from MultiModelAndExtract with Contract_DL/runtime/windows-env python:
    ref_pairwise_probe.py scratch/ref_probe_input.json"""
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

from gliner2 import GLiNER2

MENTION_LABELS = ['reference to a table', 'reference to a figure', 'reference to an equation or section',
                  'reference to a footnote', 'reference to an earlier step, instruction or passage']
MENTION_THRESHOLD = .4
REFERS_THRESHOLD = .7
NEIGHBOURS = 3
LINK_LABELS = {'refers': 'The reference in the source passage points to the candidate passage.',
               'does_not_refer': 'The candidate passage is not what the reference in the source passage points to.'}
FLOAT_LAYOUTS = {'figure_caption', 'caption', 'table', 'figure', 'footnote'}  # no titles: they match every topic
CHECK_NUMBER = len(sys.argv) > 2 and sys.argv[2] == 'number-check'
NUMBER = re.compile(r'\b([IVX]+|\d+)\b')

CAPTION = re.compile(r'\s*(Table|Fig\.?|Figure)\s+([IVX\d]+)\s*[:.]', re.I)
docs = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
model = GLiNER2.from_pretrained('scratch/a3-models/gliner2-multi-v1', map_location='cuda', quantize=True,
                                local_files_only=True).eval()


def refers_score(span, source, candidate):
    scores = []
    for labels in (LINK_LABELS, dict(reversed(list(LINK_LABELS.items())))):
        text = f'Reference: {span}\n\nSource passage: {source[:700]}\n\nCandidate passage: {candidate[:500]}'
        raw = model.classify_text(text, {'link': dict(labels=labels, multi_label=True, class_act='softmax',
                                                      cls_threshold=0., top_k=2)}, include_confidence=True)
        rows = raw['link'] if isinstance(raw['link'], list) else [raw['link']]
        scores.append(next(r['confidence'] for r in rows if r['label'] == 'refers'))
    return min(scores)  # both label orders must agree


MENTION = re.compile(r'\b(Table|Fig\.?|Figure)\s+([IVX\d]+)', re.I)
summary = Counter()
links_out = {}
started = time.perf_counter()
for doc, blocks in docs.items():
    links = []
    for i, block in enumerate(blocks):
        if block['layout'] in ('page_header', 'page_footer') or len(block['text']) < 20:
            continue
        found = model.extract_entities(block['text'][:2000], MENTION_LABELS, threshold=MENTION_THRESHOLD,
                                       include_spans=True, include_confidence=True)
        spans = [s for rows in found.get('entities', {}).values() for s in rows]
        if not spans:
            continue
        span = max(spans, key=lambda s: s['confidence'])['text']
        candidates = [j for j, c in enumerate(blocks) if j != i and c['layout'] not in ('page_header', 'page_footer')
                      and (abs(j - i) <= NEIGHBOURS or c['layout'] in FLOAT_LAYOUTS)]
        if CHECK_NUMBER:
            # Identifier agreement, as a clause number must match its clause: "Figure 3" never resolves to "FIG. 2."
            wanted = NUMBER.findall(span)
            def agrees(j):
                m = CAPTION.match(blocks[j]['text'])
                return not (wanted and m) or m.group(2).upper() == wanted[-1].upper()
            candidates = [j for j in candidates if agrees(j)]
        scored = sorted(((refers_score(span, block['text'], blocks[j]['text']), j) for j in candidates), reverse=True)
        best = scored[0] if scored else (0, None)
        if best[0] >= REFERS_THRESHOLD:
            links.append(dict(source=i, target=best[1], span=span, score=round(best[0], 3),
                              source_text=block['text'][:90], target_text=blocks[best[1]]['text'][:90]))
    # evaluation against explicit Table/Fig mentions with a matching caption in the same document
    caps = {}
    for j, b in enumerate(blocks):
        m = CAPTION.match(b['text'])
        if m:
            caps.setdefault((m.group(1)[:3].lower(), m.group(2)), j)
    linked = {(l['source'], l['target']) for l in links}
    by_source = {l['source']: l['target'] for l in links}
    for i, b in enumerate(blocks):
        if b['layout'] in ('page_header', 'page_footer') or CAPTION.match(b['text']):
            continue
        for kind, num in set(MENTION.findall(b['text'])):
            target = caps.get((kind[:3].lower(), num))
            if target is None or target == i:
                continue
            summary['gold'] += 1
            summary['gold_linked_right'] += (i, target) in linked
            summary['gold_source_linked_elsewhere'] += i in by_source and by_source[i] != target
    summary['links'] += len(links)
    links_out[doc] = links
    print(doc, len(links), 'liên kết', flush=True)
Path(sys.argv[1]).with_name('ref_probe_links%s.json' % ('_number' if CHECK_NUMBER else '')).write_text(json.dumps(links_out, ensure_ascii=False, indent=1), encoding='utf-8')
print(dict(summary), 'thời gian %.0fs' % (time.perf_counter() - started))
