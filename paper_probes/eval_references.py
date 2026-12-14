"""Precision of the published REFERENCES relations of the evaluation runs, plus recall on explicit Table/Fig mentions.
Auto-judged: a link whose source expression names a table/figure/equation with a number is right when the target block
opens with the same label and number (evaluation pattern only, not used by the system). Everything else is printed for
manual review. Run from MultiModelAndExtract after `. scratch/host.env.sh`: $PY -X utf8 scratch/eval_references.py"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django  # noqa: E402

django.setup()
from extraction.models import LayoutExtractionRun  # noqa: E402

LABEL = re.compile(r'\b(Table|Fig\.?|Figure|Eq\.?|Equation)\s*\(?([IVX]+|\d+[a-z]?)\)?', re.I)
OPEN = re.compile(r'\s*(Table|Fig\.?|Figure)\s+([IVX]+|\d+[a-z]?)\b', re.I)
EQ_END = re.compile(r'\((\d+[a-z]?)\)\s*$')
KIND = {'tab': 'table', 'fig': 'figure', 'eq': 'equation', 'equ': 'equation'}


def label_of(text, layout):
    m = OPEN.match(text)
    if m:
        return (KIND.get(m.group(1)[:3].lower(), m.group(1)[:3].lower()), m.group(2).upper())
    m = EQ_END.search(text.strip())
    if m and layout in ('formula', 'equation'):
        return ('equation', m.group(1).upper())
    return None


auto_right = auto_wrong = 0
manual = []
missed = found = 0
for run in LayoutExtractionRun.objects.filter(version__contract__contract_code__startswith='EVAL-').order_by('id'):
    tree = run.structure or {}
    relations = (tree.get('knowledge_graph') or {}).get('document_relations') or {}
    if not str(relations.get('schema', '')).startswith('gliner2-identified-entities-linked'):
        continue  # not yet re-analysed with the new linker
    leaves = {l['chunk_id']: l for l in tree['leaves']}
    code = run.version.contract.contract_code
    links = relations.get('reference_proposals', [])
    for link in links:
        src, tgt = leaves[link['from_id']], leaves[link['to_id']]
        m = LABEL.search(link['from_quote'])
        want = (KIND.get(m.group(1)[:3].lower(), m.group(1)[:3].lower()), m.group(2).upper()) if m else None
        have = label_of(tgt['text'], tgt.get('layout_type'))
        if link.get('reference_type') == 'references_footnote':
            n = ''.join(c for c in link['from_quote'] if c.isalnum())
            if n and n == ''.join(c for c in link['to_quote'] if c.isalnum()) and ('*' + n) in tgt['text'].replace(' ', ''):
                auto_right += 1
            else:
                auto_wrong += 1
                manual.append((code, 'TỰ ĐỘNG: SAI', link, src, tgt))
            continue
        if want and have:
            if want == have:
                auto_right += 1
            else:
                auto_wrong += 1
                manual.append((code, 'TỰ ĐỘNG: SAI', link, src, tgt))
        else:
            manual.append((code, 'CẦN ĐỌC', link, src, tgt))
    # recall on explicit Table/Fig mentions whose caption exists in the document
    captions = {}
    for leaf in tree['leaves']:
        lab = label_of(leaf['text'], leaf.get('layout_type'))
        if lab and lab[0] in ('table', 'figure'):
            captions.setdefault(lab, leaf['chunk_id'])
    linked = {(l['from_id'], l['to_id']) for l in links}
    for leaf in tree['leaves']:
        if label_of(leaf['text'], leaf.get('layout_type')) or leaf.get('layout_type') in ('page_header', 'page_footer'):
            continue
        for k, n in set(re.findall(r'\b(Table|Fig\.?|Figure)\s+([IVX]+|\d+[a-z]?)\b', leaf['text'], re.I)):
            target = captions.get((KIND.get(k[:3].lower(), k[:3].lower()), n.upper()))
            if target and target != leaf['chunk_id']:
                found += (leaf['chunk_id'], target) in linked
                if (leaf["chunk_id"], target) not in linked:
                    missed += 1
                    print(f"SÓT {code} {k} {n}: {' '.join(leaf['text'].split())[:100]!r}")
total = auto_right + auto_wrong + sum(1 for m in manual if m[1] == 'CẦN ĐỌC')
print(f'cạnh: {total} | chấm tự động đúng {auto_right}, sai {auto_wrong} | cần đọc tay {sum(1 for m in manual if m[1] == "CẦN ĐỌC")}')
print(f'độ phủ Table/Fig: nối {found}/{found + missed}')
for code, tag, link, src, tgt in manual:
    print(f'[{tag}] {code} {link["from_quote"]!r} -> {link["to_quote"]!r} ({link["link_method"]})')
    print(f'      NGUỒN: {" ".join(src["text"].split())[:110]!r}')
    print(f'      ĐÍCH : [{tgt.get("layout_type")}] {" ".join(tgt["text"].split())[:110]!r}')
