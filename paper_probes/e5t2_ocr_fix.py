"""E5T2: give unresolved tables their Surya page OCR as text (layout_service change, user decision 2026-12-13) on the
stored E5T2 runs, then rebuild structure + references/related passages + graph (rebuild_structures), dense vectors and
the retrieval snapshot. ColPali vectors are kept (page images unchanged).

  --dry (default) list the blocks; --apply back up and fix; --restore put the backup back (then reindex dense again).
  cd MultiModelAndExtract && set -a && . ./.env && set +a && DB_HOST=127.0.0.1 DB_PORT=55443 NEO4J_URI=bolt://127.0.0.1:7698 \
  RAG_INFERENCE_URL= RAG_LOCAL_MODELS=True BGE_MODEL_PATH=... GLINER2_MODEL_PATH=... HF_HUB_OFFLINE=1 \
  ../Contract_DL/runtime/windows-env/Scripts/python.exe -X utf8 ../paper_journal/probes/e5t2_ocr_fix.py [--apply|--restore]
"""
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.getcwd()); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from extraction.models import LayoutExtractionBlock, RetrievalSnapshot
from extraction.repositories import layout_repository
from extraction.services.document_structure_service import analyze_document_structure

# E5 (2026-12-13): OCR_FIX_VERSIONS=226,228,231 OCR_FIX_BACKUP=research_evaluation_20261030/runs/E5/ocr_fix_backup_20261213.json
VERSIONS = tuple(int(v) for v in os.environ.get('OCR_FIX_VERSIONS', '234,237,238,240,241,243').split(','))
BACKUP = Path(os.environ.get('OCR_FIX_BACKUP', 'research_evaluation_20261030/runs/E5T2/ocr_fix_backup_20261213.json'))
MODE = sys.argv[1] if len(sys.argv) > 1 else '--dry'
RUN_FIELDS = ('structure', 'dense_index_status', 'dense_points_count', 'colpali_index_status', 'colpali_points_count')


def targets(run):
    return [b for b in LayoutExtractionBlock.objects.filter(page__run=run)
            if not b.text.strip() and (b.structure_metadata or {}).get('table_structure_status') == 'unresolved'
            and (b.structure_metadata or {}).get('table_original_text', '').strip()]


runs = {v: RetrievalSnapshot.objects.select_related('run__version__contract').get(version_id=v).run for v in VERSIONS}
if MODE == '--dry':
    for v, run in runs.items():
        bs = targets(run)
        print(f'v{v} run {run.pk}: {len(bs)} blocks', [(b.pk, len(b.structure_metadata["table_original_text"])) for b in bs])
        new = analyze_document_structure(layout_repository.structure_records(run), run.version.contract.title)
        print('   top-level keys only in stored structure:', sorted(set(run.structure) - set(new)))
    sys.exit()

from extraction.services.contract_pipeline_service import IndexResult, PlanACollectionIndexer
from extraction.services.document_graph_service import enrich_and_sync, sync_graph
from extraction.services.document_structure_service import context_text
from question_answering.services.knowledge_search_service import refresh_snapshot
dense_text = lambda l: ' > '.join(l['heading_path']) + '\n' + l['text'] + '\n' + context_text(l)


def reindex_changed(run, old_leaves):
    """Embed only leaves whose dense text changed (same deterministic point ids as index_dense); others keep their vectors."""
    before = {l['chunk_id']: dense_text(l) for l in old_leaves}
    changed = [l for l in run.structure['leaves'] if before.get(l['chunk_id']) != dense_text(l)]
    if not changed:
        return 0
    r = layout_repository.indexed_run(run)
    r.structure = dict(run.structure, leaves=changed)
    res = IndexResult.capture(lambda: PlanACollectionIndexer().index_dense(r, replace_existing=False))
    assert res.status in ('COMPLETED', 'SKIPPED'), res.error
    return res.indexed_count


