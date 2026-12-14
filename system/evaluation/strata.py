"""Question strata for the E1 format ablation, fixed from the gold evidence before any run.

G3 hierarchical table: a gold table with a body cell spanning rows or columns, or two or more header rows.
G2 simple table: a gold table without that. G1 text: no gold table. Flags come from the question categories.
Run: python -m evaluation.strata <frozen dir>  -> <frozen dir>/../strata.json
"""
import hashlib
import json
import sys
from pathlib import Path

CONDITION = {'condition', 'footnote'}
MULTI = {'comparison', 'multi-document'}


def table_cells(node):
    return ((node.get('production_source') or {}).get('structure_metadata') or {}).get('table_cells') or []


def hierarchy(node):
    """Why a table is hierarchical, or '' when it is not."""
    cells = table_cells(node)
    header_rows = {c['row'] for c in cells if c.get('header') is True}
    if len(header_rows) >= 2:
        return f'{len(header_rows)} header rows'
    for c in cells:
        if c.get('header') is not True and (c.get('rowspan', 1) > 1 or c.get('colspan', 1) > 1):
            return f"row {c['row']} col {c['column']} rowspan={c.get('rowspan', 1)} colspan={c.get('colspan', 1)}"
    return ''


def label(question, nodes):
    gold = [nodes[i] for i in question['gold_evidence_ids']]
    tables = [n for n in gold if n.get('table') or table_cells(n)]
    reasons = [f"{n['evidence_id']}: {why}" for n in tables for why in [hierarchy(n)] if why]
    stratum = 'G3' if reasons else 'G2' if tables else 'G1'
    categories = set(question['categories'])
    flags = sorted({'condition'} if categories & CONDITION else set()) + \
        (['multi_source'] if categories & MULTI or len(gold) >= 2 else [])
    reason = '; '.join(reasons) if reasons else ('table without spans' if tables else 'no gold table')
    return dict(stratum=stratum, flags=flags, reason=reason)


def build(frozen):
    frozen = Path(frozen)
    read = lambda name: [json.loads(line) for line in (frozen/name).read_text(encoding='utf-8').splitlines() if line.strip()]
    questions, nodes = read('gold_questions.jsonl'), {n['evidence_id']: n for n in read('evidence.jsonl')}
    labels = {q['question_id']: label(q, nodes) for q in questions}
    assert len(labels) == len(questions), 'every question needs a stratum'
    hashes = {name: hashlib.sha256((frozen/name).read_bytes()).hexdigest()
              for name in ('gold_questions.jsonl', 'evidence.jsonl')}
    return dict(definition=__doc__.split('\nRun:')[0], frozen_sha256=hashes, questions=labels)


if __name__ == '__main__':
    target = Path(sys.argv[1])
    data = build(target)
    out = target.parent/'strata.json'
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    counts = {}
    for item in data['questions'].values():
        counts[item['stratum']] = counts.get(item['stratum'], 0) + 1
    print(out, counts)
