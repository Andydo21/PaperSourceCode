"""Summarise valid cold E9 runs: old cold run 1 (../E9_latency_raw.jsonl run 1) + full new cold runs (cold_runs/, cold_runs_b/)."""
import json, statistics as st, csv, sys
from collections import defaultdict
base = sys.argv[1]
def load(p): return [json.loads(l) for l in open(p, encoding='utf-8')]
old = [r for r in load(f'{base}/E9_latency_raw.jsonl') if r['run'] == 1]
runs = {'old_run1': old}
for d in ('cold_runs', 'cold_runs_b'):
    for r in load(f'{base}/{d}/E9_latency_raw.jsonl'): runs.setdefault(f'{d}_run{r["run"]}', []).append(r)
ndocs = len({r['document_id'] for r in old})
full = {k: v for k, v in runs.items() if len(v) == ndocs}
keys = ('r2_total_ms', 'embedding_ms', 'linker_internal_ms', 'api_ms', 'throttle_ms', 'llm_confirmation_ms', 'r3_total_end_to_end_ms',
        'uncertain_pairs', 'api_requests', 'confirm_errors', 'rate_limited', 'prompt_tokens', 'completion_tokens', 'r3_kept_uncertain')
rows = []
for k, v in full.items():
    rows.append({'run': k, **{x: round(sum(r[x] for r in v), 3) for x in keys}})
def p95(xs): xs = sorted(xs); return xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]
for stat, f in (('mean', st.mean), ('median', st.median), ('sd', st.pstdev)):
    rows.append({'run': stat, **{x: round(f([r[x] for r in rows[:len(full)]]), 3) for x in keys}})
with open(f'{base}/E9_cold_runs_summary.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=['run', *keys]); w.writeheader(); w.writerows(rows)
for r in rows: print(r['run'], r['r3_kept_uncertain'], r['api_requests'], r['api_ms'], r['r2_total_ms'], r['prompt_tokens'], r['completion_tokens'])
reqs = [q['ms'] for k, v in full.items() if k != 'old_run1' for r in v for q in r.get('request_log', []) if q['status'] == 200]
assert reqs, 'no per-request timings'
print('per-request (new full cold runs, HTTP 200): n', len(reqs), 'mean', round(st.mean(reqs)), 'median', round(st.median(reqs)), 'p95', round(p95(reqs)), 'max', round(max(reqs)))
print('full cold runs:', list(full), ' partial:', [k for k in runs if k not in full])