if MODE == '--restore':
    for v, old in json.loads(BACKUP.read_text(encoding='utf-8')).items():
        run = runs[int(v)]
        for pk, text in old['blocks'].items():
            LayoutExtractionBlock.objects.filter(pk=int(pk)).update(text=text)
        cur = run.structure['leaves']
        for f, val in old['run'].items():
            setattr(run, f, val)
        run.structure['graph_index'] = sync_graph(run)
        layout_repository.save_run(run, list(RUN_FIELDS))
        n = reindex_changed(run, cur)   # stale points of split leaves (if any) stay unused: no leaf points to them
        refresh_snapshot(run.version)
        print(f'v{v} restored; {n} vectors re-embedded; graph', run.structure['graph_index'].get('status'))
    BACKUP.with_name('ocr_fix_done_20261213.json').unlink(missing_ok=True)
    sys.exit()

if MODE == '--relations':
    # prepare_document calls the GPU runtime over HTTP (empty RAG_INFERENCE_URL on the host: references 'unavailable',
    # related passages MissingSchema). Recompute both with the local models, as e5t2_relink_references.py does.
    from django.conf import settings
    from extraction.services.document_graph_service import infer_related_passages
    from extraction.services.gliner_entity_service import enrich_document_relations, infer_reference_entities
    from extraction.services.gliner_identity_classifier import infer_passage_links
    from extraction.services.layout_service import publish_document_references
    backup = json.loads(BACKUP.read_text(encoding='utf-8'))
    pair = lambda r: (r['from_id'], r['to_id'])
    for v, run in runs.items():
        old = backup[str(v)]['run']['structure']
        fixed = {f'block:{pk}' for pk in backup[str(v)]['blocks']}
        empty = dict(status='disabled', provider='source_layout', entities=[], relations=[], source_relations=[], errors=[])
        run.structure['knowledge_graph'] = publish_document_references(
            enrich_document_relations(run.structure, empty, request_model=infer_reference_entities))
        run.structure['related_passages'] = infer_related_passages(run.structure,
            candidate_limit=getattr(settings, 'A3_RELATED_PASSAGE_CANDIDATES', 5), link_limit=getattr(settings, 'A3_RELATED_PASSAGE_LIMIT', 2),
            min_logit=getattr(settings, 'A3_RELATED_PASSAGE_MIN_LOGIT', 0.), reviewer=infer_passage_links)
        run.structure['graph_index'] = sync_graph(run)
        assert run.structure['graph_index'].get('status') == 'ready', run.structure['graph_index']
        layout_repository.save_run(run, ['structure'])
        refresh_snapshot(run.version)
        touches = lambda k: any(x.rsplit(':', 2)[0] in fixed for x in k)
        for name, get in (('REFERENCES', lambda t: {pair(r) for r in t.get('knowledge_graph', {}).get('source_relations', [])
                                                     if r.get('origin') == 'gliner2_described_relation'}),
                          ('RELATED', lambda t: {pair(r) for r in t.get('related_passages', {}).get('links', [])})):
            a, b = get(old), get(run.structure)
            print(f'v{v} {name}: {len(a)} -> {len(b)}; +{len(b - a)} (fixed tables {sum(map(touches, b - a))})'
                  f' -{len(a - b)} (fixed tables {sum(map(touches, a - b))})', flush=True)
    sys.exit()

