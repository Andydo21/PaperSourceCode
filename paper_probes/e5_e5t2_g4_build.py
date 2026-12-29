"""G4 evidence selection on E5 test and E5T2 (plan: runs/G4_E5_E5T2_20261227/PLAN.md). No LLM call.

  cd MultiModelAndExtract && . ../Ngoai_Do_An/paper_journal/probes/e5t2_env.sh && $PY -X utf8 ../Ngoai_Do_An/paper_journal/probes/e5_e5t2_g4_build.py
"""
import json
import statistics as st
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path.cwd()))
from evaluation.runners import e5_run_test_qwen as base  # noqa: F401  (Django setup)
from evaluation.exp_protocol import EVAL_DIR
from evaluation.runners.e6_adaptive_graph import AdaptiveGraphIndex, expand_e6
from evaluation.runners.pilot_freeze import evidence, export_graphs
from extraction.services.contract_pipeline_service import evidence_window
from evaluation.runners.r3_g4_end_to_end import evidence_tokens, n_tokens

OUT = EVAL_DIR/'runs'/'G4_E5_E5T2_20261227'
SETS = {'E5': EVAL_DIR/'runs'/'E5'/'E5_gold_evidence_ocrfix_20261213.jsonl',
        'E5T2': EVAL_DIR/'runs'/'E5T2'/'frozen_20261213'/'E5_gold_evidence.jsonl'}
RERANKER = next(Path('../Contract_DL/runtime/hf_cache/hub').glob('models--BAAI--bge-reranker-v2-m3/snapshots/*/config.json')).parent


def load_reranker():
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(RERANKER)
    model = AutoModelForSequenceClassification.from_pretrained(RERANKER, torch_dtype=torch.float16).cuda().eval()

    def score(query, texts):
        out = []
        for i in range(0, len(texts), 8):
            x = tok([[query, t] for t in texts[i:i+8]], padding=True, truncation=True, max_length=1024, return_tensors='pt').to('cuda')
            with torch.no_grad():
                out += model(**x).logits.view(-1).float().tolist()
        return out
    return score


rerank = load_reranker()
rows = []
import csv
for name, path in SETS.items():
    qfile = path.parent/'E5_questions.csv'
    text = {r['question_id']: r['question'] for r in csv.DictReader(qfile.open(encoding='utf-8-sig')) if r['split'] == 'test'}
    recs = [r for r in map(json.loads, path.open(encoding='utf-8')) if r['question_id'] in text]
    versions = {i['production_source']['version_id'] for r in recs for i in r['retrieved_evidence']}
    raw = export_graphs(versions)
    print(name, len(recs), 'questions; edge types', Counter(e['type'] for g in raw for e in g['edges']).most_common(), flush=True)
    graphs = {g['version_id']: AdaptiveGraphIndex(g) for g in raw}
    # live leaves carry 'contract-version-N'; the frozen records carry the datasheet id, and G4 compares the two
    doc = {i['production_source']['version_id']: i['document_id'] for r in recs for i in r['retrieved_evidence']}
    nodes = {n['evidence_id']: dict(n, document_id=doc[g['version_id']], production_source=dict(n['production_source'], document_id=doc[g['version_id']]))
             for g in raw for c in g['leaves'] for n in [evidence(g['version_id'], c)]}
    check = []
    for r in recs:
        qid, question, items = r['question_id'], text[r['question_id']], r['retrieved_evidence']
        nodes.update({i['evidence_id']: i for i in items})   # frozen records win over the live store
        pool = [i for i in items if i['production_source']['expansion_reason'] == 'query_match']
        seeds = [i['evidence_id'] for i in pool]
        ranked = [dict(evidence_id=i['evidence_id'], rank=k, neural_logit=i['production_source'].get('neural_logit'))
                  for k, i in enumerate(sorted(pool, key=lambda i: -(i['production_source'].get('neural_logit') or -99)), 1)]
        if len(check) < 40:
            check += [(a, b['production_source'].get('neural_logit')) for a, b in zip(rerank(question, [evidence_window(question, ' > '.join(i['breadcrumb'])+'\n'+i['text']+'\n'+i['production_source'].get('visual_retrieval_text', ''), 2200) for i in pool]), pool)]
        budget = evidence_tokens(question, items)
        chosen, trace = expand_e6(SimpleNamespace(nodes=nodes), graphs, seeds, 'G4', question, ranked, g4_config=dict(budget_tokens=budget),
                                  token_counter=lambda chat: n_tokens('\n\n'.join(m['content'] for m in chat[1:])), reranker_fn=rerank)
        need = set(r['required_evidence_ids'])
        rec = lambda ids: len(need & set(ids))/len(need)
        d_ids = [i['evidence_id'] for i in items]
        rows.append(dict(set=name, question_id=qid, seeds=len(seeds), D_ids=d_ids, G_ids=chosen, multi=len(need) > 1,
                         recall_seeds=rec(seeds), recall_D=rec(d_ids), recall_G=rec(chosen), tokens_D=budget,
                         tokens_seeds=evidence_tokens(question, pool), tokens_G=evidence_tokens(question, [nodes[i] for i in chosen]),
                         admitted=Counter(t['edge'] for t in trace if t['accepted']), rejected=Counter(t['reason'] for t in trace if not t['accepted']),
                         G_items=[nodes[i] for i in chosen]))
    print(name, 'reranker check (production passage), median', round(st.median(abs(a-b) for a, b in check if b is not None), 3), 'mean |live - stored logit|', round(st.mean(abs(a-b) for a, b in check if b is not None), 3), flush=True)
OUT.mkdir(exist_ok=True)
with (OUT/'evidence.jsonl').open('w', encoding='utf-8') as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False, default=str)+'\n')
for name in SETS:
    s = [r for r in rows if r['set'] == name]
    for sub, t in (('all', s), ('multi-region', [r for r in s if r['multi']])):
        if not t:
            continue
        m = lambda k: round(st.mean(r[k] for r in t), 3)
        print(name, sub, len(t), {k: m(k) for k in ('recall_seeds', 'recall_D', 'recall_G', 'tokens_seeds', 'tokens_D', 'tokens_G')},
              'regions D/G', round(st.mean(len(r['D_ids']) for r in t), 2), round(st.mean(len(r['G_ids']) for r in t), 2),
              'recall G>D', sum(r['recall_G'] > r['recall_D'] for r in t), 'D>G', sum(r['recall_D'] > r['recall_G'] for r in t))
    print(name, 'admitted', sum((r['admitted'] for r in s), Counter()), 'rejected', sum((r['rejected'] for r in s), Counter()))
    assert not any(r['rejected'].get('snapshot_boundary') for r in s), 'document ids do not match'
