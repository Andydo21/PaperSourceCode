"""E9 live execution on 8 independent MMLongBench-Doc documents (non-DENSO) in Postgres/Neo4j.

Runs:
  1. Extracts exact identical OCR blocks for 8 reference-rich MMLB docs from Postgres (15433).
  2. Runs live local GPU GLiNER2 (/rag/gliner2_references) once per doc and caches spans.
  3. Runs live local GPU BGE-M3 (/rag/embed) + Gemini pair-wise confirmation (R3) on REFERENCES_UNCERTAIN.
  4. Executes all 4 baselines R0, R1, R2, R3 on the exact same OCR blocks -> E9_link_predictions.jsonl.
  5. Exports E9_annotation_workbench.csv (all candidate blocks + R0-R3 predictions) for human gold audit.
  6. Runs live query-level retrieval impact (with vs without reference edges in Neo4j) across
     reference-bearing sentences -> E9_query_impact.csv + E9_live_summary.md.
"""
from collections import defaultdict
import csv
import json
import os
from pathlib import Path
import random
import sys
import time

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
for line in (Path(__file__).resolve().parents[2] / '.env').read_text(encoding='utf-8').splitlines():
    if '=' in line and not line.lstrip().startswith('#'):
        k, v = line.split('=', 1)
        os.environ.setdefault(k.strip(), v.strip().strip("'\""))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django  # noqa: E402
django.setup()

from unittest.mock import patch  # noqa: E402
from extraction.models import LayoutExtractionRun  # noqa: E402
from extraction.services import document_graph_service  # noqa: E402
from extraction.services.contract_pipeline_service import retrieve_hybrid  # noqa: E402
from extraction.services.gliner_entity_service import (  # noqa: E402
    request_reference_entities,
    source_layout_excluded,
    source_text_eligible,
)

from evaluation.exp_protocol import EVAL_DIR, bootstrap_ci, exact_mcnemar, get_git_commit  # noqa: E402
from evaluation.runners.e9_reference_robustness import (  # noqa: E402
    run_r0_regex_exact,
    run_r1_gliner_exact,
    run_r2_current_linker,
    run_r3_confirmed_linker,
)

TARGET_DOCS = ('MMLB-01', 'MMLB-05', 'MMLB-08', 'MMLB-09', 'MMLB-11', 'MMLB-12', 'MMLB-14', 'MMLB-16')
RUNTIME_URL = os.environ.get('RAG_INFERENCE_URL', 'http://127.0.0.1:8010').rstrip('/')
GEMINI_BASE_URL = 'https://generativelanguage.googleapis.com/v1beta/openai'
GEMINI_MODEL = 'gemini-3.5-flash-lite'
GEMINI_RPM = float(os.environ.get('GEMINI_RPM', '14'))
REFERENCE_REASONS = {'document_reference', 'described_reference'}


def _live_bge_embed(texts):
    vecs = []
    for i in range(0, len(texts), 32):
        r = requests.post(RUNTIME_URL + '/rag/embed', json=dict(texts=texts[i:i + 32], purpose='document'), timeout=300)
        r.raise_for_status()
        vecs.extend(r.json()['embeddings'])
    return vecs


