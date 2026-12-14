"""Probe for the two gaps left after v4 (FINDINGS §21):
 A  CJK: GLiNER2's default whitespace word splitter makes "表2および図3に示す" one word, so no span can be found.
    Variant: a splitter that makes every CJK ideograph/kana its own word and leaves all other text exactly as the default
    splitter does (Vietnamese "Bảng" stays one word, unlike GLiNER2's built-in "char" splitter).
 B  "(*2)" in the LPH spec table (EVAL-1000015) is missed on the whole 992-char block while "(*3)" is found.
    Variant: run the same labels on overlapping word windows (GLiNER2's own split_text_into_chunks) of 32/64 words.
Run with Contract_DL/runtime/windows-env python from MultiModelAndExtract:  ref_cjk_window_probe.py"""
import json
import re

from gliner2 import GLiNER2
from gliner2.inference.chunking import split_text_into_chunks
from gliner2.processing.word_splitter import WhitespaceTokenSplitter

MENTION = ['reference to a table', 'reference to a figure', 'reference to an equation or section',
           'reference to a footnote', 'reference to an earlier step, instruction or passage']
SELF = ['table number', 'figure number']
SCHEMA = {'identifier': [
    'kind::[table|figure|equation|section|step|footnote|clause|reference]::str::what kind of item the label names',
    'number::str::the number or code of the item, e.g. 3, 3a, IV, 5.2.3, (4), [12], *1']}
CJK = re.compile(r'[぀-ヿ㐀-䶿一-鿿豈-﫿가-힯]')


class CjkAwareSplitter(WhitespaceTokenSplitter):
    """Default splitter, except that each CJK character is a word of its own."""
    def __call__(self, text, lower=True):
        for token, start, end in super().__call__(text, lower):
            if not CJK.search(token):
                yield token, start, end
                continue
            run = start  # split the token at every CJK character, keep other runs ("RLC", "2") whole
            for i in range(start, end):
                if CJK.match(text[i]):
                    if run < i:
                        yield (text[run:i].lower() if lower else text[run:i]), run, i
                    yield text[i], i, i + 1
                    run = i + 1
            if run < end:
                yield (text[run:end].lower() if lower else text[run:end]), run, end


model = GLiNER2.from_pretrained('scratch/a3-models/gliner2-multi-v1', map_location='cpu', local_files_only=True).eval()
default_splitter = model.processor.word_splitter


def found(text, labels):
    out = model.extract_entities(text, labels, threshold=.4, include_spans=True, include_confidence=True)
    return sorted({(s['start'], s['end'], s['text']) for rows in out.get('entities', {}).values() for s in rows
                   if text[s['start']:s['end']] == s['text']})


def identify(text):
    rows = model.extract_json(text, SCHEMA, threshold=.3).get('identifier', [])
    return [(r.get('kind'), str(r['number']).strip('()[]*. ').upper()) for r in rows if r.get('number')]


print('=== A: CJK and other languages, default vs CJK-aware splitter')
blocks = [('ja p', '測定結果を表2および図3に示す。', MENTION), ('ja c', '図3 RLCフィルタの回路図', MENTION + SELF),
          ('ja t', '表2 フィルタの特性', MENTION + SELF), ('zh p', '测量结果见表2和图3。', MENTION),
          ('zh c', '图3 RLC滤波器电路图', MENTION + SELF), ('zh t', '表2 滤波器参数', MENTION + SELF),
          ('ko p', '측정 결과는 표 2와 그림 3에 나타내었다.', MENTION), ('ko t', '표 2: 필터 특성', MENTION + SELF),
          ('vi p', 'Kết quả đo được trình bày trong Bảng 2 và Hình 3.', MENTION), ('vi t', 'Bảng 2: Thông số của bộ lọc.', MENTION + SELF),
          ('en p', 'Shown in Table 1 the number of clusters reduces both encoding and decoding speed.', MENTION)]
for name, splitter in (('default', default_splitter), ('cjk-aware', CjkAwareSplitter())):
    model.processor.word_splitter = splitter
    print('--', name)
    for tag, text, labels in blocks:
        spans = found(text, labels)
        print(f'  {tag:5} {[t for _, _, t in spans]} -> {[identify(t) for _, _, t in spans]}')
model.processor.word_splitter = default_splitter

print('=== B: footnote markers in the LPH table, whole block vs word windows')
data = json.load(open('scratch/ref_probe_input.json', encoding='utf-8'))
table = next(b['text'] for b in data['1000015'] if b['layout'] == 'table' and len(b['text']) > 500)
truth = {m.start() for m in re.finditer(r'\*\s?\d', table)}
for size in (None, 64, 32):
    if size is None:
        windows = [(0, table)]
    else:
        windows = [(c.start_char, c.text) for c in split_text_into_chunks(table, chunk_size=size, chunk_overlap=size // 4)]
    spans = sorted({(o + s, o + e, t) for o, w in windows for s, e, t in found(w, MENTION + SELF)})
    markers = [(s, t) for s, e, t in spans if any(s <= p < e for p in truth)]
    print(f'  window={size}: {len(windows)} windows, {len(spans)} spans, footnote markers {markers} of {sorted(truth)}')
    print(f'      other spans: {[t for s, e, t in spans if not any(s <= p < e for p in truth)]}')
