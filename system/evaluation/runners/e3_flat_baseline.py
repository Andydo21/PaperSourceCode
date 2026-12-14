"""E3: the full system against a conventional hybrid pipeline over flat text chunks, same generator, same evidence
token budget per question, on the 50 frozen pilot questions.

  F  full system: the sources the production main flow sent to the generator (query plan, BM25 + BGE-M3 + ColPali,
     RRF, re-ranking, seed selection, graph expansion), serialized as Hierarchical Evidence Pods (E1 format E).
  B  flat-chunk baseline: the same extracted text of the 21 pilot versions joined in reading order, and the text layer
     of the 180 arXiv distractors, cut into fixed chunks of CHUNK_TOKENS with CHUNK_OVERLAP; no heading, table grid or
     graph. BM25 and BGE-M3 over the chunks, RRF (k=60), the same re-ranker, the question as the query; chunks are added
     in re-ranked order while the evidence stays within F's evidence tokens for that question (E1 format A).
Both arms use the E1 system prompt, the JSON schema restricting citations to the supplied IDs, temperature 0.

  python -m evaluation.runners.e3_flat_baseline build      # corpus, index, both arms' evidence (needs the runtime)
  python -m evaluation.runners.e3_flat_baseline generate   # needs VLLM_BASE_URL serving Qwen2.5-VL-7B-Instruct-AWQ
  python -m evaluation.runners.e3_flat_baseline score      # deterministic metrics; grading sheet for answer labels

Run from the repository root with the runtime (RAG_INFERENCE_URL, default http://localhost:8010) for BGE-M3 embeddings,
the re-ranker and the generator's tokenizer.
"""
import argparse
import concurrent.futures as cf
import csv
import json
import math
import os
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import requests

from ..ablation_adapters import messages
from .pilot_run import CONFIG, Frozen, answer_schema, count_tokens, generate, key_values, normalize

ROOT = Path(__file__).resolve().parents[2]
EVAL = ROOT/'research_evaluation_20261030'
FROZEN = EVAL/'frozen_20261030'
OUT = EVAL/'runs'/'E3'
RUNTIME = os.getenv('RAG_INFERENCE_URL', 'http://localhost:8010').rstrip('/')
TOKENIZER_JSON = os.getenv('QWEN_TOKENIZER_JSON', str(ROOT.parent/'Contract_DL'/'runtime'/'models'/'qwen-tokenizer'/'tokenizer.json'))
CHUNK_TOKENS, CHUNK_OVERLAP = 256, 32          # a common fixed-size setting (about 1,000 characters, 1/8 overlap)
FIRST_STAGE, RERANK_POOL, RRF_K = 100, 50, 60
COVER = .9                                      # share of a gold region's characters a chunk must hold to contain it
_tokenizer = []


def tokenizer():
    if not _tokenizer:
        from tokenizers import Tokenizer
        _tokenizer.append(Tokenizer.from_file(TOKENIZER_JSON))
    return _tokenizer[0]


def n_tokens(text):
    try:
        return len(tokenizer().encode(text, add_special_tokens=False).ids)
    except (ImportError, OSError):
        return count_tokens([dict(role='user', content=text)])


def jsonl(path):
    return [json.loads(line) for line in Path(path).open(encoding='utf-8') if line.strip()]


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8') as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False)+'\n')


# ---------------------------------------------------------------- corpus and flat chunks
def documents():
    """(version, name, text, leaf spans) per indexed document; spans map characters back to extracted regions."""
    index = list(csv.DictReader((EVAL/'documents'/'DOCUMENT_INDEX.csv').open(encoding='utf-8-sig')))
    leaves = defaultdict(list)
    for leaf in jsonl(FROZEN/'graph_leaves.jsonl'):
        leaves[leaf['version']].append(leaf)
    out = []
    for row in index:
        version = int(row['version_id'])
        if row['role'] == 'distractor':
            import fitz
            with fitz.open(EVAL/'documents'/row['file']) as pdf:
                text = '\n'.join(page.get_text() for page in pdf)
            out.append(dict(version=version, name=row['title'], text=' '.join(text.split()), spans=[]))
            continue
        ordered = sorted(leaves[version], key=lambda l: l['production_source'].get('reading_document_position') or 0)
        parts, spans, at = [], [], 0
        for leaf in ordered:
            text = ' '.join((leaf.get('text') or '').split())
            if not text:
                continue
            spans.append((at, at+len(text), leaf['evidence_id']))
            parts.append(text)
            at += len(text)+1
        out.append(dict(version=version, name=row['title'], text=' '.join(parts), spans=spans))
    return out