if MODE == '--merge-related':
    # Local BGE/reranker (fp32) differs slightly from the GPU runtime of 2026-11-28: ~3% of RELATED links moved even in
    # v237, whose fixed table got none. Keep the old links, add the new ones that touch a fixed table, and drop an old
    # link only when its source now links to a fixed table (the table took its top-2 slot).
    backup = json.loads(BACKUP.read_text(encoding='utf-8'))
    for v, run in runs.items():
        fixed = {f'block:{pk}' for pk in backup[str(v)]['blocks']}
        touches = lambda l: any(x.rsplit(':', 2)[0] in fixed for x in (l['from_id'], l['to_id']))
        old = backup[str(v)]['run']['structure'].get('related_passages', {})
        new = run.structure['related_passages']   # full local result, or an earlier merge (its fixed-table links are the same)
        assert new.get('status') == 'complete', new.get('status')
        added = [l for l in new['links'] if touches(l)]
        limit = old.get('link_limit', 2)
        per_source = {}
        for l in added:
            per_source[l['from_id']] = per_source.get(l['from_id'], 0) + 1
        kept, by_source = [], {}
        for l in old.get('links', []):
            if not touches(l):
                by_source.setdefault(l['from_id'], []).append(l)
        for src, ls in by_source.items():   # a source keeps at most link_limit links, best logits first
            kept += sorted(ls, key=lambda l: -l['rerank_logit'])[:max(0, limit - per_source.get(src, 0))]
        run.structure['related_passages'] = dict(old, links=kept + added, merge_note='old links kept; new links touching '
            'OCR-fixed tables added (local models); an old link is dropped only where its source now links to a fixed table')
        run.structure['graph_index'] = sync_graph(run)
        assert run.structure['graph_index'].get('status') == 'ready'
        layout_repository.save_run(run, ['structure'])
        refresh_snapshot(run.version)
        print(f"v{v} RELATED: old {len(old.get('links', []))} -> {len(kept) + len(added)} (+{len(added)} fixed-table, "
              f"-{len(old.get('links', [])) - len(kept)} displaced)", flush=True)
    sys.exit()

assert MODE == '--apply'
# one version at a time (the Windows process can segfault): its backup is written once, before any change, and never
# overwritten; a version is redone safely (text from table_original_text, structure rebuilt from the blocks)
DONE = BACKUP.with_name('ocr_fix_done_20261213.json')
done = json.loads(DONE.read_text(encoding='utf-8')) if DONE.exists() else {}
backup = json.loads(BACKUP.read_text(encoding='utf-8')) if BACKUP.exists() else {}
for v, run in runs.items():
    if str(v) in done:
        continue
    if str(v) not in backup:
        backup[str(v)] = dict(run={f: getattr(run, f) for f in RUN_FIELDS}, blocks={b.pk: b.text for b in targets(run)})
        BACKUP.write_text(json.dumps(backup, ensure_ascii=False), encoding='utf-8')
    old_leaves = backup[str(v)]['run']['structure']['leaves']
    for pk in backup[str(v)]['blocks']:
        b = LayoutExtractionBlock.objects.get(pk=int(pk))
        b.text = b.structure_metadata['table_original_text']
        b.save(update_fields=['text'])
    new = analyze_document_structure(layout_repository.structure_records(run), run.version.contract.title)
    run.structure = {**backup[str(v)]['run']['structure'], **new}   # keeps colpali ids, visual graph, reading analysis
    enrich_and_sync(run)                                             # references + related passages + Neo4j
    assert run.structure['graph_index'].get('status') == 'ready', run.structure['graph_index']
    layout_repository.save_run(run, ['structure'])
    n = reindex_changed(run, old_leaves)
    refresh_snapshot(run.version)
    a = {l['chunk_id']: l['text'] for l in old_leaves}; b = {l['chunk_id']: l['text'] for l in run.structure['leaves']}
    done[str(v)] = dict(tables=len(backup[str(v)]['blocks']), leaves=[len(a), len(b)], text_changed=sum(a.get(k) != b[k] for k in b),
                        vectors=n, references=sum(r.get('origin') == 'gliner2_described_relation'
                                                  for r in run.structure['knowledge_graph'].get('source_relations', [])),
                        related=len(run.structure.get('related_passages', {}).get('links', [])))
    DONE.write_text(json.dumps(done, indent=1), encoding='utf-8')
    print(f'v{v}:', done[str(v)], flush=True)
