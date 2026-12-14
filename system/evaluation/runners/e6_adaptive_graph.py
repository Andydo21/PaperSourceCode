"""E6: Controlled / Adaptive Graph Expansion (G0-G4) per EXP.docx Section III.

Baselines & proposed method on identical seeds and identical token budget:
  G0  Seeds Only (E2 mode A)
  G1  Adjacent Expansion (E2 mode B: previous/next reading-order neighbors)
  G2  Structural One-hop (E2 mode C: B + parent, siblings, figure links)
  G3  Strict Scope-aware (E2 mode D: C restricted to seed heading scope)
  G4  Adaptive Scope-aware (new): prioritizes in-scope parent/table/footnote/
      figure/adjacent neighbors, locks seeds first under budget, never crosses
      document root or snapshot boundaries, gates REFERENCES_UNCERTAIN behind
      explicit confirmation, and admits cross-sibling evidence outside heading
      scope only via a valid numbered REFERENCES edge or a cross-encoder
      relevance gate (live /rag/rerank when online, or cached BGE reranker
      logits from retrieval.json when offline).

Usage (from MultiModelAndExtract):
  python -X utf8 -m evaluation.runners.e6_adaptive_graph \\
      research_evaluation_20261030/frozen_20261030 \\
      research_evaluation_20261030/runs/E6 [--use-live-reranker]
"""
import argparse
from collections import defaultdict
import csv
import json
import os
from pathlib import Path
import time

import requests

from ..ablation_adapters import messages
from ..exp_protocol import (
    bootstrap_ci,
    count_chat_tokens,
    file_sha256,
    get_git_commit,
    make_log_record,
    paired_sign_test,
    validate_log_record,
)
from ..metrics import evidence_metrics
from .pilot_run import E2_BUDGET, E2_SEEDS, E2_STRUCTURAL, Frozen, GraphIndex, same_scope

RUNTIME = os.getenv('RAG_INFERENCE_URL', 'http://localhost:8010').rstrip('/')

DEFAULT_G4_CONFIG = dict(
    hops=1,
    budget_tokens=E2_BUDGET,
    seed_count=E2_SEEDS,
    cross_sibling_min_logit=0.0,
    cross_sibling_pool_rank_cap=10,
    cross_sibling_relative_margin=4.0,
    max_cross_siblings_per_seed=3,
    allow_root_traversal=False,
    allow_cross_snapshot=False,
    require_confirm_for_uncertain_ref=True,
    preserve_seed_priority=True,
)

CONFIG_SPECS = [
    dict(id='G0', name='Seeds Only', e2_mode='A', description='Top-k retrieved seeds with no graph expansion.'),
    dict(id='G1', name='Adjacent Expansion', e2_mode='B', description='1-hop NEXT/PREVIOUS reading-order blocks.'),
    dict(id='G2', name='Structural One-hop', e2_mode='C', description='G1 + CONTAINS parent/siblings + figure links.'),
    dict(id='G3', name='Strict Scope-aware', e2_mode='D', description='G2 restricted strictly to seed heading scope.'),
    dict(
        id='G4',
        name='Adaptive Scope-aware',
        e2_mode='G4',
        description=(
            'Tiered in-scope expansion (parent/table/footnote/figure/adjacent/numbered REFERENCES) + '
            'cross-sibling admission gated by valid numbered REFERENCES or BGE cross-encoder relevance; '
            'seeds locked first; no root/cross-snapshot traversal.'
        ),
        params=DEFAULT_G4_CONFIG,
    ),
]


def _serialize_yaml_simple(obj, indent=0):
    """Minimal dependency-free YAML writer for E6_graph_configs.yaml."""
    pad = '  ' * indent
    if isinstance(obj, dict):
        lines = []
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                lines.append(f'{pad}{k}:')
                lines.append(_serialize_yaml_simple(v, indent + 1))
            elif isinstance(v, bool):
                lines.append(f'{pad}{k}: {"true" if v else "false"}')
            elif v is None:
                lines.append(f'{pad}{k}: null')
            elif isinstance(v, (int, float)):
                lines.append(f'{pad}{k}: {v}')
            else:
                lines.append(f'{pad}{k}: {json.dumps(str(v), ensure_ascii=False)}')
        return '\n'.join(lines)
    if isinstance(obj, list):
        lines = []
        for item in obj:
            if isinstance(item, dict):
                first = True
                for k, v in item.items():
                    prefix = f'{pad}- ' if first else f'{pad}  '
                    first = False
                    if isinstance(v, (dict, list)):
                        lines.append(f'{prefix}{k}:')
                        lines.append(_serialize_yaml_simple(v, indent + 2))
                    elif isinstance(v, bool):
                        lines.append(f'{prefix}{k}: {"true" if v else "false"}')
                    elif isinstance(v, (int, float)):
                        lines.append(f'{prefix}{k}: {v}')
                    else:
                        lines.append(f'{prefix}{k}: {json.dumps(str(v), ensure_ascii=False)}')
            else:
                lines.append(f'{pad}- {json.dumps(item, ensure_ascii=False)}')
        return '\n'.join(lines)
    return f'{pad}{json.dumps(obj, ensure_ascii=False)}'