def chunk(document):
    """Fixed windows of CHUNK_TOKENS tokens with CHUNK_OVERLAP, cut on token offsets of the joined text."""
    encoding = tokenizer().encode(document['text'], add_special_tokens=False)
    offsets, chunks, step = encoding.offsets, [], CHUNK_TOKENS-CHUNK_OVERLAP
    for start in range(0, max(1, len(offsets)), step):
        window = offsets[start:start+CHUNK_TOKENS]
        if not window:
            break
        a, b = window[0][0], window[-1][1]
        held = [eid for s, e, eid in document['spans'] if s >= a and (min(e, b)-s) >= COVER*(e-s)]
        partly = [eid for s, e, eid in document['spans'] if min(e, b) > max(s, a)]
        # Character spans of the regions this chunk overlaps, so coverage can be summed over several chunks.
        spans = {eid: [max(s, a)-s, min(e, b)-s, e-s] for s, e, eid in document['spans'] if min(e, b) > max(s, a)}
        chunks.append(dict(id=f"flat:v{document['version']}:c{len(chunks)}", version=document['version'],
                           name=document['name'], text=document['text'][a:b], holds=held, touches=partly,
                           region_spans=spans))
        if start+CHUNK_TOKENS >= len(offsets):
            break
    return chunks


# ---------------------------------------------------------------- retrieval over the chunks
WORD = re.compile(r'\w+', re.UNICODE)


class BM25:
    def __init__(self, texts, k1=1.2, b=.75):
        self.docs = [Counter(WORD.findall(t.lower())) for t in texts]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg = statistics.mean(self.lengths)
        df = Counter(term for d in self.docs for term in d)
        n = len(self.docs)
        self.idf = {t: math.log(1+(n-f+.5)/(f+.5)) for t, f in df.items()}
        self.k1, self.b = k1, b

    def search(self, query, k):
        terms = WORD.findall(query.lower())
        scores = []
        for i, doc in enumerate(self.docs):
            s = 0.
            for t in terms:
                f = doc.get(t)
                if f:
                    s += self.idf[t]*f*(self.k1+1)/(f+self.k1*(1-self.b+self.b*self.lengths[i]/self.avg))
            if s:
                scores.append((s, i))
        return [i for _, i in sorted(scores, reverse=True)[:k]]


def embed(texts, purpose):
    vectors = []
    for start in range(0, len(texts), 32):
        response = requests.post(RUNTIME+'/rag/embed', json=dict(texts=texts[start:start+32], purpose=purpose), timeout=600)
        response.raise_for_status()
        vectors.extend(response.json()['embeddings'])
    return vectors


def rerank(query, passages):
    """Cross-encoder scores, in batches of 30 (the runtime's limit per request)."""
    scores = []
    for start in range(0, len(passages), 30):
        response = requests.post(RUNTIME+'/rag/rerank', json=dict(query=query, passages=passages[start:start+30]), timeout=600)
        response.raise_for_status()
        scores.extend(response.json()['scores'])
    return scores


# ---------------------------------------------------------------- arms
def full_system_evidence(frozen):
    """Per question, the main flow's sources (last run per question, as graded in the paper) as E1 evidence items."""
    by_key = {(str(n['version']), n['production_source']['chunk_id']): n
              for n in jsonl(FROZEN/'graph_leaves.jsonl')}
    last = {}
    for row in jsonl(EVAL/'mainflow_20261030'/'answers_images_off.jsonl'):
        last[row['question_id']] = row
    out = {}
    for qid, row in last.items():
        items = []
        for source in row['sources']:
            node = by_key.get((str(source['version_id']), source['chunk_id']))
            if node is None:   # a distractor region missing from the frozen export: its text as logged
                node = dict(evidence_id=f"a3:v{source['version_id']}:{source['chunk_id']}", text=source['text'],
                            breadcrumb=[f"version {source['version_id']}"], document_id=f"contract-version-{source['version_id']}",
                            version=int(source['version_id']), page=None, region=None, scope=None, links=[], table=None)
            items.append(node)
        out[qid] = items
    return out


