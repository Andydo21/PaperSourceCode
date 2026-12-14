"""Probe: identifier first, read by GLiNER2 extract_json instead of a pattern; no model fallback.

Step 1  GLiNER2 extract_entities finds every reference expression in a block ("Figure 3", "Table 1", "the previous step").
Step 2  An expression that carries an identifier (a word or symbol followed by a number: "Figure 3", "FIG. 3", "*1",
        "Step 2") goes to the block that starts with the same identifier (same first three letters or symbol, same
        number), as a clause number goes to its clause. No keyword list: the identifier is read from both texts.
Step 3  Otherwise GLiNER2 classify_text asks per candidate whether the expression points to it (refers /
        does_not_refer, both label orders); candidates that start with a different identifier are excluded.
Evaluation only: "Table N"/"Fig. N" mentions matched to a caption with the same label and number.
Run from MultiModelAndExtract with Contract_DL/runtime/windows-env python:
    ref_identifier_probe.py scratch/ref_probe_input.json"""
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
FLOAT_LAYOUTS = {'figure_caption', 'caption', 'table', 'figure', 'footnote'}
# An identifier: a word (or a symbol such as *) followed by a number, arabic or roman.
UNUSED_IDENTIFIER = re.compile(r'\b([^\W\d_]+\.?|[*†‡§])\s*\(?(\d+(?:\.\d+)*|[IVX]+\b)\)?')

docs = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
model = GLiNER2.from_pretrained('scratch/a3-models/gliner2-multi-v1', map_location='cuda', quantize=True,
                                local_files_only=True).eval()


IDENTIFIER_SCHEMA = {'identifier': [
    'kind::[table|figure|equation|section|step|footnote|clause|reference]::str::what kind of item the label names',
    'number::str::the number or code of the item, e.g. 3, 3a, IV, 5.2.3, (4), [12], *1']}
MATCH = sys.argv[2] if len(sys.argv) > 2 else 'kind+number'
_cache = {}


def identifiers(text):
    """GLiNER2 reads the identifiers in a text (no pattern): [(kind, number)]."""
    if text not in _cache:
        rows = model.extract_json(text, IDENTIFIER_SCHEMA, threshold=.3).get('identifier', [])
        _cache[text] = [(r.get('kind'), str(r['number']).strip('()[]*. ').upper()) for r in rows if r.get('number')]
    return _cache[text]


LABEL = ['label naming this item, such as Figure 3, Table II, Step 2, Equation (4), *1']


def own_label(block):
    """The block's own label, found by GLiNER2 with its span offsets: it must open the block (or close an equation).
    Numbers elsewhere in the block, such as "ZnO(25 nm)" in a caption, are not its label."""
    text = block['text']
    windows = [(text[:80], lambda s, w: s['start'] <= 3)]
    if block['layout'] in ('formula', 'equation'):
        windows.append((text[-40:], lambda s, w: s['end'] >= len(w) - 3))
    for window, at_edge in windows:
        found = model.extract_entities(window, LABEL, threshold=.3, include_spans=True, include_confidence=True)
        edge = [s for rows in found.get('entities', {}).values() for s in rows if at_edge(s, window)]
        if edge:
            return identifiers(max(edge, key=lambda s: s['confidence'])['text'])
    return []


def same(a, b):
    return a[1] == b[1] and (MATCH == 'number' or a[0] == b[0])


def refers_score(span, source, candidate):
    scores = []
    for labels in (LINK_LABELS, dict(reversed(list(LINK_LABELS.items())))):
        text = f'Reference: {span}\n\nSource passage: {source[:700]}\n\nCandidate passage: {candidate[:500]}'
        raw = model.classify_text(text, {'link': dict(labels=labels, multi_label=True, class_act='softmax',
                                                      cls_threshold=0., top_k=2)}, include_confidence=True)
        rows = raw['link'] if isinstance(raw['link'], list) else [raw['link']]
        scores.append(next(r['confidence'] for r in rows if r['label'] == 'refers'))
    return min(scores)


CAPTION = re.compile(r'\s*(Table|Fig\.?|Figure)\s+([IVX\d]+)\s*[:.]', re.I)
MENTION = re.compile(r'\b(Table|Fig\.?|Figure)\s+([IVX\d]+)', re.I)
summary = Counter()
links_out = {}
started = time.perf_counter()
for doc, blocks in docs.items():
    links = []
    # A block is labelled by its opening words (caption, step) or, for an equation, its closing number.
    # GLiNER2 reads only the opening words: a block's own label opens it ("FIG. 6. Depth"); numbers later in the
    # block are not its label. Equations carry the label at the end.
    starts = {j: identifiers(' '.join(b['text'].split()[:3])) + (identifiers(' '.join(b['text'].split()[-2:]))
              if b['layout'] in ('formula', 'equation') else []) for j, b in enumerate(blocks)}
    for i, block in enumerate(blocks):
        if block['layout'] in ('page_header', 'page_footer') or len(block['text']) < 20:
            continue
        found = model.extract_entities(block['text'][:2000], MENTION_LABELS, threshold=MENTION_THRESHOLD,
                                       include_spans=True, include_confidence=True)
        spans = list(dict.fromkeys(s['text'] for rows in found.get('entities', {}).values() for s in rows))
        for span in spans:
            wanted = identifiers(span)
            if wanted and any(same(w, s) for w in wanted for s in starts[i]) and block['layout'] in FLOAT_LAYOUTS:
                continue  # a caption naming itself ("FIG. 4. ...") is not a reference
            candidates = [j for j, c in enumerate(blocks) if j != i and c['layout'] not in ('page_header', 'page_footer')]
            exact = sorted((j for j in candidates if any(same(w, s) for w in wanted for s in starts[j])),
                           key=lambda j: (blocks[j]['layout'] not in FLOAT_LAYOUTS, abs(j - i)))
            if exact:
                target, how, score = exact[0], 'identifier', 1.0
            else:
                continue  # no identifier match: the model fallback proved unreliable (FINDINGS §14)
            links.append(dict(source=i, target=target, span=span, how=how, score=round(score, 3),
                              source_text=block['text'][:90], target_text=blocks[target]['text'][:90]))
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
            summary['gold_missed_but_source_linked'] += (i, target) not in linked and i in sources
    summary['links'] += len(links)
    summary.update(f"links_by_{l['how']}" for l in links)
    links_out[doc] = links
    print(doc, len(links), 'liên kết', flush=True)
Path(sys.argv[1]).with_name('ref_probe_links_gliner_%s.json' % MATCH.replace('+', '_')).write_text(json.dumps(links_out, ensure_ascii=False, indent=1), encoding='utf-8')
print(dict(summary), 'thời gian %.0fs' % (time.perf_counter() - started))
