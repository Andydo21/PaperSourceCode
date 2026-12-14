"""Document-level subset of MMLongBench-Doc (yubo2333/MMLongBench-Doc, 1,091 questions, 135 PDFs) for the journal test
set: among documents with at least one question whose evidence sources include 'Table', take documents in a seeded
random order until at least TARGET questions are covered, keeping every question of each chosen document (no
question-level selection). Then download the chosen PDFs and count their pages.
Usage (from MultiModelAndExtract, after `. scratch/host.env.sh`): $PY -X utf8 ../paper_journal/probes/mmlongbench_subset.py"""
import json
import random
import urllib.request
from pathlib import Path

import fitz

SEED, TARGET = 20261122, 150
BASE = Path('research_evaluation_20261030/benchmark/mmlongbench_doc')
rows = [json.loads(l) for l in (BASE/'questions.jsonl').open(encoding='utf-8')]
by_doc = {}
for r in rows:
    by_doc.setdefault(r['doc_id'], []).append(r)
with_table = sorted(d for d, qs in by_doc.items() if any('Table' in q['evidence_sources'] for q in qs))
order = with_table[:]
random.Random(SEED).shuffle(order)
chosen, count = [], 0
for doc in order:
    if count >= TARGET:
        break
    chosen.append(doc)
    count += len(by_doc[doc])
(BASE/'documents').mkdir(exist_ok=True)
pages = {}
for doc in chosen:
    path = BASE/'documents'/doc
    if not path.exists():
        url = 'https://huggingface.co/datasets/yubo2333/MMLongBench-Doc/resolve/main/documents/' + urllib.request.quote(doc)
        urllib.request.urlretrieve(url, path)
    with fitz.open(path) as pdf:
        pages[doc] = pdf.page_count
subset = [dict(r, subset_seed=SEED) for d in chosen for r in by_doc[d]]
(BASE/'subset_questions.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in subset), encoding='utf-8')
(BASE/'subset_manifest.json').write_text(json.dumps(dict(seed=SEED, target=TARGET, population_documents=len(with_table),
    documents=chosen, pages=pages, questions=len(subset),
    table_questions=sum('Table' in q['evidence_sources'] for q in subset),
    unanswerable=sum(q['answer'] == 'Not answerable' for q in subset)), indent=1), encoding='utf-8')
print(f'{len(with_table)} documents with table evidence; chose {len(chosen)} documents, {len(subset)} questions, '
      f"{sum('Table' in q['evidence_sources'] for q in subset)} with table evidence, {sum(pages.values())} pages")
for d in chosen:
    print(f'  {pages[d]:4d} pages  {len(by_doc[d]):3d} q  {d}')