def build(args):
    import numpy as np
    frozen = Frozen(FROZEN)
    OUT.mkdir(parents=True, exist_ok=True)
    docs = documents()
    chunks = [c for d in docs for c in chunk(d)]
    write_jsonl(OUT/'chunks.jsonl', chunks)
    print('documents', len(docs), 'chunks', len(chunks))
    cache = OUT/'chunk_vectors.npy'
    if cache.exists() and np.load(cache).shape[0] == len(chunks):
        vectors = np.load(cache)
    else:
        vectors = np.asarray(embed([c['text'] for c in chunks], 'document'), dtype='float32')
        np.save(cache, vectors)
    bm25 = BM25([c['text'] for c in chunks])
    full = full_system_evidence(frozen)
    rows = []
    for q in frozen.questions:
        qid, question = q['question_id'], q['question']
        f_items = full[qid]
        f_text = '\n\n'.join(m['content'] for m in messages(question, f_items, 'E')[1:])
        budget = n_tokens(f_text)
        lexical = bm25.search(question, FIRST_STAGE)
        query = np.asarray(embed([question], 'query')[0], dtype='float32')
        dense = list(np.argsort(-(vectors @ query))[:FIRST_STAGE])
        fused = defaultdict(float)
        for ranking in (lexical, dense):
            for rank, i in enumerate(ranking, 1):
                fused[int(i)] += 1/(RRF_K+rank)
        pool = [i for i, _ in sorted(fused.items(), key=lambda x: -x[1])[:RERANK_POOL]]
        scores = rerank(question, [chunks[i]['text'] for i in pool])
        ranked = [i for _, i in sorted(zip(scores, pool), key=lambda x: -x[0])]
        chosen = []
        for i in ranked:
            trial = chosen+[i]
            items = [dict(evidence_id=chunks[j]['id'], text=chunks[j]['text']) for j in trial]
            if n_tokens('\n\n'.join(m['content'] for m in messages(question, items, 'A')[1:])) > budget:
                break
            chosen = trial
        rows.append(dict(question_id=qid, budget_tokens=budget,
                         full=dict(evidence_ids=[n['evidence_id'] for n in f_items]),
                         baseline=dict(chunk_ids=[chunks[i]['id'] for i in chosen], ranked=[chunks[i]['id'] for i in ranked],
                                       lexical_hits=len(lexical))))
        print(qid, 'budget', budget, 'F sources', len(f_items), 'B chunks', len(chosen))
    write_jsonl(OUT/'evidence.jsonl', rows)
    (OUT/'manifest.json').write_text(json.dumps(dict(
        chunk_tokens=CHUNK_TOKENS, chunk_overlap=CHUNK_OVERLAP, first_stage=FIRST_STAGE, rerank_pool=RERANK_POOL,
        rrf_k=RRF_K, cover=COVER, tokenizer=TOKENIZER_JSON, runtime=RUNTIME, generator=CONFIG['generator']['model'],
        documents=len(docs), chunks=len(chunks)), indent=1), encoding='utf-8')


# ---------------------------------------------------------------- generation
def arm_items(frozen, row, arm, chunks_by_id, full):
    if arm == 'F':
        return full[row['question_id']], 'E'
    return [dict(evidence_id=c, text=chunks_by_id[c]['text']) for c in row['baseline']['chunk_ids']], 'A'


def run_generation(args):
    from .common import Gateway
    frozen = Frozen(FROZEN)
    questions = {q['question_id']: q for q in frozen.questions}
    chunks_by_id = {c['id']: c for c in jsonl(OUT/'chunks.jsonl')}
    full = full_system_evidence(frozen)
    rows = jsonl(OUT/'evidence.jsonl')
    gateway = Gateway(CONFIG['generator'])
    gateway.health()
    done_path = OUT/'answers.jsonl'
    done = {(r['question_id'], r['arm']) for r in jsonl(done_path) if r.get('status') == 'completed_pending_review'} \
        if done_path.exists() else set()
    work = []
    for row in rows:
        for arm in ('F', 'B'):
            if (row['question_id'], arm) in done:
                continue
            items, variant = arm_items(frozen, row, arm, chunks_by_id, full)
            chat = messages(questions[row['question_id']]['question'], items, variant)
            ids = [i['evidence_id'] for i in items]
            out = dict(experiment='E3', question_id=row['question_id'], arm=arm, variant=variant, prompt=chat,
                       evidence_ids=ids, selected_evidence_ids=ids, budget_tokens=row['budget_tokens'],
                       evidence_tokens=n_tokens('\n\n'.join(m['content'] for m in chat[1:])),
                       preflight_input_tokens=count_tokens(chat))
            work.append((chat, ids, out))
    print('to generate', len(work))
    with cf.ThreadPoolExecutor(args.workers) as pool, done_path.open('a', encoding='utf-8') as handle:
        for result in pool.map(lambda w: generate(gateway, w[0], w[1], 0, w[2]), work):
            result.pop('prompt', None)
            result.get('request', {}).pop('messages', None)
            handle.write(json.dumps(result, ensure_ascii=False)+'\n')
            handle.flush()
            print(result['question_id'], result['arm'], result['status'])