def _live_rerank_scores(query, texts, runtime_url=RUNTIME):
    scores = []
    for start in range(0, len(texts), 30):
        resp = requests.post(
            runtime_url + '/rag/rerank',
            json=dict(query=query, passages=texts[start:start + 30]),
            timeout=120,
        )
        resp.raise_for_status()
        scores.extend(resp.json()['scores'])
    return scores


class AdaptiveGraphIndex(GraphIndex):
    """Extends GraphIndex to inspect REFERENCES, REFERENCES_UNCERTAIN, and snapshot scope."""

    def __init__(self, graph):
        super().__init__(graph)
        self.scope = graph.get('scope') or {}
        self.snapshot_key = self.scope.get('key') or f'v{self.version}:r{self.run}'

    def g4_candidates(self, chunk):
        """Return candidate tuples (leaf_key, edge_label, tier, review_status, via_root).

        Tiers:
          1: numbered REFERENCES, parent heading, table/footnote/figure links, adjacent NEXT/PREVIOUS
          2: sibling evidence outside heading scope (must pass numbered REFERENCES or cross-encoder gate)
          3: REFERENCES_UNCERTAIN (requires explicit pair confirmation)
        """
        key = self.evidence_key.get(chunk)
        if key is None:
            return []
        found = []
        # Direct evidence-to-evidence reference edges
        for e in self.out[key] + self.into[key]:
            other = e['target'] if e['source'] == key else e['source']
            if other == key or other not in self.nodes:
                continue
            etype = e.get('type', '')
            if etype == 'REFERENCES':
                found.append((other, 'references', 1, e.get('review_status', 'unreviewed'), False))
            elif etype == 'REFERENCES_UNCERTAIN':
                found.append((other, 'references_uncertain', 3, e.get('review_status', 'candidate'), False))
            elif etype in E2_STRUCTURAL[2:]:
                found.append((other, etype.lower(), 1, e.get('review_status', 'unreviewed'), False))

        for owner in self.owners(key):
            owner_node = self.nodes.get(owner, {})
            if owner_node.get('kind') == 'document':
                continue
            for e in self.out[owner] + self.into[owner]:
                other = e['target'] if e['source'] == owner else e['source']
                etype = e.get('type', '')
                if etype == 'NEXT':
                    label = 'previous' if e['target'] == owner else 'next'
                    for leaf in self.leaves(other):
                        found.append((leaf, label, 1, e.get('review_status', 'source_extracted'), False))
                elif etype == 'CONTAINS' and e['target'] == owner:
                    parent = self.nodes.get(e['source'], {})
                    is_root = parent.get('kind') == 'document'
                    if not is_root:
                        for leaf in self.leaves(e['source']):
                            found.append((leaf, 'parent', 1, e.get('review_status', 'source_extracted'), False))
                        for child in self.out[e['source']]:
                            if child.get('type') == 'CONTAINS' and child['target'] != owner:
                                for leaf in self.leaves(child['target']):
                                    found.append((leaf, 'sibling', 2, child.get('review_status', 'source_extracted'), False))
                    else:
                        # Record rejected root-level siblings only for auditability if needed; never admit.
                        pass
                elif etype in E2_STRUCTURAL[2:]:
                    targets = [other] if self.nodes.get(other, {}).get('category') == 'evidence' else self.leaves(other)
                    for leaf in targets:
                        found.append((leaf, etype.lower(), 1, e.get('review_status', 'unreviewed'), False))

        # Deduplicate keeping lowest tier (highest priority) per target leaf
        best = {}
        for leaf, label, tier, rstatus, via_root in found:
            if leaf == key or leaf not in self.nodes:
                continue
            prev = best.get(leaf)
            if prev is None or tier < prev[2]:
                best[leaf] = (leaf, label, tier, rstatus, via_root)
        return sorted(best.values(), key=lambda x: (x[2], x[1], x[0]))


