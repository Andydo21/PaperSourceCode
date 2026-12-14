"""Probe: does asking the reranker in the documents' language help?
Qwen translates each question into its gold documents' language (fastText, document-level majority); the reranker then
scores the required evidence and the other retrieved seeds with the original and the translated question.
Run from MultiModelAndExtract with Contract_DL/runtime/windows-env python: lang_probe.py <reranker snapshot dir>"""
import importlib.util
import json
import os
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

import requests
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

spec = importlib.util.spec_from_file_location('language_service', 'extraction/services/language_service.py')
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)

F = Path('research_evaluation_20261030/frozen_20261030')
OUT = Path(__file__).resolve().parent/'questions_translated.json'
NAMES = dict(en='English', vi='Vietnamese', it='Italian', fr='French', de='German', ja='Japanese', zh='Chinese')
env = dict(line.split('=', 1) for line in Path('.env').read_text(encoding='utf-8').splitlines() if '=' in line and not line.startswith('#'))
BASE = env['VLLM_BASE_URL'].strip()

Q = [json.loads(l) for l in (F/'gold_questions.jsonl').open(encoding='utf-8')]
E = {json.loads(l)['evidence_id']: json.loads(l) for l in (F/'evidence.jsonl').open(encoding='utf-8')}
R = json.loads((F/'retrieval.json').read_text(encoding='utf-8'))['questions']

doc_lang = defaultdict(Counter)
for e in E.values():
    lang = L.language(e['text'])
    if lang:
        doc_lang[e['document_id']][lang] += len(e['text'])
doc_lang = {d: c.most_common(1)[0][0] for d, c in doc_lang.items()}


def translate(question, target):
    body = dict(model='Qwen/Qwen2.5-VL-7B-Instruct-AWQ', temperature=0, max_tokens=200, messages=[
        dict(role='system', content=f'Translate the user question into {NAMES.get(target, target)} for searching technical '
             'documents. Keep product names, model codes, numbers and units exactly. Output only the translation.'),
        dict(role='user', content=question)])
    r = requests.post(BASE+'/chat/completions', json=body, headers={'ngrok-skip-browser-warning': 'true'}, timeout=120)
    r.raise_for_status()
    return r.json()['choices'][0]['message']['content'].strip()


cache = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
for q in Q:
    langs = Counter(doc_lang.get(E[g]['document_id']) for g in q['gold_evidence_ids'])
    target = langs.most_common(1)[0][0] or 'en'
    if q['question_id'] not in cache:
        cache[q['question_id']] = dict(source=L.language(q['question']), target=target,
                                       text=q['question'] if target == L.language(q['question']) else translate(q['question'], target))
        OUT.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding='utf-8')
print('translations:', Counter((v['source'], v['target']) for v in cache.values()))

tok = AutoTokenizer.from_pretrained(sys.argv[1])
model = AutoModelForSequenceClassification.from_pretrained(sys.argv[1], torch_dtype=torch.float16).cuda().eval()


def score(query, node):
    text = ' > '.join(node.get('breadcrumb', [])) + '\n' + node['text']
    with torch.inference_mode():
        batch = tok([[query, text]], truncation=True, max_length=1024, return_tensors='pt').to('cuda')
        return float(model(**batch).logits[0, 0])


pos = defaultdict(list)
neg = defaultdict(list)
order = defaultdict(list)
for q in Q:
    req = set(q['required_evidence_ids'])
    others = [x['evidence_id'] for x in R[q['question_id']]['ranked'][:10] if x['evidence_id'] not in req and x['evidence_id'] in E]
    for name, query in (('vi', q['question']), ('translated', cache[q['question_id']]['text'])):
        p = [score(query, E[i]) for i in req]
        n = [score(query, E[i]) for i in others]
        pos[name] += p
        neg[name] += n
        # Share of (required, other) pairs ordered correctly within the same question.
        order[name] += [a > b for a in p for b in n]
for name in ('vi', 'translated'):
    print(f"{name:10s} required: median {st.median(pos[name]):+.2f}, >=0 {sum(s >= 0 for s in pos[name])/len(pos[name]):.2f} | "
          f"other seeds: median {st.median(neg[name]):+.2f}, >=0 {sum(s >= 0 for s in neg[name])/len(neg[name]):.2f} | "
          f"required ranked above other: {sum(order[name])/len(order[name]):.3f}")
for qid in ('P007', 'P021', 'P029', 'P039'):
    print(qid, cache[qid]['text'])
