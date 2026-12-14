"""E9: which audited-gold links does R2 (GLiNER2 linker) get right that R0 (regex) misses, and vice versa?
A gold mention counts as linked by a config if a predicted link from its block overlaps its span and hits its target."""
import json
import sys
from pathlib import Path

E9 = Path(sys.argv[1])
preds = {}
for line in (E9/'E9_link_predictions.jsonl').open(encoding='utf-8'):
    r = json.loads(line)
    preds[(r['document_id'], r['config_id'])] = r['links']


def hit(m, links):
    return any(l['from_id'] == m['block_id'] and l['to_id'] == m['gold_target_block_id']
               and l['from_char_start'] < m['end'] and m['start'] < l['from_char_end'] for l in links)


out = {'R2 only': [], 'R0 only': []}
for line in (E9/'audit'/'E9_reference_gold_audited.jsonl').open(encoding='utf-8'):
    g = json.loads(line)
    doc = g['document_id']
    for m in g['gold_mentions']:
        if not m.get('gold_target_block_id'):
            continue
        a, b = hit(m, preds.get((doc, 'R0'), [])), hit(m, preds.get((doc, 'R2'), []))
        if a != b:
            out['R0 only' if a else 'R2 only'].append((m['mention_id'], m['text'], m['kind'], m.get('is_numbered')))
for k, v in out.items():
    print(k, len(v))
    for x in v:
        print('  ', x)