def expand_e6(
    fz,
    graphs,
    seeds,
    config_id,
    question,
    ranked_pool,
    *,
    g4_config=None,
    token_counter=count_chat_tokens,
    reranker_fn=None,
    confirm_uncertain_fn=None,
):
    """Run G0, G1, G2, G3, or G4 expansion with full edge-level audit trace."""
    cfg = dict(DEFAULT_G4_CONFIG, **(g4_config or {}))
    budget = cfg['budget_tokens']
    selected = list(seeds)
    trace = []

    def chat_tokens(ids):
        return token_counter(messages(question, [fz.nodes[i] for i in ids], 'E'))

    if chat_tokens(selected) > budget:
        raise ValueError('Seeds exceed E6 token budget')

    if config_id == 'G0':
        return selected, trace

    if config_id in ('G1', 'G2', 'G3'):
        mode_map = {'G1': 'B', 'G2': 'C', 'G3': 'D'}
        mode = mode_map[config_id]
        for seed in seeds:
            seed_node = fz.nodes[seed]
            g = graphs[seed_node['version']]
            for target, edge, distance in g.candidates(seed_node['production_source']['chunk_id'], mode):
                eid = g.evidence_id(target)
                node = fz.nodes.get(eid)
                reason = None
                if node is None:
                    reason = 'missing_leaf'
                elif eid in selected:
                    reason = 'already_selected'
                elif node.get('version') != seed_node.get('version'):
                    reason = 'snapshot_boundary'
                elif not node['text'].strip() and not node.get('table'):
                    reason = 'no_text'
                elif mode == 'D' and not same_scope(seed_node, node):
                    reason = 'scope_boundary'
                elif chat_tokens(selected + [eid]) > budget:
                    reason = 'token_budget'
                trace.append(dict(
                    config_id=config_id, seed=seed, target=eid, edge=edge, distance=distance,
                    accepted=reason is None, reason=reason or 'admitted',
                ))
                if reason is None:
                    selected.append(eid)
        return selected, trace

    if config_id != 'G4':
        raise ValueError(f'Unknown E6 config_id: {config_id}')

    # G4: Adaptive Scope-aware Expansion
    pool_by_id = {row['evidence_id']: row for row in (ranked_pool or [])}
    seed_logits = [pool_by_id[s]['neural_logit'] for s in seeds if s in pool_by_id and pool_by_id[s].get('neural_logit') is not None]
    top_seed_logit = max(seed_logits) if seed_logits else 0.0

    # Gather candidates across ALL seeds before expanding Tier 2 so seed priority is preserved across seeds.
    tier1_queue = []
    tier2_queue = []
    tier3_queue = []

    for seed in seeds:
        seed_node = fz.nodes[seed]
        g = graphs[seed_node['version']]
        for target_key, edge_label, tier, rstatus, via_root in g.g4_candidates(seed_node['production_source']['chunk_id']):
            eid = g.evidence_id(target_key)
            node = fz.nodes.get(eid)
            in_scope = bool(node is not None and same_scope(seed_node, node))
            item = dict(
                seed=seed, seed_node=seed_node, target=eid, node=node, edge=edge_label,
                tier=tier, review_status=rstatus, via_root=via_root, in_scope=in_scope,
                snapshot_key=g.snapshot_key,
            )
            if edge_label == 'references_uncertain':
                tier3_queue.append(item)
            elif tier == 1 or in_scope:
                tier1_queue.append(item)
            else:
                tier2_queue.append(item)

    # Optionally score uncached cross-sibling candidates with live cross-encoder if available
    live_scores = {}
    if reranker_fn is not None and tier2_queue:
        to_score = [it for it in tier2_queue if it['node'] is not None and it['target'] not in pool_by_id]
        if to_score:
            scored = reranker_fn(question, [it['node']['text'] for it in to_score])
            for it, score in zip(to_score, scored):
                live_scores[it['target']] = float(score)

    def _try_admit(item, extra_reason=None, score=None):
        node = item['node']
        eid = item['target']
        seed_node = item['seed_node']
        reason = extra_reason
        if reason is None:
            if item['via_root']:
                reason = 'document_root_forbidden'
            elif node is None:
                reason = 'missing_leaf'
            elif eid in selected:
                reason = 'already_selected'
            elif node.get('version') != seed_node.get('version') or node.get('document_id') != seed_node.get('document_id'):
                reason = 'snapshot_boundary'
            elif not node['text'].strip() and not node.get('table'):
                reason = 'no_text'
            elif chat_tokens(selected + [eid]) > budget:
                reason = 'token_budget'
        trace.append(dict(
            config_id='G4',
            seed=item['seed'],
            target=eid,
            edge=item['edge'],
            tier=item['tier'],
            in_scope=item['in_scope'],
            review_status=item['review_status'],
            reranker_score=score,
            accepted=reason is None,
            reason=reason or 'admitted',
        ))
        if reason is None:
            selected.append(eid)
            return True
        return False

    # Pass 1: In-scope structural, table, footnote, figure, adjacent, and numbered REFERENCES
    for item in tier1_queue:
        _try_admit(item)

    # Pass 2: Cross-sibling outside heading scope — gated by cross-encoder relevance & per-seed cap
    cross_sibling_count = {s: 0 for s in seeds}
    # Sort Tier 2 candidates by descending relevance score so best cross-siblings enter budget first
    def _tier2_rank(it):
        eid = it['target']
        if eid in live_scores:
            return live_scores[eid]
        if eid in pool_by_id and pool_by_id[eid].get('neural_logit') is not None:
            return float(pool_by_id[eid]['neural_logit'])
        return -1e9

    for item in sorted(tier2_queue, key=_tier2_rank, reverse=True):
        eid = item['target']
        pool_entry = pool_by_id.get(eid)
        score = live_scores.get(eid)
        if score is None and pool_entry is not None:
            score = pool_entry.get('neural_logit')

        if cross_sibling_count[item['seed']] >= cfg['max_cross_siblings_per_seed']:
            _try_admit(item, extra_reason='cross_sibling_cap', score=score)
            continue

        # Gate: either positive cross-encoder logit, OR inside top-M ranked pool within relative margin of top seed
        passed_absolute = score is not None and score >= cfg['cross_sibling_min_logit']
        passed_relative = (
            pool_entry is not None
            and pool_entry.get('rank', 10**9) <= cfg['cross_sibling_pool_rank_cap']
            and score is not None
            and score >= (top_seed_logit - cfg['cross_sibling_relative_margin'])
        )
        if not (passed_absolute or passed_relative):
            _try_admit(item, extra_reason='cross_sibling_reranker_rejected', score=score)
            continue

        if _try_admit(item, score=score):
            cross_sibling_count[item['seed']] += 1

    # Pass 3: REFERENCES_UNCERTAIN — requires explicit confirmation
    for item in tier3_queue:
        if cfg['require_confirm_for_uncertain_ref']:
            confirmed = bool(confirm_uncertain_fn and confirm_uncertain_fn(item['seed_node'], item['node']))
            if not confirmed:
                _try_admit(item, extra_reason='uncertain_ref_unconfirmed')
                continue
        _try_admit(item)

    return selected, trace