def _make_gemini_confirmer(api_key, cache, stats=None):
    """Pair confirmer. Returns True/False, or None when the API failed (never cached, so a rerun retries it).

    stats (optional dict) collects: pairs, cache_hits, api_requests (HTTP posts incl. retries), errors,
    api_ms (wall time of HTTP posts), prompt_tokens, completion_tokens.
    """
    stats = stats if stats is not None else {}
    for k in ('pairs', 'cache_hits', 'api_requests', 'errors', 'api_ms', 'prompt_tokens', 'completion_tokens',
              'throttle_ms', 'rate_limited'):
        stats.setdefault(k, 0)
    last_post = [0.0]
    schema = {
        'type': 'json_schema',
        'json_schema': {
            'name': 'ref_confirm',
            'strict': True,
            'schema': {
                'type': 'object',
                'additionalProperties': False,
                'required': ['refers', 'reason'],
                'properties': {
                    'refers': {'type': 'boolean'},
                    'reason': {'type': 'string'},
                },
            },
        },
    }

    def confirm(src_block, tgt_block, link):
        key = f"{src_block.get('id')}->{tgt_block.get('id')}|{link.get('from_quote')}"
        stats['pairs'] += 1
        if key in cache and cache[key].get('reason') != 'error':
            stats['cache_hits'] += 1
            return bool(cache[key]['refers'])
        prompt = (
            'Decide whether the quoted expression in Source genuinely refers to Target as another part of the same document '
            '(e.g. "the following table" pointing to Target table), rather than an ordinary mention or running header '
            '(e.g. "Table of Contents" or generic "table" in prose).\n\n'
            f"Expression: {link.get('from_quote')}\n"
            f"Source passage: {(src_block.get('text') or '')[:600]}\n\n"
            f"Target passage: {(tgt_block.get('text') or '')[:600]}\n"
        )
        headers = {'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'}
        body = dict(
            model=GEMINI_MODEL,
            messages=[
                dict(role='system', content='Return strict JSON indicating whether Source refers to Target.'),
                dict(role='user', content=prompt),
            ],
            temperature=0.0,
            max_tokens=150,
            response_format=schema,
        )
        verdict = None
        for attempt in range(4):
            try:
                # Free tier allows GEMINI_RPM requests/minute; spacing them keeps 429s out of the measurement.
                wait = last_post[0] + 60.0 / GEMINI_RPM - time.perf_counter()
                if wait > 0:
                    time.sleep(wait)
                    stats['throttle_ms'] += wait * 1000.0
                stats['api_requests'] += 1
                t = time.perf_counter()
                last_post[0] = t
                resp = requests.post(f'{GEMINI_BASE_URL}/chat/completions', headers=headers, json=body, timeout=60)
                req_ms = (time.perf_counter() - t) * 1000.0
                stats['api_ms'] += req_ms
                stats.setdefault('request_log', []).append(dict(ms=round(req_ms, 3), status=resp.status_code))
                if resp.status_code == 429:
                    stats['rate_limited'] += 1
                    if 'PerDay' in resp.text:
                        # Daily quota: retrying only turns every remaining pair into an error.
                        raise SystemExit('Gemini daily quota exhausted; rerun after the reset (00:00 Pacific)')
                    time.sleep(60)  # per-minute limit: wait for the window to reset
                    stats['throttle_ms'] += 60000.0  # quota wait, not processing time
                    continue
                if resp.status_code in (500, 502, 503, 504):
                    time.sleep(2 ** attempt + random.random())
                    continue
                resp.raise_for_status()
                data = resp.json()
                verdict = json.loads(data['choices'][0]['message']['content'])
                usage = data.get('usage') or {}
                stats['prompt_tokens'] += usage.get('prompt_tokens') or 0
                stats['completion_tokens'] += usage.get('completion_tokens') or 0
                break
            except Exception:
                time.sleep(2 ** attempt)
        if verdict is None:
            # A failed request is not a "no": do not cache it, report it.
            stats['errors'] += 1
            return None
        cache[key] = verdict
        return bool(verdict.get('refers'))

    return confirm