# ---------------------------------------------------------------- scoring
def score(args):
    frozen = Frozen(FROZEN)
    questions = {q['question_id']: q for q in frozen.questions}
    chunks_by_id = {c['id']: c for c in jsonl(OUT/'chunks.jsonl')}
    evidence = {r['question_id']: r for r in jsonl(OUT/'evidence.jsonl')}
    answers = {}   # empty until the generate step has run: evidence metrics need no generator
    for r in (jsonl(OUT/'answers.jsonl') if (OUT/'answers.jsonl').exists() else []):
        if r.get('status') == 'completed_pending_review':
            answers[(r['question_id'], r['arm'])] = r

    def gold(q):
        return set(frozen.as_gold(q['gold_evidence_ids']))

    def regions(arm, ids):
        """Gold-comparable region IDs a set of evidence IDs delivers. A region reaches the generator through chunks
        when the chunks together hold at least COVER of its characters: a long table cut into several chunks counts
        once all its pieces were sent."""
        if arm == 'F':
            return set(frozen.as_gold(ids))
        covered = defaultdict(list)
        lengths = {}
        for c in dict.fromkeys(ids):
            for eid, (s, e, total) in chunks_by_id[c]['region_spans'].items():
                covered[eid].append((s, e))
                lengths[eid] = total
        held = []
        for eid, parts in covered.items():
            parts.sort()
            total, end = 0, 0
            for s, e in parts:
                total += max(0, e-max(s, end))
                end = max(end, e)
            if total >= COVER*lengths[eid]:
                held.append(eid)
        return set(frozen.as_gold(held))

    def touched(ids):
        """Regions a cited chunk overlaps at all: the citation points at part of the region."""
        return set(frozen.as_gold([eid for c in ids for eid in chunks_by_id[c]['region_spans']]))

    per_q = []
    for qid, q in questions.items():
        g = gold(q)
        for arm in ('F', 'B'):
            ids = evidence[qid]['full']['evidence_ids'] if arm == 'F' else evidence[qid]['baseline']['chunk_ids']
            sent = regions(arm, ids)
            row = dict(question_id=qid, arm=arm, categories='|'.join(q['categories']), gold=len(g),
                       required_evidence_recall=len(g & sent)/len(g), budget_tokens=evidence[qid]['budget_tokens'])
            a = answers.get((qid, arm))
            if a:
                parsed = a.get('parsed_output') or {}
                cited = [i for c in parsed.get('claims', []) for i in c.get('evidence_ids', [])]
                # A chunk citation counts for a region it overlaps; a region citation for that region.
                cited_regions = regions(arm, cited) if arm == 'F' else touched(cited)
                expected = [k for t in q['ground_truth_tuples'] for k in key_values(t.get('value'))]
                text = normalize(parsed.get('answer', '')+' '+' '.join(json.dumps(c, ensure_ascii=False) for c in parsed.get('claims', [])))
                hits = [k for k in expected if normalize(k) in text]
                cited_gold = [c for c in dict.fromkeys(cited) if (regions(arm, [c]) if arm == 'F' else touched([c])) & g]
                row.update(answer=parsed.get('answer', ''), claims=len(parsed.get('claims', [])),
                           citation_precision=len(cited_gold)/len(set(cited)) if cited else 0.,
                           citation_recall=len(g & cited_regions)/len(g),
                           key_value_recall=len(hits)/len(expected) if expected else None,
                           prompt_tokens=a.get('input_tokens'), output_tokens=a.get('output_tokens'),
                           generation_s=round(a.get('generation_http_ms', 0)/1000, 1))
            per_q.append(row)
    write_csv(OUT/'E3_per_question.csv', per_q)
    summary = []
    for arm in ('F', 'B'):
        rows = [r for r in per_q if r['arm'] == arm]
        out = dict(arm=arm, questions=len(rows))
        for key in ('required_evidence_recall', 'citation_precision', 'citation_recall', 'key_value_recall',
                    'budget_tokens', 'prompt_tokens', 'generation_s'):
            values = [r[key] for r in rows if r.get(key) is not None]
            out[key] = round(statistics.mean(values), 3) if values else None
            out[key+'_n'] = len(values)
        summary.append(out)
    write_csv(OUT/'E3_summary.csv', summary)
    for row in summary:
        print(row)
    # Answer labels follow the rubric of Sect. 4.1: one reading pass, then review by the first author.
    sheet = [dict(question_id=r['question_id'], arm=r['arm'], question=questions[r['question_id']]['question'],
                  reference_answer=questions[r['question_id']]['reference_answer'], answer=r.get('answer', ''),
                  label='', leaked_claims='', unsupported_claims='', note='') for r in per_q]
    write_csv(OUT/'E3_grading_sheet.csv', sheet)


def write_csv(path, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, keys)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('step', choices=('build', 'generate', 'score'))
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    dict(build=build, generate=run_generation, score=score)[args.step](args)


if __name__ == '__main__':
    main()