def run_e6_offline(frozen_dir, out_dir, *, use_live_reranker=False):
    frozen_dir = Path(frozen_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    fz = Frozen(frozen_dir)
    graphs = {
        g['version_id']: AdaptiveGraphIndex(g)
        for g in json.loads((fz.path / 'graphs.json').read_text(encoding='utf-8'))
    }
    git_commit = get_git_commit()
    corpus_sha = file_sha256(fz.path / 'evidence.jsonl')[:12]
    graph_sha = file_sha256(fz.path / 'graphs.json')[:12]

    reranker_fn = None
    reranker_mode = 'cached_retrieval_bge_reranker_v2_m3'
    if use_live_reranker:
        reranker_fn = _live_rerank_scores
        reranker_mode = 'live_bge_reranker_v2_m3'

    # Write E6_graph_configs.yaml
    yaml_payload = dict(
        experiment_id='E6',
        frozen_dir=str(frozen_dir),
        corpus_snapshot=corpus_sha,
        graph_snapshot=graph_sha,
        git_commit=git_commit,
        reranker_mode=reranker_mode,
        budget_tokens=E2_BUDGET,
        seed_count=E2_SEEDS,
        configs=CONFIG_SPECS,
    )
    (out_dir / 'E6_graph_configs.yaml').write_text(_serialize_yaml_simple(yaml_payload) + '\n', encoding='utf-8')

    per_question_rows = []
    trace_rows = []
    log_rows = []
    by_config = {c['id']: [] for c in CONFIG_SPECS}

    for q in fz.questions:
        qid = q['question_id']
        seeds = fz.retrieved_ids(qid, E2_SEEDS)
        ranked_pool = fz.retrieval['questions'][qid]['ranked']
        required = set(q['required_evidence_ids'])
        gold = set(q['gold_evidence_ids'])
        multi = len(required) > 1
        doc_id = fz.nodes[seeds[0]].get('document_id') if seeds else ''

        for spec in CONFIG_SPECS:
            cid = spec['id']
            t0 = time.perf_counter()
            selected, trace = expand_e6(
                fz,
                graphs,
                seeds,
                cid,
                q['question'],
                ranked_pool,
                reranker_fn=reranker_fn,
            )
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            prompt_tokens = count_chat_tokens(messages(q['question'], [fz.nodes[i] for i in selected], 'E'))
            as_gold = fz.as_gold(selected)
            met = evidence_metrics(as_gold, q['gold_evidence_ids'], q['required_evidence_ids'], max(1, len(as_gold)))
            req_rec = met['required_evidence_recall']
            ev_prec = len(set(as_gold) & gold) / len(set(as_gold)) if as_gold else 0.0

            # Count required evidence explicitly dropped by token_budget or rejected by gate
            budget_dropped_req = sum(
                1 for tr in trace
                if not tr['accepted'] and tr['reason'] == 'token_budget'
                and fz.equivalent.get(tr['target'], tr['target']) in required
            )
            gate_dropped_req = sum(
                1 for tr in trace
                if not tr['accepted'] and tr['reason'] in ('scope_boundary', 'cross_sibling_reranker_rejected', 'cross_sibling_cap')
                and fz.equivalent.get(tr['target'], tr['target']) in required
            )

            row = dict(
                experiment_id='E6',
                config_id=cid,
                config_name=spec['name'],
                question_id=qid,
                stratum=q.get('stratum', ''),
                multi_source=multi,
                n_required=len(required),
                n_sources=len(selected),
                added_sources=len(selected) - len(seeds),
                required_evidence_recall=round(req_rec, 6) if req_rec is not None else '',
                evidence_precision=round(ev_prec, 6),
                prompt_tokens=prompt_tokens,
                expansion_latency_ms=latency_ms,
                budget_dropped_required=budget_dropped_req,
                gate_dropped_required=gate_dropped_req,
                answer_accuracy='pending_generation',
                attribute_leakage_rate='pending_generation',
            )
            per_question_rows.append(row)
            by_config[cid].append(row)

            for tr in trace:
                trace_rows.append(dict(
                    experiment_id='E6',
                    question_id=qid,
                    stratum=q.get('stratum', ''),
                    target_is_required=fz.equivalent.get(tr['target'], tr['target']) in required,
                    **tr,
                ))

            log_rec = validate_log_record(make_log_record(
                experiment_id='E6',
                config_id=cid,
                question_id=qid,
                document_id=doc_id,
                corpus_snapshot=corpus_sha,
                graph_snapshot=graph_sha,
                git_commit=git_commit,
                model_id='evidence_level_only_no_generator',
                model_revision=reranker_mode,
                seed=0,
                evidence_ids=selected,
                prompt_tokens=prompt_tokens,
                output_tokens=0,
                raw_answer=None,
                final_answer=None,
                citations=[],
                latency_ms=latency_ms,
                gold_answer=q['reference_answer'],
                grade=None,
                error_type=None if req_rec == 1.0 else 'incomplete_required_evidence',
                required_evidence_ids=q['required_evidence_ids'],
                required_evidence_recall=req_rec,
                evidence_precision=ev_prec,
            ))
            log_rows.append(log_rec)

    # Write E6_expansion_trace.jsonl and E6_protocol_log.jsonl
    with (out_dir / 'E6_expansion_trace.jsonl').open('w', encoding='utf-8') as f:
        for r in trace_rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    with (out_dir / 'E6_protocol_log.jsonl').open('w', encoding='utf-8') as f:
        for r in log_rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

    # Write E6_results.csv (per-question) and E6_summary.csv (aggregated with 95% CI & paired tests)
    pq_fields = list(per_question_rows[0].keys())
    with (out_dir / 'E6_results.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=pq_fields)
        w.writeheader()
        w.writerows(per_question_rows)

    summary_rows = []
    g4_recs = [float(r['required_evidence_recall']) for r in by_config['G4']]
    for spec in CONFIG_SPECS:
        cid = spec['id']
        rows = by_config[cid]
        recs = [float(r['required_evidence_recall']) for r in rows]
        multi_recs = [float(r['required_evidence_recall']) for r in rows if r['multi_source']]
        single_recs = [float(r['required_evidence_recall']) for r in rows if not r['multi_source']]
        precs = [float(r['evidence_precision']) for r in rows]
        srcs = [int(r['n_sources']) for r in rows]
        toks = [int(r['prompt_tokens']) for r in rows]
        lats = [float(r['expansion_latency_ms']) for r in rows]
        b_drop = sum(int(r['budget_dropped_required']) for r in rows)
        g_drop = sum(int(r['gate_dropped_required']) for r in rows)
        ci = bootstrap_ci(recs)
        ci_multi = bootstrap_ci(multi_recs)
        p_vs_g4 = paired_sign_test(g4_recs, recs) if cid != 'G4' else dict(wins=0, losses=0, ties=len(recs), p_value=1.0)
        summary_rows.append(dict(
            config_id=cid,
            method=spec['name'],
            n_questions=len(rows),
            req_evidence_recall=round(ci['mean'], 4),
            req_recall_ci95_low=round(ci['low'], 4),
            req_recall_ci95_high=round(ci['high'], 4),
            multi_source_recall=round(ci_multi['mean'], 4),
            single_source_recall=round(sum(single_recs) / len(single_recs), 4),
            evidence_precision=round(sum(precs) / len(precs), 4),
            mean_sources=round(sum(srcs) / len(srcs), 2),
            mean_prompt_tokens=round(sum(toks) / len(toks), 1),
            mean_latency_ms=round(sum(lats) / len(lats), 2),
            budget_dropped_required=b_drop,
            gate_dropped_required=g_drop,
            g4_vs_cfg_wins=p_vs_g4['wins'],
            g4_vs_cfg_losses=p_vs_g4['losses'],
            g4_vs_cfg_ties=p_vs_g4['ties'],
            g4_vs_cfg_sign_p=round(p_vs_g4['p_value'], 4),
            answer_accuracy='pending_generation',
            attribute_leakage_rate='pending_generation',
        ))

    with (out_dir / 'E6_summary.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    # Write E6_failure_cases.md with explicit cross-sibling analysis (P005, P010, P034)
    by_q_cfg = {(r['question_id'], r['config_id']): r for r in per_question_rows}
    lines = [
        '# E6 Failure & Cross-Sibling Analysis (DENSO 50, Frozen Snapshot)',
        '',
        f'- **Corpus snapshot:** `{corpus_sha}` | **Graph snapshot:** `{graph_sha}` | **Git commit:** `{git_commit}`',
        f'- **Reranker mode:** `{reranker_mode}` | **Budget:** `{E2_BUDGET}` tokens | **Seeds:** top-{E2_SEEDS}',
        '- **Note:** Evidence-level metrics below are exact measurements. Answer Accuracy and ALR are marked `pending_generation` until vLLM (Qwen 7B) / Gemini generation is run on the selected evidence.',
        '',
        '## 1. Summary Table (G0-G4)',
        '',
        '| Config | Method | Req. Recall (95% CI) | Multi-Source Recall | Precision | Mean Sources | Mean Tokens | Budget-Dropped Req | G4 vs Config (W-L-T, p) |',
        '|---|---|---:|---:|---:|---:|---:|---:|---|',
    ]
    for s in summary_rows:
        lines.append(
            f"| {s['config_id']} | {s['method']} | {s['req_evidence_recall']:.4f} [{s['req_recall_ci95_low']:.4f}, {s['req_recall_ci95_high']:.4f}] | "
            f"{s['multi_source_recall']:.4f} | {s['evidence_precision']:.4f} | {s['mean_sources']:.2f} | "
            f"{s['mean_prompt_tokens']:.1f} | {s['budget_dropped_required']} | "
            f"{s['g4_vs_cfg_wins']}-{s['g4_vs_cfg_losses']}-{s['g4_vs_cfg_ties']} (p={s['g4_vs_cfg_sign_p']:.4f}) |"
        )

    lines += [
        '',
        '## 2. Cross-Sibling Cases Previously Missed by Strict Scope-Aware (G3)',
        '',
        '| Question | Stratum | G0 | G1 | G2 (Struct) | G3 (Strict) | G4 (Adaptive) | G2 vs G4 Sources | Outcome |',
        '|---|---|---:|---:|---:|---:|---:|---:|---|',
    ]
    cross_qids = [
        q['question_id'] for q in fz.questions
        if float(by_q_cfg[(q['question_id'], 'G2')]['required_evidence_recall'])
        > float(by_q_cfg[(q['question_id'], 'G3')]['required_evidence_recall'])
    ]
    for qid in cross_qids:
        r0, r1, r2, r3, r4 = [by_q_cfg[(qid, c)] for c in ('G0', 'G1', 'G2', 'G3', 'G4')]
        rec4, rec3, rec2 = float(r4['required_evidence_recall']), float(r3['required_evidence_recall']), float(r2['required_evidence_recall'])
        outcome = 'Full recovery vs G3' if rec4 >= rec2 else ('Partial recovery vs G3' if rec4 > rec3 else 'Still missed')
        lines.append(
            f"| {qid} | {r4['stratum']} | {float(r0['required_evidence_recall']):.3f} | "
            f"{float(r1['required_evidence_recall']):.3f} | {rec2:.3f} | {rec3:.3f} | **{rec4:.3f}** | "
            f"{r2['n_sources']} vs {r4['n_sources']} | {outcome} |"
        )

    lines += [
        '',
        '## 3. All Incomplete Questions under G4 (Req. Recall < 1.0)',
        '',
    ]
    missed_g4 = [r for r in by_config['G4'] if float(r['required_evidence_recall']) < 1.0]
    if not missed_g4:
        lines.append('None (100% required evidence recall under G4).')
    else:
        for r in missed_g4:
            qid = r['question_id']
            g2_rec = float(by_q_cfg[(qid, 'G2')]['required_evidence_recall'])
            q_traces = [t for t in trace_rows if t['question_id'] == qid and t['config_id'] == 'G4' and t['target_is_required']]
            reasons = ', '.join(f"{t['edge']}:{t['reason']}" for t in q_traces) or 'not_in_1hop_neighborhood_of_top3_seeds'
            lines.append(
                f"- **{qid}** ({r['stratum']}): G4 recall={float(r['required_evidence_recall']):.3f} "
                f"(G2={g2_rec:.3f}, sources={r['n_sources']}, budget_dropped={r['budget_dropped_required']}, "
                f"gate_dropped={r['gate_dropped_required']}) — trace: `{reasons}`"
            )

    (out_dir / 'E6_failure_cases.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return summary_rows


def _timed(fn, acc, key):
    """Wrap fn so each call adds its wall time (ms) to acc[key + '_ms'] and counts acc[key + '_calls']."""
    def wrapped(*a, **kw):
        t = time.perf_counter()
        try:
            return fn(*a, **kw)
        finally:
            acc[key + '_ms'] += (time.perf_counter() - t) * 1000.0
            acc[key + '_calls'] += 1
    return wrapped


def run_e6_latency(frozen_dir, out_dir, *, repeats=5, use_live_reranker=False, configs=('G2', 'G4'), generator=None):
    """Component latency for E6, repeated; writes only E6_latency_raw.jsonl and E6_latency_summary.csv in out_dir.

    total_expansion_ms = wall time of expand_e6; serialization_ms = token counting / prompt building inside it
    (budget checks) plus the final prompt; reranking_ms = live /rag/rerank HTTP (0 when cached logits are used);
    graph_traversal_ms = total_expansion_ms - serialization inside expansion - reranking. No LLM is called in E6.
    generator(chat, evidence_ids) -> dict(ok, latency_ms, output_tokens): when given, each prompt is generated
    sequentially and end_to_end_ms = total_expansion_ms + final_serialization_ms + generation_ms.
    """
    import statistics
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fz = Frozen(Path(frozen_dir))
    graphs = {g['version_id']: AdaptiveGraphIndex(g) for g in json.loads((fz.path / 'graphs.json').read_text(encoding='utf-8'))}
    raw = []
    for run in range(1, repeats + 1):
        for q in fz.questions:
            seeds = fz.retrieved_ids(q['question_id'], E2_SEEDS)
            pool = fz.retrieval['questions'][q['question_id']]['ranked']
            for cid in configs:
                acc = defaultdict(float)
                t0 = time.perf_counter()
                selected, _ = expand_e6(
                    fz, graphs, seeds, cid, q['question'], pool,
                    token_counter=_timed(count_chat_tokens, acc, 'serialization'),
                    reranker_fn=_timed(_live_rerank_scores, acc, 'reranking') if use_live_reranker else None,
                )
                total = (time.perf_counter() - t0) * 1000.0
                t1 = time.perf_counter()
                chat = messages(q['question'], [fz.nodes[i] for i in selected], 'E')
                prompt_tokens = count_chat_tokens(chat)
                final_ser = (time.perf_counter() - t1) * 1000.0
                gen = generator(chat, list(selected)) if generator else None
                raw.append(dict(
                    run=run, question_id=q['question_id'], config_id=cid,
                    reranker_mode='live' if use_live_reranker else 'cached_logits',
                    total_expansion_ms=round(total, 3),
                    graph_traversal_ms=round(total - acc['serialization_ms'] - acc['reranking_ms'], 3),
                    serialization_in_expansion_ms=round(acc['serialization_ms'], 3),
                    serialization_calls=int(acc['serialization_calls']),
                    final_serialization_ms=round(final_ser, 3),
                    reranking_ms=round(acc['reranking_ms'], 3),
                    reranker_requests=int(acc['reranking_calls']),
                    llm_confirmation_ms=0.0, llm_calls=0,
                    n_sources=len(selected), prompt_tokens=prompt_tokens,
                    **(dict(generation_ms=gen['latency_ms'] if gen['ok'] else None, generation_ok=gen['ok'], output_tokens=gen['output_tokens'],
                            end_to_end_ms=round(total + final_ser + gen['latency_ms'], 3) if gen['ok'] else None) if gen else {}),
                ))
    with (out_dir / 'E6_latency_raw.jsonl').open('w', encoding='utf-8') as f:
        for r in raw:
            f.write(json.dumps(r) + '\n')

    def p95(xs):
        xs = sorted(xs)
        return xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]
    metrics = ('total_expansion_ms', 'graph_traversal_ms', 'serialization_in_expansion_ms', 'final_serialization_ms', 'reranking_ms')
    if generator:  # failed generations stay in raw with None and are left out of these two metrics
        metrics += ('generation_ms', 'end_to_end_ms')
    summary = []
    for cid in configs:
        rows = [r for r in raw if r['config_id'] == cid]
        s = dict(config_id=cid, reranker_mode=rows[0]['reranker_mode'], runs=repeats, n=len(rows),
                 mean_reranker_requests=round(sum(r['reranker_requests'] for r in rows) / len(rows), 3),
                 mean_prompt_tokens=round(sum(r['prompt_tokens'] for r in rows) / len(rows), 1))
        if generator:
            s['generation_failed'] = sum(not r['generation_ok'] for r in rows)
        for m in metrics:
            xs = [r[m] for r in rows if r.get(m) is not None]
            s.update({f'{m}_mean': round(statistics.mean(xs), 3), f'{m}_median': round(statistics.median(xs), 3), f'{m}_p95': round(p95(xs), 3)})
        run_means = [statistics.mean(r['total_expansion_ms'] for r in rows if r['run'] == k) for k in range(1, repeats + 1)]
        s['total_ms_per_run_means'] = ' '.join(f'{x:.2f}' for x in run_means)
        summary.append(s)
    with (out_dir / 'E6_latency_summary.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description='Run E6 Controlled / Adaptive Graph Expansion (G0-G4).')
    parser.add_argument('frozen', nargs='?', default='research_evaluation_20261030/frozen_20261030')
    parser.add_argument('out', nargs='?', default='research_evaluation_20261030/runs/E6')
    parser.add_argument('--use-live-reranker', action='store_true', help='Call live /rag/rerank for uncached cross-siblings')
    parser.add_argument('--latency-repeats', type=int, default=0, help='Only measure component latency N times (writes E6_latency_*.csv/jsonl)')
    parser.add_argument('--end-to-end', action='store_true', help='With --latency-repeats: also generate each prompt with Qwen (VLLM_BASE_URL), sequentially')
    args = parser.parse_args()
    if args.latency_repeats:
        generator = None
        if args.end_to_end:
            from .e6_generate_qwen import _call_qwen, _load_env
            _load_env()
            base, model = os.environ['VLLM_BASE_URL'], os.environ.get('QWEN_MODEL_ID', 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ')
            generator = lambda chat, ids: _call_qwen(base, model, chat, ids)
        for row in run_e6_latency(args.frozen, args.out, repeats=args.latency_repeats, use_live_reranker=args.use_live_reranker, generator=generator):
            print(row)
        return
    summary = run_e6_offline(args.frozen, args.out, use_live_reranker=args.use_live_reranker)
    for row in summary:
        print(
            f"{row['config_id']} ({row['method']:22s}): "
            f"rec={row['req_evidence_recall']:.4f} [{row['req_recall_ci95_low']:.4f},{row['req_recall_ci95_high']:.4f}] "
            f"multi={row['multi_source_recall']:.4f} prec={row['evidence_precision']:.4f} "
            f"srcs={row['mean_sources']:5.2f} toks={row['mean_prompt_tokens']:6.1f} "
            f"bdrop={row['budget_dropped_required']} gdrop={row['gate_dropped_required']}"
        )


if __name__ == '__main__':
    main()
