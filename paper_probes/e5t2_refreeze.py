"""E5T2 re-freeze after the OCR-text fix (unresolved tables keep their Surya page OCR, user decision 2026-12-13).
Same 75 questions and gold regions (same evidence ids); gold items re-read from the current leaves; retrieved =
retrieve_hybrid top 12 on the fixed graph (e5t2_retrieval_repro.py output). Writes frozen_20261213/ with SHA256SUMS,
FREEZE_MANIFEST.json and a diff report of changed (question, mode) pairs.

  cd MultiModelAndExtract && . ../paper_journal/probes/e5t2_env.sh && \
  $PY -X utf8 ../paper_journal/probes/e5t2_refreeze.py research_evaluation_20261030/runs/E5T2/retrieval_after_ocrfix.jsonl
"""
import hashlib, json, os, shutil, sys
from pathlib import Path
sys.path.insert(0, os.getcwd())
from evaluation.runners import e5t2_ingest as ing  # noqa: F401  (Django setup)
from evaluation.runners.e5_build_and_run_dev import _leaf_to_evidence_item
from extraction.models import RetrievalSnapshot

T2 = Path('research_evaluation_20261030/runs/E5T2')
OLD, NEW = T2/'frozen_20261128', T2/'frozen_20261213'
ret = {r['question_id']: r['retrieved_evidence'] for r in map(json.loads, open(sys.argv[1], encoding='utf-8'))}
G = [json.loads(x) for x in open(OLD/'E5_gold_evidence.jsonl', encoding='utf-8')]
assert set(ret) == {g['question_id'] for g in G}, 'retrieval output must cover all 75 questions'
runs = {}
def run_of(v):
    if v not in runs:
        runs[v] = RetrievalSnapshot.objects.select_related('run__version').get(version_id=v).run
    return runs[v]
sig = lambda items: [(e['evidence_id'], e.get('text'), json.dumps(e.get('table'), sort_keys=True, ensure_ascii=False)) for e in items]
NEW.mkdir(exist_ok=True)
changed = {'gold': [], 'retrieved': []}
with (NEW/'E5_gold_evidence.jsonl').open('w', encoding='utf-8') as f:
    for g in G:
        items = []
        for e in g['gold_evidence']:
            run = run_of(int(e['version']))
            leaf = next(l for l in run.structure['leaves'] if f"a3:v{e['version']}:r{run.pk}:{l['chunk_id']}" == e['evidence_id'])
            items.append(_leaf_to_evidence_item(leaf, run, g['document_id']))
        assert [x['evidence_id'] for x in items] == [x['evidence_id'] for x in g['gold_evidence']]
        new = dict(g, gold_evidence=items, retrieved_evidence=ret[g['question_id']],
                   graph_snapshot=((run_of(int(g['gold_evidence'][0]['version'])).structure.get('graph_index') or {}).get('fingerprint') or '')[:12])
        for mode in changed:
            if sig(new[f'{mode}_evidence']) != sig(g[f'{mode}_evidence']):
                changed[mode].append(g['question_id'])
        f.write(json.dumps(new, ensure_ascii=False) + '\n')
shutil.copy(OLD/'E5_questions.csv', NEW/'E5_questions.csv')
sums = {n: hashlib.sha256((NEW/n).read_bytes()).hexdigest() for n in ('E5_questions.csv', 'E5_gold_evidence.jsonl')}
man = json.loads((OLD/'FREEZE_MANIFEST.json').read_text(encoding='utf-8'))
man.update(frozen_at='2026-12-13', files=sums, supersedes='frozen_20261128', changed_pairs=changed)
man['amendments'] = man.get('amendments', []) + [
    'OCR-text fix (user decision 2026-12-13): 9 tables whose cell grid was unresolved had their text emptied by the '
    'pipeline; they now keep the Surya page OCR (layout_service.refine_page_tables). Same questions, gold regions and '
    'evidence ids; gold items re-read, retrieved evidence re-run (retrieve_hybrid top 12) on the fixed graph, which also '
    'carries the footnote-mark links of 2026-12-12 (symbol marks on words, number-parenthesis marks).']
(NEW/'FREEZE_MANIFEST.json').write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
names = ('E5_questions.csv', 'E5_gold_evidence.jsonl', 'FREEZE_MANIFEST.json')   # same format as frozen_20261128 (_check_freeze)
(NEW/'SHA256SUMS').write_text(''.join(f"{hashlib.sha256((NEW/n).read_bytes()).hexdigest()} *{n}\n" for n in names))
print('changed gold', len(changed['gold']), changed['gold']); print('changed retrieved', len(changed['retrieved']), changed['retrieved'])
