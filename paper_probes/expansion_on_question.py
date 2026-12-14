"""Probe: when a question asks about the sentence that holds a reference ("See Note 8", "Table 4 shows ..."), does
single-document retrieval bring the referenced target into the context, and is it the graph that brings it?
Each question is the source sentence around the mention (no question writing, so no hand bias). Retrieval runs twice:
graph expansion on and off (A3_GRAPH_ENABLED). Numberless (UNCERTAIN) edges also report the Qwen check state.
Run from MultiModelAndExtract after `. scratch/host.env.sh`, runtime + Qdrant + Neo4j up, no extraction running:
$PY -X utf8 ../paper_journal/probes/expansion_on_question.py MMLB-01 MMLB-16 [--per-doc 12]"""
import collections, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from django.test import override_settings
from extraction.models import LayoutExtractionRun
from extraction.services.contract_pipeline_service import retrieve_hybrid
from extraction.services.document_graph_service import expand_graph
from extraction.services.gliner_entity_service import CHECKED_LINK_METHODS

args = sys.argv[1:]
per_doc = int(args[args.index('--per-doc') + 1]) if '--per-doc' in args else 12
codes = [a for a in args if a.startswith(('MMLB', 'EVAL'))]
rows = []
for code in codes:
    run = LayoutExtractionRun.objects.filter(version__contract__contract_code=code, status='COMPLETED').latest('id')
    tree = run.structure
    leaves = {l['chunk_id']: l for l in tree['leaves']}
    links = (tree.get('knowledge_graph') or {}).get('document_relations', {}).get('reference_proposals', [])
    seen, picked = set(), []
    for p in links:  # one question per source passage; REFERENCES first, then a few UNCERTAIN
        if p['from_id'] not in seen and p['from_id'] != p['to_id']:
            seen.add(p['from_id']); picked.append(p)
    picked = ([p for p in picked if p['link_method'] not in CHECKED_LINK_METHODS][:per_doc]
              + [p for p in picked if p['link_method'] in CHECKED_LINK_METHODS][:per_doc // 3])
    print(f'== {code} run {run.id}: {len(links)} links, {len(picked)} questions', flush=True)
    for p in picked:
        s = leaves[p['from_id']]['text']; i = p['from_char_start']
        question = s[max(0, s.rfind('.', 0, i) + 1):(s.find('.', p['from_char_end']) + 1) or None].strip()[:300]
        result = {}
        for mode, flag in (('graph', True), ('no_graph', False)):
            with override_settings(A3_GRAPH_ENABLED=flag):
                selected, coverage = retrieve_hybrid(question, tree, run.version)
            by_id = {x['chunk_id']: x for x in selected}
            result[mode] = dict(source=p['from_id'] in by_id, target=p['to_id'] in by_id,
                                reason=by_id.get(p['to_id'], {}).get('expansion_reason'), selected=len(selected),
                                reasons=dict(collections.Counter(x.get('expansion_reason') for x in selected)),
                                graph={k: v for k, v in coverage.get('graph', {}).items() if k != 'seed_neighbors'})
            if flag:  # which graph edge brought each expanded passage (retrieval labels them all neo4j_source_relation)
                expanded, _ = expand_graph(run, tree, [x for x in selected if x.get('expansion_reason') == 'query_match'])
                why = collections.defaultdict(set)
                for leaf in expanded['leaves']:
                    for target, reasons in (leaf.get('graph_relation_reasons') or {}).items():
                        why[target].update(reasons)
                result[mode]['edge_reasons'] = dict(collections.Counter(
                    '+'.join(sorted(why.get(x['chunk_id'], {'not_graph'}))) for x in selected
                    if x.get('expansion_reason') != 'query_match'))
        kind = 'UNC' if p['link_method'] in CHECKED_LINK_METHODS else 'REF'
        g, n = result['graph'], result['no_graph']
        print(f"  {kind} p{leaves[p['from_id']].get('page_number')}->p{leaves[p['to_id']].get('page_number')} "
              f"target graph={'Y' if g['target'] else '-'}({g['reason']}) no_graph={'Y' if n['target'] else '-'} "
              f"src={'Y' if g['source'] else '-'} n={g['selected']}/{n['selected']} "
              f"check={g['graph'].get('described_reference_check')} sim_gate={g['graph'].get('similarity_omitted')}/{g['graph'].get('similarity_candidates')} "
              f"edges={g.get('edge_reasons')} | {question[:60]!r}", flush=True)
        rows.append(dict(code=code, kind=kind, link_method=p['link_method'], question=question,
                         target_text=leaves[p['to_id']]['text'][:120], **result))
out = Path(__file__).with_suffix('.jsonl')
out.write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n', encoding='utf-8')
for kind in ('REF', 'UNC'):
    k = [r for r in rows if r['kind'] == kind]
    if k:
        print(f"{kind}: {len(k)} questions | target in context: graph {sum(r['graph']['target'] for r in k)}, "
              f"no graph {sum(r['no_graph']['target'] for r in k)} | brought only by graph "
              f"{sum(r['graph']['target'] and not r['no_graph']['target'] for r in k)} | mean context "
              f"{sum(r['graph']['selected'] for r in k)/len(k):.1f} vs {sum(r['no_graph']['selected'] for r in k)/len(k):.1f}")
edges = collections.Counter()
for r in rows:
    edges.update(r['graph'].get('edge_reasons', {}))
print('passages added by edge reason (all questions):', dict(edges.most_common()))