def run_live_e9(out_dir=None):
    out_dir = Path(out_dir or (EVAL_DIR / 'runs' / 'E9'))
    out_dir.mkdir(parents=True, exist_ok=True)
    api_key = os.environ.get('GEMINI_API_KEY')
    git_commit = get_git_commit()

    # Load latest completed runs for TARGET_DOCS
    latest = {}
    for run in LayoutExtractionRun.objects.filter(
        status='COMPLETED',
        version__contract__contract_code__in=TARGET_DOCS,
    ).select_related('version__contract').order_by('id'):
        latest[run.version.contract.contract_code] = run

    spans_cache_path = out_dir / 'E9_live_blocks_and_spans.jsonl'
    cached_docs = {}
    if spans_cache_path.exists():
        for line in spans_cache_path.open(encoding='utf-8'):
            if line.strip():
                d = json.loads(line)
                cached_docs[d['document_id']] = d

    confirm_cache_path = out_dir / 'E9_r3_confirm_cache.json'
    confirm_cache = json.loads(confirm_cache_path.read_text(encoding='utf-8')) if confirm_cache_path.exists() else {}
    confirm_fn = _make_gemini_confirmer(api_key, confirm_cache) if api_key else None

    pred_rows = []
    workbench_rows = []
    summary_counts = defaultdict(lambda: dict(mentions=0, numbered_links=0, uncertain_links=0, total_links=0, confirm_calls=0, confirm_ms=0.0))

    for code in TARGET_DOCS:
        run = latest.get(code)
        if not run:
            print(f'Skipping {code}: no completed run', flush=True)
            continue
        tree = run.structure or {}
        if code in cached_docs:
            blocks = cached_docs[code]['blocks']
            gliner_spans = cached_docs[code]['gliner_spans']
            print(f'Loaded cached blocks/spans for {code} ({len(blocks)} blocks, {len(gliner_spans)} spans)', flush=True)
        else:
            leaves = [l for l in tree.get('leaves', []) if source_text_eligible(l) and not source_layout_excluded(l)]
            leaves.sort(key=lambda l: (type(l.get('reading_document_position')) is not int, l.get('reading_document_position') or 0))
            blocks = [
                dict(id=l['chunk_id'], text=l['text'], layout=l.get('layout_type'), page_number=l.get('page_number'))
                for l in leaves
            ]
            t0 = time.perf_counter()
            res = request_reference_entities([dict(id=b['id'], text=b['text'], layout=b['layout']) for b in blocks])
            gliner_spans = res['spans']
            print(f'GLiNER2 {code}: {len(blocks)} blocks -> {len(gliner_spans)} spans in {time.perf_counter()-t0:.1f}s', flush=True)
            doc_rec = dict(document_id=code, run_id=run.pk, blocks=blocks, gliner_spans=gliner_spans)
            with spans_cache_path.open('a', encoding='utf-8') as f:
                f.write(json.dumps(doc_rec, ensure_ascii=False) + '\n')
            cached_docs[code] = doc_rec

        # Run R0, R1, R2, R3 on IDENTICAL OCR blocks
        r0 = run_r0_regex_exact(blocks)
        r1 = run_r1_gliner_exact(blocks, gliner_spans)
        r2 = run_r2_current_linker(blocks, gliner_spans, embed_fn=_live_bge_embed)
        r3 = run_r3_confirmed_linker(blocks, gliner_spans, embed_fn=_live_bge_embed, confirm_fn=confirm_fn)
        confirm_cache_path.write_text(json.dumps(confirm_cache, ensure_ascii=False, indent=2), encoding='utf-8')

        block_map = {b['id']: b for b in blocks}
        for res in (r0, r1, r2, r3):
            cid = res['config_id']
            pred_rows.append(dict(experiment_id='E9', git_commit=git_commit, document_id=code, run_id=run.pk, **res))
            sc = summary_counts[cid]
            sc['mentions'] += len(res['mentions'])
            sc['total_links'] += len(res['links'])
            sc['numbered_links'] += sum(1 for l in res['links'] if l.get('edge_type') != 'REFERENCES_UNCERTAIN')
            sc['uncertain_links'] += sum(1 for l in res['links'] if l.get('edge_type') == 'REFERENCES_UNCERTAIN')
            sc['confirm_calls'] += res.get('confirm_calls', 0)
            sc['confirm_ms'] += res.get('confirm_latency_ms', 0.0)

        # Build human annotation workbench rows comparing R0, R1, R2, R3 per (from_id, quote)
        by_src = defaultdict(lambda: {'R0': [], 'R1': [], 'R2': [], 'R3': []})
        for res in (r0, r1, r2, r3):
            for lk in res['links']:
                by_src[lk['from_id']][res['config_id']].append(f"{lk['from_quote']} -> {lk['to_id']} ({lk['edge_type']})")
        for src_id, per_cfg in sorted(by_src.items()):
            sb = block_map.get(src_id, {})
            # Pick representative target preview from R2/R3/R0
            workbench_rows.append(dict(
                document_id=code,
                source_block_id=src_id,
                page_number=sb.get('page_number', ''),
                layout=sb.get('layout', ''),
                source_text=' '.join((sb.get('text') or '').split())[:350],
                R0_links=' ; '.join(per_cfg['R0']),
                R1_links=' ; '.join(per_cfg['R1']),
                R2_links=' ; '.join(per_cfg['R2']),
                R3_links=' ; '.join(per_cfg['R3']),
                human_gold_mentions='',
                human_gold_target_or_no_target='',
                human_note='',
            ))
        print(
            f"  {code} links: R0={len(r0['links'])}, R1={len(r1['links'])}, "
            f"R2={len(r2['links'])} (unc={sum(l['edge_type']=='REFERENCES_UNCERTAIN' for l in r2['links'])}), "
            f"R3={len(r3['links'])} (confirm_calls={r3['confirm_calls']})",
            flush=True,
        )

    with (out_dir / 'E9_link_predictions.jsonl').open('w', encoding='utf-8') as f:
        for row in pred_rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')

    if workbench_rows:
        with (out_dir / 'E9_annotation_workbench.csv').open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(workbench_rows[0].keys()))
            w.writeheader()
            w.writerows(workbench_rows)

    # Query-level impact: test required-evidence recall WITH vs WITHOUT reference edges in Neo4j
    # Sample up to 10 published numbered REFERENCES per doc across TARGET_DOCS (deterministic order)
    orig_neighbors = document_graph_service.repository.neighbors

    def neighbors_no_refs(*args, **kwargs):
        return [row for row in orig_neighbors(*args, **kwargs) if row.get('reason') not in REFERENCE_REASONS]

    query_impact_rows = []
    for code in TARGET_DOCS:
        run = latest.get(code)
        if not run:
            continue
        tree = run.structure or {}
        leaf_by_id = {l['chunk_id']: l for l in tree.get('leaves', [])}
        rels = [
            r for r in (tree.get('knowledge_graph') or {}).get('source_relations', [])
            if r.get('link_method') == 'identifier' and r.get('from_id') in leaf_by_id and r.get('to_id') in leaf_by_id
        ][:10]
        version = run.version
        for idx, rel in enumerate(rels, 1):
            src_leaf = leaf_by_id[rel['from_id']]
            query_text = ' '.join((src_leaf.get('text') or '').split())[:300]
            target_id = rel['to_id']
            try:
                t0 = time.perf_counter()
                with_sel, _ = retrieve_hybrid(query_text, tree, version)
                ms_with = round((time.perf_counter() - t0) * 1000.0, 1)
                with_ids = {s.get('chunk_id') for s in with_sel}
                hit_with = 1 if target_id in with_ids else 0

                t1 = time.perf_counter()
                with patch.object(document_graph_service.repository, 'neighbors', neighbors_no_refs):
                    no_sel, _ = retrieve_hybrid(query_text, tree, version)
                ms_no = round((time.perf_counter() - t1) * 1000.0, 1)
                no_ids = {s.get('chunk_id') for s in no_sel}
                hit_no = 1 if target_id in no_ids else 0

                query_impact_rows.append(dict(
                    document_id=code,
                    query_id=f'{code}_ref_{idx:02d}',
                    from_id=rel['from_id'],
                    target_id=target_id,
                    from_quote=rel.get('from_quote', ''),
                    hit_with_refs=hit_with,
                    hit_without_refs=hit_no,
                    n_sources_with_refs=len(with_ids),
                    n_sources_without_refs=len(no_ids),
                    latency_ms_with_refs=ms_with,
                    latency_ms_without_refs=ms_no,
                ))
            except Exception as exc:
                print(f'  query_impact skip {code}#{idx}: {type(exc).__name__}: {str(exc)[:120]}', flush=True)
        print(f'  query_impact {code}: {len([r for r in query_impact_rows if r["document_id"]==code])} queries tested', flush=True)

    if query_impact_rows:
        with (out_dir / 'E9_query_impact.csv').open('w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(query_impact_rows[0].keys()))
            w.writeheader()
            w.writerows(query_impact_rows)

    # Write E9_live_summary.md
    md = [
        '# E9 Live Baseline Comparison & Query-Level Impact (8 Independent MMLongBench-Doc Documents)',
        '',
        f'- **Documents:** `{", ".join(TARGET_DOCS)}` (completely independent of DENSO)',
        f'- **Git commit:** `{git_commit}` | **R3 confirmer:** `{GEMINI_MODEL}` (temperature 0, `REFERENCES_UNCERTAIN` only)',
        '- **Important:** Prediction counts & query-level retrieval impact below are exact live measurements. Full Mention Detection P/R and Target Linking Accuracy require completing human gold annotation in `E9_annotation_workbench.csv` -> `E9_reference_gold.jsonl` (including missed mentions & `no_target` labels).',
        '',
        '## 1. Baseline Predictions Summary (Identical OCR Blocks)',
        '',
        '| Config | Method | Mentions | Numbered Links | Uncertain Links | Total Links | R3 Confirm Calls | R3 Confirm Latency (ms) |',
        '|---|---|---:|---:|---:|---:|---:|---:|',
    ]
    names = {
        'R0': 'Regex + Exact Matching',
        'R1': 'GLiNER2 + Exact Matching',
        'R2': 'Current Reference Linker (v7)',
        'R3': 'Current Linker + Query-time Confirmation',
    }
    for cid in ('R0', 'R1', 'R2', 'R3'):
        sc = summary_counts[cid]
        md.append(
            f"| {cid} | {names[cid]} | {sc['mentions']} | {sc['numbered_links']} | {sc['uncertain_links']} | "
            f"{sc['total_links']} | {sc['confirm_calls']} | {sc['confirm_ms']:.1f} |"
        )

    if query_impact_rows:
        w_hits = [r['hit_with_refs'] for r in query_impact_rows]
        n_hits = [r['hit_without_refs'] for r in query_impact_rows]
        ci_w = bootstrap_ci(w_hits)
        ci_n = bootstrap_ci(n_hits)
        mc = exact_mcnemar([bool(x) for x in w_hits], [bool(x) for x in n_hits])
        md += [
            '',
            '## 2. Query-Level Retrieval Impact (With vs. Without Graph Reference Edges)',
            '',
            f"- **Queries evaluated:** `{len(query_impact_rows)}` across {len({r['document_id'] for r in query_impact_rows})} independent MMLongBench-Doc documents",
            f"- **Target recall WITH reference edges:** `{ci_w['mean']:.4f}` ({sum(w_hits)}/{len(w_hits)}, 95% CI `[{ci_w['low']:.4f}, {ci_w['high']:.4f}]`)",
            f"- **Target recall WITHOUT reference edges:** `{ci_n['mean']:.4f}` ({sum(n_hits)}/{len(n_hits)}, 95% CI `[{ci_n['low']:.4f}, {ci_n['high']:.4f}]`)",
            f"- **Paired exact McNemar test:** with-only=`{mc['a_only']}`, without-only=`{mc['b_only']}`, **p = `{mc['p_value']:.6f}`**",
        ]

    (out_dir / 'E9_live_summary.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    print('=== E9 LIVE COMPLETE ===', flush=True)
    print((out_dir / 'E9_live_summary.md').read_text(encoding='utf-8'), flush=True)


def run_e9_latency(out_dir, *, repeats=5, source_dir=None, fresh_cache=False):
    """R2/R3 latency on the cached OCR blocks + GLiNER2 spans of the original live run (read only).

    The confirm cache starts empty: run 1 is cold (every R3 pair is a real Gemini request); with
    fresh_cache=False later runs reuse it (warm, internal time only), with True every run is cold.
    Writes E9_latency_raw.jsonl / E9_latency_summary.csv / E9_latency_confirm_cache_run<k>.json in out_dir.
    linker_internal_ms = R2 wall time minus embedding HTTP; llm_confirmation_ms = R3 confirm loop wall time
    (includes backoff sleeps); api_ms = time inside HTTP posts only.
    """
    import statistics
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    source_dir = Path(source_dir or (EVAL_DIR / 'runs' / 'E9'))
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        raise SystemExit('GEMINI_API_KEY missing')
    docs = [json.loads(l) for l in (source_dir / 'E9_live_blocks_and_spans.jsonl').open(encoding='utf-8') if l.strip()]
    raw = []
    cache = {}
    raw_path = out_dir / 'E9_latency_raw.jsonl'
    raw_path.write_text('', encoding='utf-8')  # appended per document so a quota stop keeps finished rows
    for run in range(1, repeats + 1):
        if fresh_cache:
            cache = {}
        stats = {}
        confirm_fn = _make_gemini_confirmer(api_key, cache, stats)
        for d in docs:
            emb = dict(ms=0.0, calls=0)

            def embed(texts):
                t = time.perf_counter()
                try:
                    return _live_bge_embed(texts)
                finally:
                    emb['ms'] += (time.perf_counter() - t) * 1000.0
                    emb['calls'] += 1
            before = dict(stats)
            n_logged = len(stats.get('request_log', []))
            t0 = time.perf_counter()
            r2 = run_r2_current_linker(d['blocks'], d['gliner_spans'], embed_fn=embed)
            r2_ms = (time.perf_counter() - t0) * 1000.0
            # R3 = R2 + confirmation: reuse the R2 links so only the confirmation step is timed.
            with patch('evaluation.runners.e9_reference_robustness.run_r2_current_linker', return_value=r2):
                r3 = run_r3_confirmed_linker(d['blocks'], d['gliner_spans'], confirm_fn=confirm_fn)
            delta = {k: stats[k] - before.get(k, 0) for k in stats if k != 'request_log'}
            raw.append(dict(
                run=run, document_id=d['document_id'],
                r2_total_ms=round(r2_ms, 3), embedding_ms=round(emb['ms'], 3), embedding_requests=emb['calls'],
                linker_internal_ms=round(r2_ms - emb['ms'], 3),
                uncertain_pairs=r3['confirm_calls'], llm_confirmation_ms=r3['confirm_latency_ms'],
                api_ms=round(delta['api_ms'], 3), api_requests=delta['api_requests'], cache_hits=delta['cache_hits'],
                confirm_errors=r3['confirm_errors'], prompt_tokens=delta['prompt_tokens'], completion_tokens=delta['completion_tokens'],
                throttle_ms=round(delta['throttle_ms'], 3), rate_limited=delta['rate_limited'],
                r3_kept_uncertain=sum(l['edge_type'] == 'REFERENCES_UNCERTAIN' for l in r3['links']),
                r3_total_end_to_end_ms=round(r2_ms + r3['confirm_latency_ms'], 3),
                request_log=stats.get('request_log', [])[n_logged:],
            ))
            print({k: v for k, v in raw[-1].items() if k != 'request_log'}, flush=True)
            with raw_path.open('a', encoding='utf-8') as f:
                f.write(json.dumps(raw[-1]) + '\n')
            # Saved per document so a quota stop keeps the verdicts already paid for.
            (out_dir / f'E9_latency_confirm_cache_run{run}.json').write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding='utf-8')
    per_run = defaultdict(lambda: defaultdict(float))
    for r in raw:
        for k, v in r.items():
            if isinstance(v, (int, float)) and k != 'run':
                per_run[r['run']][k] += v
    keys = ('r2_total_ms', 'embedding_ms', 'linker_internal_ms', 'llm_confirmation_ms', 'api_ms', 'throttle_ms', 'rate_limited', 'r3_total_end_to_end_ms',
            'api_requests', 'uncertain_pairs', 'confirm_errors', 'prompt_tokens', 'completion_tokens', 'r3_kept_uncertain')
    summary = []
    for k in keys:
        xs = [per_run[run][k] for run in sorted(per_run)]
        s = sorted(xs)
        summary.append(dict(metric=f'{k} (sum over 8 docs per run)', runs=len(xs), mean=round(statistics.mean(xs), 3),
                            median=round(statistics.median(xs), 3), p95=round(s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))], 3),
                            per_run=' '.join(f'{x:.1f}' for x in xs)))
    with (out_dir / 'E9_latency_summary.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)
    return summary


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'latency':
        for row in run_e9_latency(sys.argv[2], repeats=int(sys.argv[3]) if len(sys.argv) > 3 else 5,
                                  fresh_cache='--fresh-cache' in sys.argv):
            print(row)
    else:
        run_live_e9()
