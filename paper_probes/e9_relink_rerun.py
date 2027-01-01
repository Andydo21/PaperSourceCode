"""E9 after the footnote-mark changes (2026-12-12 "*" on words, 2026-12-13 "1)"/"(1)"): rerun R0-R3 on the cached
live OCR blocks + GLiNER2 spans (E9_live_blocks_and_spans.jsonl, identical input) with the current linker code, score
against the audited gold (audit/E9_reference_gold_audited.jsonl) exactly as e9_audit.score, and diff the links
against the stored run. Embeddings: local BGE-M3 (CLS, L2-normalised, max_length 1024, as /rag/embed). R3 pair
verdicts come from the stored confirmer cache; a pair not in the cache is reported and, without --confirm, dropped.

  cd MultiModelAndExtract && . ../paper_journal/probes/e5t2_env.sh && \
  $PY -X utf8 ../paper_journal/probes/e9_relink_rerun.py [--confirm]
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django  # noqa: E402

django.setup()
import torch  # noqa: E402
from transformers import AutoModel, AutoTokenizer  # noqa: E402

from evaluation.exp_protocol import exact_mcnemar  # noqa: E402
from evaluation.runners.e9_reference_robustness import (  # noqa: E402
    run_r0_regex_exact, run_r1_gliner_exact, run_r2_current_linker, run_r3_confirmed_linker)
import e9_audit as A  # noqa: E402

E9 = A.E9
OUT = E9 / 'relink_20261213'
OUT.mkdir(exist_ok=True)
tok = AutoTokenizer.from_pretrained(os.environ['BGE_MODEL_PATH'])
net = AutoModel.from_pretrained(os.environ['BGE_MODEL_PATH']).eval()


@torch.inference_mode()
def embed(texts):
    out = []
    for i in range(0, len(texts), 8):
        b = tok(texts[i:i + 8], padding=True, truncation=True, max_length=1024, return_tensors='pt')
        out += torch.nn.functional.normalize(net(**b).last_hidden_state[:, 0], p=2, dim=1).float().tolist()
    return out


# verdicts of this rerun (incl. the 63 pairs confirmed live on 2026-12-13) when present, else the stored E9 cache
cache = json.loads(((OUT / 'E9_r3_confirm_cache.json') if (OUT / 'E9_r3_confirm_cache.json').exists() else (E9 / 'E9_r3_confirm_cache.json')).read_text(encoding='utf-8'))
missing = []
if '--confirm' in sys.argv:
    from evaluation.runners.e9_run_live_mmlb import _make_gemini_confirmer
    live = _make_gemini_confirmer(os.environ['GEMINI_API_KEY'], cache)


def confirm(src, tgt, link):
    key = f"{src.get('id')}->{tgt.get('id')}|{link.get('from_quote')}"
    if key in cache and cache[key].get('reason') != 'error':
        return bool(cache[key].get('refers'))
    missing.append(key)
    return live(src, tgt, link) if '--confirm' in sys.argv else False


_, _, old_preds = A.load()
preds, diff = {}, []
for line in (E9 / 'E9_live_blocks_and_spans.jsonl').open(encoding='utf-8'):
    d = json.loads(line)
    doc, blocks, spans = d['document_id'], d['blocks'], d['gliner_spans']
    for res in (run_r0_regex_exact(blocks), run_r1_gliner_exact(blocks, spans),
                run_r2_current_linker(blocks, spans, embed_fn=embed),
                run_r3_confirmed_linker(blocks, spans, embed_fn=embed, confirm_fn=confirm)):
        c = res['config_id']
        preds[(doc, c)] = res
        if (doc, c) in old_preds:
            key = lambda l: (l['from_id'], l['to_id'], l['from_quote'])
            a = {key(l) for l in old_preds[(doc, c)]['links']}; b = {key(l) for l in res['links']}
            for k in sorted(b - a): diff.append((doc, c, '+', k))
            for k in sorted(a - b): diff.append((doc, c, '-', k))
if '--confirm' in sys.argv:   # the stored E9 cache stays as it was; new verdicts go next to this run
    (OUT / 'E9_r3_confirm_cache.json').write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding='utf-8')
with (OUT / 'E9_link_predictions.jsonl').open('w', encoding='utf-8') as f:
    for (doc, c), r in sorted(preds.items()):
        f.write(json.dumps(dict(document_id=doc, **r), ensure_ascii=False) + '\n')

audited = [json.loads(l) for l in (A.OUT / 'E9_reference_gold_audited.jsonl').open(encoding='utf-8') if l.strip()]
docs = {d['document_id'] for d in audited}
golds, agg = A.scoped(audited, {k: v for k, v in preds.items() if k[0] in docs})
rows, ok = A.metrics(golds, agg)
A.write_csv(OUT / 'E9_metrics_audited.csv', rows)
old = {(r['config_id'], r['subset']): r for r in A.csv.DictReader((A.OUT / 'E9_metrics_audited.csv').open(encoding='utf-8'))}
print(f'link changes vs stored run ({len(diff)}):')
for x in diff: print('  ', *x)
print('confirm pairs not in cache:', len(missing), missing[:10])
print('subset config  det P/R/F1 (before)  link P/R/F1 (before)')
for r in rows:
    o = old[(r['config_id'], r['subset'])]
    print(f"{r['subset']:10} {r['config_id']}  {r['det_precision']:.3f}/{r['det_recall']:.3f}/{r['det_f1']:.3f} "
          f"({float(o['det_f1']):.3f})  {r['link_precision']:.3f}/{r['link_recall']:.3f}/{r['link_f1']:.3f} "
          f"(P {float(o['link_precision']):.3f} R {float(o['link_recall']):.3f} F1 {float(o['link_f1']):.3f})")
for a, b in (('R2', 'R0'), ('R2', 'R1'), ('R3', 'R0'), ('R3', 'R1')):
    mc = exact_mcnemar(ok[('all', a)], ok[('all', b)])
    print(f"{a} vs {b}: {mc['a_only']}/{mc['b_only']}, p = {mc['p_value']:.4f}")
