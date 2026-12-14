"""E2 probe, evidence level: production-like expansion (P) and combinations of structural scope with seed gating.
P     : one hop from the block holding the seed, as the Neo4j `neighbors` query: NEXT both ways, CONTAINS downwards,
        spatial/table/figure links, shared entity mentions. No parent, no siblings, no gate.
CS    : mode C (previous/next, parent heading, siblings, figure links) only from seeds the reranker accepts with the
        question translated into the documents' language (score >= 0); other seeds stay unexpanded.
CS+S  : CS, then the whole nearest heading section of each accepted seed.
Run from MultiModelAndExtract with Contract_DL/runtime/windows-env python: e2_combined.py <reranker snapshot dir>"""
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import pilot_run as P  # noqa: E402

import torch  # noqa: E402
from transformers import AutoModelForSequenceClassification, AutoTokenizer  # noqa: E402

HERE = Path(__file__).resolve().parent
T = json.loads((HERE/'questions_translated.json').read_text(encoding='utf-8'))
tok = AutoTokenizer.from_pretrained(sys.argv[1])
model = AutoModelForSequenceClassification.from_pretrained(sys.argv[1], torch_dtype=torch.float16).cuda().eval()
fz = P.Frozen('research_evaluation_20261030/frozen_20261030')
graphs = {g['version_id']: P.GraphIndex(g) for g in json.loads((fz.path/'graphs.json').read_text(encoding='utf-8'))}


def score(query, node):
    with torch.inference_mode():
        batch = tok([[query, ' > '.join(node.get('breadcrumb', [])) + '\n' + node['text']]], truncation=True,
                    max_length=1024, return_tensors='pt').to('cuda')
        return float(model(**batch).logits[0, 0])


def key_of(g, eid):
    return g.evidence_key.get(fz.nodes[eid]['production_source']['chunk_id'])


def production_neighbors(g, key):
    """Leaves one hop from the seed's owner block, never through an ancestor; then shared entity mentions."""
    found = []
    for owner in g.owners(key):
        if g.nodes.get(owner, {}).get('kind') == 'document':
            continue
        for e in g.out[owner] + g.into[owner]:
            if e['type'] in ('HAS_EVIDENCE',) or (e['type'] == 'CONTAINS' and e['source'] != owner):
                continue
            other = e['target'] if e['source'] == owner else e['source']
            if g.nodes.get(other, {}).get('kind') == 'document':
                continue
            found += g.leaves(other) if g.nodes.get(other, {}).get('category') != 'evidence' else [other]
    for e in g.out[key]:
        if e['type'] == 'MENTIONS':
            found += [m['source'] for m in g.into[e['target']] if m['type'] == 'MENTIONS' and m['source'] != key]
    return [f for f in dict.fromkeys(found) if f != key and f in g.nodes]


def section_leaves(g, key):
    frontier, seen, section = list(g.owners(key)), set(), None
    while frontier:
        n = frontier.pop(0)
        if n in seen:
            continue
        seen.add(n)
        if g.nodes.get(n, {}).get('kind') == 'section':
            section = n
            break
        frontier += [e['source'] for e in g.into[n] if e['type'] == 'CONTAINS'
                     and g.nodes.get(e['source'], {}).get('kind') != 'document']
    if not section:
        return []
    out, stack = [], [section]
    while stack:
        n = stack.pop()
        out += g.leaves(n)
        stack += [e['target'] for e in g.out[n] if e['type'] == 'CONTAINS']
    pos = lambda leaf: g.nodes[leaf].get('reading_document_position') or 0
    return sorted((l for l in dict.fromkeys(out) if l in g.nodes), key=lambda l: abs(pos(l) - pos(key)))


def expand(q, seeds, mode):
    chat = lambda ids: P.messages(q['question'], [fz.nodes[i] for i in ids], 'E')
    selected = list(seeds)

    def admit(eid):
        node = fz.nodes.get(eid)
        if node and eid not in selected and (node['text'].strip() or node.get('table')) \
                and P.count_tokens(chat(selected + [eid])) <= P.E2_BUDGET:
            selected.append(eid)
    for seed in seeds:
        g = graphs[fz.nodes[seed]['version']]
        key = key_of(g, seed)
        if not key:
            continue
        if mode == 'P':
            for leaf in production_neighbors(g, key):
                admit(g.evidence_id(leaf))
            continue
        if score(T[q['question_id']]['text'], fz.nodes[seed]) < 0:
            continue
        for leaf, _, _ in g.candidates(fz.nodes[seed]['production_source']['chunk_id'], 'C'):
            admit(g.evidence_id(leaf))
        if mode == 'CS+S':
            for leaf in section_leaves(g, key):
                admit(g.evidence_id(leaf))
    return selected


path = Path('research_evaluation_20261030/runs/E2_evidence_recall_all50.json')
rows = [r for r in json.loads(path.read_text(encoding='utf-8')) if r['mode'] not in ('P', 'CS', 'CS+S')]
for q in fz.questions:
    seeds = fz.retrieved_ids(q['question_id'], P.E2_SEEDS)
    for mode in ('P', 'CS', 'CS+S'):
        ids = expand(q, seeds, mode)
        got, req = set(fz.as_gold(ids)), q['required_evidence_ids']
        rows.append(dict(q=q['question_id'], s=q['stratum'], multi='multi_source' in q['flags'], mode=mode,
                         rec=sum(r in got for r in req)/len(req), n=len(ids), section_scores=[]))
    print(q['question_id'], flush=True)
path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')
modes = ['A', 'B', 'P', 'C', 'S+seed-en', 'CS', 'CS+S']
for label, key in (('Tất cả', lambda r: 'all'), ('Nhóm', lambda r: r['s']), ('Cần nhiều nguồn', lambda r: r['multi'])):
    g = defaultdict(list)
    for r in rows:
        g[key(r), r['mode']].append(r)
    for k in sorted({k for k, _ in g}, key=str):
        print(label, k, ' | '.join(f"{m}: {st.mean(x['rec'] for x in g[k, m]):.3f}/{st.mean(x['n'] for x in g[k, m]):.1f}"
                                  for m in modes if (k, m) in g))
base = {r['q']: r['rec'] for r in rows if r['mode'] == 'A'}
for m in ('P', 'C', 'CS', 'CS+S'):
    print(m, 'cứu thêm:', [r['q'] for r in rows if r['mode'] == m and r['rec'] > base[r['q']]])
