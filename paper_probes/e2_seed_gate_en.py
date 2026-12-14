"""E2 probe: expand each seed to its whole heading section; optionally admit the section only when the reranker
scores the section as a unit (title + its blocks) relevant to the question. Evidence level only (no generation)."""
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import pilot_run as P  # noqa: E402

RERANKER = sys.argv[1]
T = json.loads((Path(__file__).resolve().parent/'questions_translated.json').read_text(encoding='utf-8'))
SECTION_CHARS = 3000

import torch  # noqa: E402
from transformers import AutoModelForSequenceClassification, AutoTokenizer  # noqa: E402

tok = AutoTokenizer.from_pretrained(RERANKER)
model = AutoModelForSequenceClassification.from_pretrained(RERANKER, torch_dtype=torch.float16).cuda().eval()


def score(question, text):
    with torch.inference_mode():
        batch = tok([[question, text]], truncation=True, max_length=1024, return_tensors='pt').to('cuda')
        return float(model(**batch).logits[0, 0])


fz = P.Frozen('research_evaluation_20261030/frozen_20261030')
graphs = {g['version_id']: P.GraphIndex(g) for g in json.loads((fz.path/'graphs.json').read_text(encoding='utf-8'))}


def section_of(g, leaf_key):
    """Nearest section ancestor of the block holding this evidence leaf, or None."""
    frontier = g.owners(leaf_key)
    seen = set()
    while frontier:
        node = frontier.pop(0)
        if node in seen:
            continue
        seen.add(node)
        if g.nodes.get(node, {}).get('kind') == 'section':
            return node
        frontier += [e['source'] for e in g.into[node] if e['type'] == 'CONTAINS'
                     and g.nodes.get(e['source'], {}).get('kind') != 'document']
    return None


def members(g, section):
    out, stack = [], [section]
    while stack:
        node = stack.pop()
        out += g.leaves(node)
        stack += [e['target'] for e in g.out[node] if e['type'] == 'CONTAINS']
    return out


def expand(q, seeds, gate):
    chat = lambda ids: P.messages(q['question'], [fz.nodes[i] for i in ids], 'E')
    selected, scores = list(seeds), []
    for seed in seeds:
        g = graphs[fz.nodes[seed]['version']]
        key = g.evidence_key.get(fz.nodes[seed]['production_source']['chunk_id'])
        section = key and section_of(g, key)
        if not section:
            continue
        leaves = [l for l in dict.fromkeys(members(g, section)) if l in g.nodes]
        position = lambda l: g.nodes[l].get('reading_document_position') or 0
        ids = [g.evidence_id(l) for l in sorted(leaves, key=position)]
        ids = [i for i in ids if i in fz.nodes and (fz.nodes[i]['text'].strip() or fz.nodes[i].get('table'))]
        if gate:
            # The seed, not the whole section, decides: a relevant seed brings its whole section.
            s = score(T[q['question_id']]['text'], ' > '.join(fz.nodes[seed].get('breadcrumb', [])) + '\n' + fz.nodes[seed]['text'])
            scores.append(s)
            if s < 0:
                continue
        seed_pos = position(key)
        for i in sorted(ids, key=lambda i: abs(position(g.evidence_key.get(fz.nodes[i]['production_source']['chunk_id'], key)) - seed_pos)):
            if i not in selected and P.count_tokens(chat(selected + [i])) <= P.E2_BUDGET:
                selected.append(i)
    return selected, scores


rows = []
for q in fz.questions:
    seeds = fz.retrieved_ids(q['question_id'], P.E2_SEEDS)
    for mode, gate in (('S+seed-en', True),):
        ids, scores = expand(q, seeds, gate)
        got, req = set(fz.as_gold(ids)), q['required_evidence_ids']
        rows.append(dict(q=q['question_id'], s=q['stratum'], multi='multi_source' in q['flags'], mode=mode,
                         rec=sum(r in got for r in req)/len(req), n=len(ids), section_scores=scores))
    print(q['question_id'], flush=True)

old = json.load(open('research_evaluation_20261030/runs/E2_evidence_recall_all50.json', encoding='utf-8'))
rows = [r for r in old if r['mode'] != 'S+seed-en'] + rows
json.dump(rows, open('research_evaluation_20261030/runs/E2_evidence_recall_all50.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
modes = ['A', 'B', 'C', 'S', 'S+seed', 'S+seed-en']
for label, key in (('Tất cả', lambda r: 'all'), ('Nhóm', lambda r: r['s']), ('Cần nhiều nguồn', lambda r: r['multi'])):
    g = defaultdict(list)
    for r in rows:
        g[key(r), r['mode']].append(r)
    for k in sorted({k for k, _ in g}, key=str):
        print(label, k, ' | '.join(f"{m}: {st.mean(x['rec'] for x in g[k, m]):.3f}/{st.mean(x['n'] for x in g[k, m]):.1f}"
                                  for m in modes), f"(n={len(g[k, 'A'])})")
base = {r['q']: r['rec'] for r in rows if r['mode'] == 'A'}
for m in ('C', 'S+seed', 'S+seed-en'):
    print(m, 'cứu thêm:', [r['q'] for r in rows if r['mode'] == m and r['rec'] > base[r['q']]])
