"""Probe: does a GLiNER2 "self-declared label" entity type recover caption labels the reference labels miss
("Bảng 2:", "Tableau 2 :", "Table 1: Performance" in EVAL-1000048), and CJK labels/references ("表2", "図3")?

Variants (mention labels as in production, plus an extra pass on caption/table/figure blocks):
  base  : production mention labels only
  L1    : + 'label naming a table or figure at the start of its caption'
  L2    : + 'table number', 'figure number'
  L3    : + 'caption label such as Table 2 or Figure 3'
CJK paragraphs also get the extra labels (variant *_all) to see whether references without spaces are found.
Scored per document: captions whose own (kind, number) is identified, paragraph references with a (kind, number), and
links (same kind and number). Run with Contract_DL/runtime/windows-env python from MultiModelAndExtract:
    ref_self_label_probe.py"""
import sys
from gliner2 import GLiNER2

MENTION = ['reference to a table', 'reference to a figure', 'reference to an equation or section',
           'reference to a footnote', 'reference to an earlier step, instruction or passage']
SCHEMA = {'identifier': [
    'kind::[table|figure|equation|section|step|footnote|clause|reference]::str::what kind of item the label names',
    'number::str::the number or code of the item, e.g. 3, 3a, IV, 5.2.3, (4), [12], *1']}
VARIANTS = {'base': [], 'L1': ['label naming a table or figure at the start of its caption'],
            'L2': ['table number', 'figure number'], 'L3': ['caption label such as Table 2 or Figure 3']}
LABELLED = {'figure_caption', 'table'}
DOCS = {
    'vi': [('p', 'Kết quả đo được trình bày trong Bảng 2 và Hình 3.', 'paragraph'),
           ('c', 'Hình 3. Sơ đồ mạch lọc RLC.', 'figure_caption'), ('t', 'Bảng 2: Thông số của bộ lọc.', 'table')],
    'fr': [('p', 'Les résultats figurent dans le tableau 2 et la figure 3.', 'paragraph'),
           ('c', 'Figure 3 : Schéma du filtre RLC.', 'figure_caption'), ('t', 'Tableau 2 : Caractéristiques des filtres.', 'table')],
    'de': [('p', 'Die Ergebnisse sind in Tabelle 2 und Abbildung 3 dargestellt.', 'paragraph'),
           ('c', 'Abbildung 3: Schaltplan des RLC-Filters.', 'figure_caption'), ('t', 'Tabelle 2: Kenndaten der Filter.', 'table')],
    'ja': [('p', '測定結果を表2および図3に示す。', 'paragraph'), ('c', '図3 RLCフィルタの回路図', 'figure_caption'),
           ('t', '表2 フィルタの特性', 'table')],
    'zh': [('p', '测量结果见表2和图3。', 'paragraph'), ('c', '图3 RLC滤波器电路图', 'figure_caption'), ('t', '表2 滤波器参数', 'table')],
    'en-1000048': [('p', 'Performance Trade Off: Shown in Table 1 the number of clusters reduces both encoding and decoding speed.', 'paragraph'),
                   ('t', 'Table 1: Performance: Encoding time and decoding speed for different numbers of clusters K.', 'figure_caption')],
}
TRUTH = {d: {('table', '2'), ('figure', '3')} for d in ('vi', 'fr', 'de', 'ja', 'zh')} | {'en-1000048': {('table', '1')}}

model = GLiNER2.from_pretrained('scratch/a3-models/gliner2-multi-v1', map_location='cpu', local_files_only=True).eval()


def identify(text):
    rows = model.extract_json(text, SCHEMA, threshold=.3).get('identifier', [])
    out, kind = [], None
    for r in rows:
        kind = r.get('kind') or kind
        n = str(r['number']).strip('()[]*. ').upper() if r.get('number') else ''
        if n:
            out.append((kind, n))
    return out


def spans(text, labels):
    found = model.extract_entities(text, labels, threshold=.4, include_spans=True, include_confidence=True)
    return sorted({(s['start'], s['end'], s['text']) for rows in found.get('entities', {}).values() for s in rows
                   if text[s['start']:s['end']] == s['text']})


totals = {}
for variant, extra in VARIANTS.items():
    for scope in ('captions', 'all'):
        if variant == 'base' and scope == 'all':
            continue
        name = variant if scope == 'captions' else variant + '_all'
        score = [0, 0]
        print(f'===== {name}')
        for doc, blocks in DOCS.items():
            labels, refs = set(), set()
            for _, text, layout in blocks:
                extra_here = extra if (layout in LABELLED or scope == 'all') else []
                found = spans(text, MENTION + extra_here)
                ids = [identify(t) for _, _, t in found]
                if layout in LABELLED:
                    first = next((i[0] for i in ids if i), None)  # the block's own label: its first numbered item
                    if first:
                        labels.add(first)
                else:
                    refs |= {x for i in ids for x in i}
                print(f'  {doc:11} {layout:14} {[t for _, _, t in found]} -> {ids}')
            links = labels & refs & TRUTH[doc]
            score[0] += len(links); score[1] += len(TRUTH[doc])
            print(f'  {doc:11} labels={sorted(labels)} refs={sorted(refs)} links={len(links)}/{len(TRUTH[doc])}')
        totals[name] = score
print('TOTAL', {k: f'{a}/{b}' for k, (a, b) in totals.items()})
sys.stdout.flush()
