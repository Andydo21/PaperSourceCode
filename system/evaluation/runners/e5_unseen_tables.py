"""E5: Unseen Hierarchical Table Benchmark runner per EXP.docx Section II.

Four controlled methods on identical evidence & fixed token budget:
  E5-A  Flat Text (format A)
  E5-B  Flat Header-path (format H)
  E5-C  Markdown Table + Breadcrumb (format D)
  E5-D  Full Hierarchical Evidence Pods (format E: production pods when
        production_source envelopes exist, else canonical E)

Supports both Gold Evidence mode and Retrieved Evidence mode, enforces
document-level dev/test split and dual-annotator gold verification before
test execution, logs all 20 required fields from EXP.docx Section VI, and
reports per-subgroup metrics (merged_cells, multi_level_headers, footnotes),
95% bootstrap CIs, exact paired McNemar tests, and explicit Win/Tie/Loss of
Full Pods against each baseline.

Usage (from MultiModelAndExtract):
  python -X utf8 -m evaluation.runners.e5_unseen_tables init-kit research_evaluation_20261030/runs/E5
  python -X utf8 -m evaluation.runners.e5_unseen_tables validate research_evaluation_20261030/runs/E5
  python -X utf8 -m evaluation.runners.e5_unseen_tables run research_evaluation_20261030/runs/E5 --mode gold --split dev
  python -X utf8 -m evaluation.runners.e5_unseen_tables report research_evaluation_20261030/runs/E5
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
    EVAL_DIR,
    bootstrap_ci,
    count_chat_tokens,
    exact_mcnemar,
    file_sha256,
    get_git_commit,
    make_log_record,
    validate_log_record,
)
from ..metrics import evidence_metrics
from .pilot_run import answer_schema

E5_METHODS = [
    ('E5-A', 'Flat Text', 'A'),
    ('E5-B', 'Flat Header-path', 'H'),
    ('E5-C', 'Markdown Table + Breadcrumb', 'D'),
    ('E5-D', 'Full Hierarchical Evidence Pods', 'E'),
]

QUESTION_FIELDS = [
    'question_id',
    'document_id',
    'split',
    'question',
    'reference_answer',
    'subject',
    'attribute',
    'value',
    'unit',
    'condition',
    'source_region',
    'has_merged_cells',
    'has_multi_level_headers',
    'has_footnotes',
    'annotator_1_verified',
    'annotator_2_verified',
    'adjudication_status',
    'notes',
]

# Vetted candidate pool of 16 unseen public technical manuals/datasheets (strictly non-DENSO)
# rich in multi-level headers, merged cells (rowspan/colspan), footnotes, and multi-model specs.
UNSEEN_CORPUS_PLAN = [
    dict(document_id='UNSEEN-01', split='dev', vendor='ABB', domain='Industrial Robot',
         title='IRB 1200 Product Specification', table_features='multi_level_headers;merged_cells;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-02', split='dev', vendor='FANUC', domain='Industrial Robot',
         title='LR Mate 200iD Series Datasheet', table_features='multi_level_headers;merged_cells;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-03', split='dev', vendor='Omron', domain='PLC / I/O',
         title='NJ/NX-series Machine Automation Controller Datasheet', table_features='multi_level_headers;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-04', split='dev', vendor='Texas Instruments', domain='Power IC',
         title='TPS54302 Synchronous Buck Converter Datasheet', table_features='multi_level_headers;merged_cells;footnotes',
         status='pending_download'),
    dict(document_id='UNSEEN-05', split='test', vendor='Yaskawa', domain='Industrial Robot',
         title='MOTOMAN GP7 / GP8 Specifications', table_features='multi_level_headers;merged_cells;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-06', split='test', vendor='KUKA', domain='Industrial Robot',
         title='KR AGILUS-2 Technical Data', table_features='multi_level_headers;merged_cells;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-07', split='test', vendor='Universal Robots', domain='Collaborative Robot',
         title='UR5e / UR10e Technical Specifications', table_features='merged_cells;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-08', split='test', vendor='Mitsubishi Electric', domain='Servo Drive',
         title='MELSERVO-J5 Series Specifications Catalog', table_features='multi_level_headers;merged_cells;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-09', split='test', vendor='Siemens', domain='PLC',
         title='SIMATIC S7-1500 CPU Technical Specifications', table_features='multi_level_headers;merged_cells;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-10', split='test', vendor='Panasonic', domain='Servo Motor',
         title='MINAS A6 Series Specifications', table_features='multi_level_headers;merged_cells;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-11', split='test', vendor='Keyence', domain='Industrial Sensor',
         title='LR-Z / IV3 Series Specifications', table_features='multi_level_headers;merged_cells;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-12', split='test', vendor='Schneider Electric', domain='VFD / Inverter',
         title='Altivar Machine ATV320 Technical Data', table_features='multi_level_headers;merged_cells;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-13', split='test', vendor='STMicroelectronics', domain='MCU',
         title='STM32H743xI Electrical Characteristics Datasheet', table_features='multi_level_headers;merged_cells;footnotes',
         status='pending_download'),
    dict(document_id='UNSEEN-14', split='test', vendor='Infineon', domain='IGBT Module',
         title='EconoDUAL 3 FF600R12ME4 Technical Information', table_features='multi_level_headers;merged_cells;footnotes',
         status='pending_download'),
    dict(document_id='UNSEEN-15', split='test', vendor='Festo', domain='Pneumatic Actuator',
         title='DSBC Standards-Based Cylinders Datasheet', table_features='multi_level_headers;merged_cells;footnotes;multi_model',
         status='pending_download'),
    dict(document_id='UNSEEN-16', split='test', vendor='Epson', domain='SCARA Robot',
         title='LS-B / T-Series SCARA Robot Specifications', table_features='multi_level_headers;merged_cells;footnotes;multi_model',
         status='pending_download'),
]


def _bool_str(val):
    return str(val or '').strip().lower() in ('1', 'true', 'yes', 'y')


def init_kit(out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / 'E5_corpus_plan.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(UNSEEN_CORPUS_PLAN[0].keys()))
        w.writeheader()
        w.writerows(UNSEEN_CORPUS_PLAN)

    q_path = out_dir / 'E5_questions.csv'
    if not q_path.exists():
        with q_path.open('w', encoding='utf-8-sig', newline='') as f:
            csv.DictWriter(f, fieldnames=QUESTION_FIELDS).writeheader()

    gold_path = out_dir / 'E5_gold_evidence.jsonl'
    if not gold_path.exists():
        gold_path.write_text('', encoding='utf-8')

    readme = [
        '# E5 Unseen Hierarchical Table Benchmark Kit',
        '',
        '## Checklist per EXP.docx Section II',
        '1. Place 10-20 new non-DENSO technical PDFs in `documents/` (see `E5_corpus_plan.csv` for 16 suggested unseen datasheets split 4 dev / 12 test by document).',
        '2. Ingest PDFs through the exact current pipeline (Surya 2 block-first + TATR + v22 cell OCR + GLiNER2 + Neo4j; ColPali OFF).',
        '3. Author 50-100 questions in `E5_questions.csv` and export matching gold/retrieved evidence envelopes into `E5_gold_evidence.jsonl`.',
        '4. Have **two independent human annotators** verify all gold labels (`annotator_1_verified=true`, `annotator_2_verified=true`, `adjudication_status=resolved`) BEFORE running the `test` split.',
        '5. Validate split & gold integrity:',
        '   ```bash',
        '   python -X utf8 -m evaluation.runners.e5_unseen_tables validate research_evaluation_20261030/runs/E5',
        '   ```',
        '6. Run Gold Evidence and Retrieved Evidence modes across `E5-A`, `E5-B`, `E5-C`, `E5-D`:',
        '   ```bash',
        '   python -X utf8 -m evaluation.runners.e5_unseen_tables run research_evaluation_20261030/runs/E5 --mode gold --split test',
        '   python -X utf8 -m evaluation.runners.e5_unseen_tables run research_evaluation_20261030/runs/E5 --mode retrieved --split test',
        '   ```',
        '7. Generate `E5_summary.csv` and `E5_error_analysis.md` (after blind human grading via E7):',
        '   ```bash',
        '   python -X utf8 -m evaluation.runners.e5_unseen_tables report research_evaluation_20261030/runs/E5',
        '   ```',
    ]
    (out_dir / 'E5_README.md').write_text('\n'.join(readme) + '\n', encoding='utf-8')
    return out_dir


def validate_e5(out_dir, *, allow_unverified_dev=True):
    out_dir = Path(out_dir)
    with (out_dir / 'E5_questions.csv').open(encoding='utf-8-sig') as f:
        q_rows = list(csv.DictReader(f))
    gold_by_q = {}
    gold_path = out_dir / 'E5_gold_evidence.jsonl'
    if gold_path.exists():
        with gold_path.open(encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    gold_by_q[rec['question_id']] = rec

    denso_titles = set()
    idx_path = EVAL_DIR / 'documents' / 'DOCUMENT_INDEX.csv'
    if idx_path.exists():
        with idx_path.open(encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                if row.get('role') != 'distractor':
                    denso_titles.add((row.get('title') or '').strip().lower())

    errors = []
    docs_by_split = defaultdict(set)
    seen_qids = set()

    for r in q_rows:
        qid = (r.get('question_id') or '').strip()
        doc = (r.get('document_id') or '').strip()
        split = (r.get('split') or '').strip().lower()
        if not qid or qid in seen_qids:
            errors.append(f'Missing or duplicate question_id: {qid!r}')
        seen_qids.add(qid)
        if split not in ('dev', 'test'):
            errors.append(f'{qid}: invalid split {split!r}')
        else:
            docs_by_split[split].add(doc)
        if doc.lower() in denso_titles or 'denso' in doc.lower():
            errors.append(f'{qid}: document_id {doc!r} overlaps DENSO corpus')
        for req in ('question', 'reference_answer', 'subject', 'attribute', 'value', 'source_region'):
            if not (r.get(req) or '').strip():
                errors.append(f'{qid}: missing required gold field {req}')
        if qid not in gold_by_q:
            errors.append(f'{qid}: missing entry in E5_gold_evidence.jsonl')
        if split == 'test' or not allow_unverified_dev:
            if not (_bool_str(r.get('annotator_1_verified')) and _bool_str(r.get('annotator_2_verified'))):
                errors.append(f'{qid}: test question lacks dual human verification')
            if (r.get('adjudication_status') or '').strip().lower() not in ('resolved', 'agreed'):
                errors.append(f'{qid}: adjudication_status is not resolved/agreed')

    overlap = docs_by_split['dev'] & docs_by_split['test']
    if overlap:
        errors.append(f'Document leakage between dev and test splits: {sorted(overlap)}')

    return dict(
        ok=len(errors) == 0 and len(q_rows) > 0,
        n_questions=len(q_rows),
        n_dev_docs=len(docs_by_split['dev']),
        n_test_docs=len(docs_by_split['test']),
        errors=errors,
    )


def build_e5_prompt(question, evidence_items, method_id, *, graph=None):
    variant_map = {mid: fmt for mid, _, fmt in E5_METHODS}
    if method_id not in variant_map:
        raise ValueError(f'Unknown E5 method_id: {method_id}')
    fmt = variant_map[method_id]
    use_prod = (
        fmt == 'E'
        and bool(evidence_items)
        and all(item.get('production_source') for item in evidence_items)
    )
    if use_prod:
        try:
            return messages(question, evidence_items, fmt, renderer='production', graph=graph)
        except ValueError:
            pass
    return messages(question, evidence_items, fmt, renderer='canonical', graph=graph)


def _call_openai_compat(base_url, api_key, model_id, chat, evidence_ids, *, seed=0, temperature=0.0, max_tokens=2048):
    headers = {'Content-Type': 'application/json'}
    if api_key:
        headers['Authorization'] = f'Bearer {api_key}'
    body = dict(
        model=model_id,
        messages=chat,
        temperature=temperature,
        max_tokens=max_tokens,
        seed=seed,
        response_format=answer_schema(evidence_ids),
    )
    t0 = time.perf_counter()
    resp = requests.post(base_url.rstrip('/') + '/chat/completions', headers=headers, json=body, timeout=300)
    resp.raise_for_status()
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    payload = resp.json()
    raw = payload['choices'][0]['message']['content']
    usage = payload.get('usage') or {}
    parsed = {}
    try:
        parsed = json.loads(raw)
    except Exception:
        pass
    citations = sorted({
        eid for c in (parsed.get('claims') or []) for eid in (c.get('evidence_ids') or [])
    })
    return dict(
        raw_answer=raw,
        final_answer=parsed.get('answer', raw),
        citations=citations,
        prompt_tokens=usage.get('prompt_tokens') or count_chat_tokens(chat),
        output_tokens=usage.get('completion_tokens') or 0,
        latency_ms=latency_ms,
    )


def run_e5(out_dir, *, mode='gold', split='test', budget_tokens=8000, model_id=None, base_url=None, api_key=None, seed=0):
    out_dir = Path(out_dir)
    check = validate_e5(out_dir, allow_unverified_dev=(split == 'dev'))
    if not check['ok']:
        raise RuntimeError(f'E5 validation failed before run: {check["errors"][:5]}')

    base_url = base_url or os.getenv('VLLM_BASE_URL', 'http://localhost:8000/v1')
    api_key = api_key or os.getenv('VLLM_API_KEY', '')
    model_id = model_id or os.getenv('QWEN_MODEL_ID', 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ')
    git_commit = get_git_commit()
    corpus_sha = file_sha256(out_dir / 'E5_gold_evidence.jsonl')[:12]

    q_rows = [
        r for r in csv.DictReader((out_dir / 'E5_questions.csv').open(encoding='utf-8-sig'))
        if (r.get('split') or '').strip().lower() == split
    ]
    gold_by_q = {
        rec['question_id']: rec
        for rec in (json.loads(l) for l in (out_dir / 'E5_gold_evidence.jsonl').open(encoding='utf-8') if l.strip())
    }

    raw_path = out_dir / 'E5_raw_results.jsonl'
    done = set()
    if raw_path.exists():
        for line in raw_path.open(encoding='utf-8'):
            if line.strip():
                rec = json.loads(line)
                if rec.get('error_type') is None:
                    done.add((rec['question_id'], rec['config_id'], rec.get('evidence_mode')))

    completed = 0
    for q in q_rows:
        qid = q['question_id']
        ev_bundle = gold_by_q[qid]
        items = ev_bundle['gold_evidence'] if mode == 'gold' else ev_bundle['retrieved_evidence']
        req_ids = ev_bundle.get('required_evidence_ids') or [x['evidence_id'] for x in ev_bundle['gold_evidence']]
        ev_ids = [x['evidence_id'] for x in items]
        req_rec = evidence_metrics(ev_ids, req_ids, req_ids, max(1, len(ev_ids)))['required_evidence_recall']

        for method_id, method_name, _ in E5_METHODS:
            if (qid, method_id, mode) in done:
                continue
            chat = build_e5_prompt(q['question'], items, method_id, graph=ev_bundle.get('graph'))
            preflight_tokens = count_chat_tokens(chat)
            if preflight_tokens > budget_tokens:
                rec = validate_log_record(make_log_record(
                    experiment_id='E5',
                    config_id=method_id,
                    question_id=qid,
                    document_id=q['document_id'],
                    corpus_snapshot=corpus_sha,
                    graph_snapshot=ev_bundle.get('graph_snapshot', 'none'),
                    git_commit=git_commit,
                    model_id=model_id,
                    model_revision='fixed',
                    seed=seed,
                    evidence_ids=ev_ids,
                    prompt_tokens=preflight_tokens,
                    output_tokens=0,
                    raw_answer=None,
                    final_answer=None,
                    citations=[],
                    latency_ms=0.0,
                    gold_answer=q['reference_answer'],
                    grade=None,
                    error_type='over_token_budget',
                    evidence_mode=mode,
                    split=split,
                    required_evidence_ids=req_ids,
                    required_evidence_recall=req_rec,
                    has_merged_cells=_bool_str(q.get('has_merged_cells')),
                    has_multi_level_headers=_bool_str(q.get('has_multi_level_headers')),
                    has_footnotes=_bool_str(q.get('has_footnotes')),
                ))
            else:
                try:
                    out = _call_openai_compat(base_url, api_key, model_id, chat, ev_ids, seed=seed)
                    err = None
                except Exception as exc:
                    out = dict(raw_answer=None, final_answer=None, citations=[],
                               prompt_tokens=preflight_tokens, output_tokens=0, latency_ms=0.0)
                    err = f'{type(exc).__name__}: {str(exc)[:200]}'
                rec = validate_log_record(make_log_record(
                    experiment_id='E5',
                    config_id=method_id,
                    question_id=qid,
                    document_id=q['document_id'],
                    corpus_snapshot=corpus_sha,
                    graph_snapshot=ev_bundle.get('graph_snapshot', 'none'),
                    git_commit=git_commit,
                    model_id=model_id,
                    model_revision='fixed',
                    seed=seed,
                    evidence_ids=ev_ids,
                    prompt_tokens=out['prompt_tokens'],
                    output_tokens=out['output_tokens'],
                    raw_answer=out['raw_answer'],
                    final_answer=out['final_answer'],
                    citations=out['citations'],
                    latency_ms=out['latency_ms'],
                    gold_answer=q['reference_answer'],
                    grade=None,
                    error_type=err,
                    evidence_mode=mode,
                    split=split,
                    required_evidence_ids=req_ids,
                    required_evidence_recall=req_rec,
                    has_merged_cells=_bool_str(q.get('has_merged_cells')),
                    has_multi_level_headers=_bool_str(q.get('has_multi_level_headers')),
                    has_footnotes=_bool_str(q.get('has_footnotes')),
                ))
            with raw_path.open('a', encoding='utf-8') as f:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
            completed += 1
    return completed


def report_e5(out_dir):
    """Aggregate E5_raw_results.jsonl (with human grades attached) into E5_summary.csv & E5_error_analysis.md."""
    out_dir = Path(out_dir)
    rows = [json.loads(l) for l in (out_dir / 'E5_raw_results.jsonl').open(encoding='utf-8') if l.strip()]
    if not rows:
        raise ValueError('E5_raw_results.jsonl is empty')

    groups = [
        ('all', lambda r: True),
        ('merged_cells', lambda r: bool(r.get('has_merged_cells'))),
        ('multi_level_headers', lambda r: bool(r.get('has_multi_level_headers'))),
        ('footnotes', lambda r: bool(r.get('has_footnotes'))),
    ]
    modes = sorted({r.get('evidence_mode', 'gold') for r in rows})
    summary = []
    by_mode_cfg_q = defaultdict(dict)
    for r in rows:
        by_mode_cfg_q[(r.get('evidence_mode', 'gold'), r['config_id'])][r['question_id']] = r

    for mode in modes:
        for gname, pred in groups:
            for mid, mname, _ in E5_METHODS:
                sub = [r for r in rows if r.get('evidence_mode', 'gold') == mode and r['config_id'] == mid and pred(r)]
                if not sub:
                    continue
                graded = [r for r in sub if r.get('grade') in ('correct', 'partial', 'wrong', 'no_answer')]
                acc_ci = bootstrap_ci([1 if r['grade'] == 'correct' else 0 for r in graded]) if graded else dict(mean=None, low=None, high=None)
                alr_vals = [1 if (r.get('leaked_claims') or 0) > 0 else 0 for r in graded]
                alr_ci = bootstrap_ci(alr_vals) if graded else dict(mean=None, low=None, high=None)
                req_rec = sum(float(r.get('required_evidence_recall') or 0.0) for r in sub) / len(sub)
                tot_c = sum(int(r.get('cited_claims_total') or 0) for r in graded)
                tot_u = sum(int(r.get('unsupported_citations') or 0) for r in graded)
                cf = (tot_c - tot_u) / tot_c if tot_c > 0 else None
                mean_tok = sum(int(r.get('prompt_tokens') or 0) for r in sub) / len(sub)
                mean_lat = sum(float(r.get('latency_ms') or 0.0) for r in sub) / len(sub)
                summary.append(dict(
                    evidence_mode=mode,
                    subgroup=gname,
                    config_id=mid,
                    method=mname,
                    n=len(sub),
                    n_graded=len(graded),
                    strict_accuracy=round(acc_ci['mean'], 4) if acc_ci['mean'] is not None else '',
                    acc_ci95_low=round(acc_ci['low'], 4) if acc_ci['low'] is not None else '',
                    acc_ci95_high=round(acc_ci['high'], 4) if acc_ci['high'] is not None else '',
                    alr_q_share=round(alr_ci['mean'], 4) if alr_ci['mean'] is not None else '',
                    required_evidence_recall=round(req_rec, 4),
                    citation_faithfulness=round(cf, 4) if cf is not None else '',
                    mean_prompt_tokens=round(mean_tok, 1),
                    mean_latency_ms=round(mean_lat, 1),
                ))

    with (out_dir / 'E5_summary.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)

    md = ['# E5 Unseen Hierarchical Table Benchmark — Pairwise & Error Analysis', '']
    for mode in modes:
        md.append(f'## Mode: `{mode}` — Full Pods (`E5-D`) vs Baselines')
        md.append('')
        md.append('| Comparison | Paired n | E5-D Wins | Baseline Wins | Ties | Exact McNemar p | Verdict |')
        md.append('|---|---:|---:|---:|---:|---:|---|')
        pods_map = by_mode_cfg_q[(mode, 'E5-D')]
        for base_id, base_name, _ in E5_METHODS[:-1]:
            base_map = by_mode_cfg_q[(mode, base_id)]
            shared = sorted(set(pods_map) & set(base_map))
            paired = [
                (pods_map[q]['grade'] == 'correct', base_map[q]['grade'] == 'correct')
                for q in shared
                if pods_map[q].get('grade') in ('correct', 'partial', 'wrong', 'no_answer')
                and base_map[q].get('grade') in ('correct', 'partial', 'wrong', 'no_answer')
            ]
            if not paired:
                md.append(f'| E5-D vs {base_id} ({base_name}) | 0 | - | - | - | - | pending_grading |')
                continue
            mc = exact_mcnemar([a for a, _ in paired], [b for _, b in paired])
            ties = len(paired) - mc['discordant']
            verdict = 'Win' if mc['a_only'] > mc['b_only'] else ('Loss' if mc['b_only'] > mc['a_only'] else 'Tie')
            md.append(
                f"| E5-D vs {base_id} ({base_name}) | {len(paired)} | {mc['a_only']} | {mc['b_only']} | "
                f"{ties} | {mc['p_value']:.4f} | {verdict} |"
            )
        md.append('')

    (out_dir / 'E5_error_analysis.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    return summary


def main():
    parser = argparse.ArgumentParser(description='E5 Unseen Hierarchical Table Benchmark.')
    sub = parser.add_subparsers(dest='cmd', required=True)
    p_init = sub.add_parser('init-kit')
    p_init.add_argument('out', nargs='?', default='research_evaluation_20261030/runs/E5')

    p_val = sub.add_parser('validate')
    p_val.add_argument('out', nargs='?', default='research_evaluation_20261030/runs/E5')

    p_run = sub.add_parser('run')
    p_run.add_argument('out', nargs='?', default='research_evaluation_20261030/runs/E5')
    p_run.add_argument('--mode', choices=('gold', 'retrieved'), default='gold')
    p_run.add_argument('--split', choices=('dev', 'test'), default='dev')
    p_run.add_argument('--budget', type=int, default=8000)

    p_rep = sub.add_parser('report')
    p_rep.add_argument('out', nargs='?', default='research_evaluation_20261030/runs/E5')

    args = parser.parse_args()
    if args.cmd == 'init-kit':
        init_kit(args.out)
        print(f'Initialized E5 kit in {args.out}')
    elif args.cmd == 'validate':
        print(json.dumps(validate_e5(args.out), indent=2))
    elif args.cmd == 'run':
        n = run_e5(args.out, mode=args.mode, split=args.split, budget_tokens=args.budget)
        print(f'Completed {n} E5 calls')
    elif args.cmd == 'report':
        rep = report_e5(args.out)
        print(f'Wrote {len(rep)} E5 summary rows to {args.out}/E5_summary.csv')


if __name__ == '__main__':
    main()
