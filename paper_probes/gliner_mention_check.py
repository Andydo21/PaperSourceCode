"""Which reference mentions GLiNER2 finds in a sentence, with the production labels and threshold (CPU).
Usage: <runtime python> gliner_mention_check.py <model> "sentence" ..."""
import sys
from gliner2 import GLiNER2
LABELS = ['reference to a table', 'reference to a figure', 'reference to an equation or section',
          'reference to a footnote', 'reference to an earlier step, instruction or passage']
model = GLiNER2.from_pretrained(sys.argv[1], map_location='cpu', local_files_only=True).eval()
for text in sys.argv[2:]:
    found = model.extract_entities(text, LABELS, threshold=.4, include_spans=True, include_confidence=True)['entities']
    print(repr(text[:70]), '->', {k: [(e['text'], round(e['confidence'], 2)) for e in v] for k, v in found.items() if v})
    low = model.extract_entities(text, LABELS, threshold=.1, include_spans=True, include_confidence=True)['entities']
    print('    at 0.1:', {k: [(e['text'], round(e['confidence'], 2)) for e in v] for k, v in low.items() if v})
