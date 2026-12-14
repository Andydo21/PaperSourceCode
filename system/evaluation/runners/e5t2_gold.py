"""E5-T2 gold evidence mapping (PROTOCOL.md step 4) and retrieved envelopes, in the E5 file format.

For each draft in the review sheet: take the leaves on its page (subset PDFs mapped through page_map), pick the table
leaf that best matches the answer + table title, and for FN also the leaf that carries the footnote text. Retrieved
evidence = live retrieve_hybrid inside the same document, top 12, as in E5. The mapping is a proposal: reviewers
confirm it in E5T2_gold_mapping.csv before anything is frozen.

  python -m evaluation.runners.e5t2_gold
"""
import csv
import json
import re

from evaluation.runners import e5t2_ingest as ing  # Django setup (via e5_ingest_unseen)
from evaluation.runners.e5_build_and_run_dev import _leaf_to_evidence_item, _table_flags
from evaluation.runners.e5_unseen_tables import QUESTION_FIELDS
from extraction.models import LayoutExtractionRun  # noqa: E402
from extraction.services.contract_pipeline_service import retrieve_hybrid  # noqa: E402

OUT = ing.T2_DIR
TOK = re.compile(r'[A-Za-z]+|\d+(?:[.,]\d+)?')


def _tokens(s):
    return {t.lower().replace(',', '') for t in TOK.findall(s or '') if len(t) > 1 or t.isdigit()}


def _score(leaf, want):
    have = _tokens(leaf.get('text'))
    return len(want & have) / max(1, len(want))


def _locate(leaf, ans, want):
    """Where is the answer printed? An unresolved table has its text emptied by the pipeline, so its OCR is used to
    locate the region only; the evidence item still carries what the pipeline output."""
    src = dict(text=(leaf.get('text') or '') + '\n' + ((leaf.get('structure_metadata') or {}).get('table_original_text') or ''))
    return _score(src, ans), _score(src, want)


def main():
    log = json.loads(ing.LOG_JSON.read_text(encoding='utf-8'))
    by_file = {}
    for e in log.values():  # the page subset wins over a stopped full ingest
        if e.get('status') == 'COMPLETED' and (e.get('page_subset') or e['file'] not in by_file):
            by_file[e['file']] = e
    import openpyxl
    rows = list(openpyxl.load_workbook(OUT / 'E5T2_review_annotator_1.xlsx', read_only=True).active.iter_rows(values_only=True))
    h = rows[0]
    drafts = [dict(zip(h, r)) for r in rows[1:]]
    runs = {}
    q_rows, gold, diag = [], [], []
    prev_ret = {}
    if (OUT / 'E5T2_gold_evidence.jsonl').exists() and (OUT / 'E5T2_questions.csv').exists():
        qtext = {r['question_id']: r['question'] for r in csv.DictReader((OUT / 'E5T2_questions.csv').open(encoding='utf-8-sig'))}
        for g in map(json.loads, (OUT / 'E5T2_gold_evidence.jsonl').open(encoding='utf-8')):
            prev_ret[(g['question_id'], qtext.get(g['question_id']))] = g['retrieved_evidence']
    for i, d in enumerate(drafts, 1):
        e = by_file[d['file']]
        if e['run_id'] not in runs:
            run = LayoutExtractionRun.objects.select_related('version').get(id=e['run_id'])
            runs[e['run_id']] = (run, run.structure or {})
        run, tree = runs[e['run_id']]
        orig = int(d['page'])
        page = e['original_pages'].index(orig) + 1 if e.get('page_subset') else orig
        leaves = tree.get('leaves') or []
        on_page = [l for l in leaves if l.get('page_number') == page]
        ans = _tokens(d['answer'])
        want = ans | _tokens(d['table_title'])
        fn_want = _tokens(d.get('condition')) | ans if d['stratum'] == 'FN' else set()
        value = (ans - _tokens(d.get('condition'))) or ans  # FN: locate the cell by its value, not by the footnote words
        is_table = lambda l: l.get('layout_type') == 'table' or bool((l.get('structure_metadata') or {}).get('table_structure_status'))
        best = max(on_page, key=lambda l: (_locate(l, value, want)[0], is_table(l), _locate(l, value, want)[1]), default=None)
        picked = [best] if best else []
        fn_leaf = None
        if fn_want:
            others = [l for l in on_page if l is not best and not is_table(l)]
            fn_leaf = max(others, key=lambda l: _score(l, fn_want), default=None)
            if fn_leaf and _score(fn_leaf, fn_want) >= 0.3:
                picked.append(fn_leaf)
            else:
                fn_leaf = None
        qid = f'E5T2_{i:03d}'
        items = [_leaf_to_evidence_item(l, run, e['document_id']) for l in picked]
        ret_note = ''
        if (qid, d['question']) in prev_ret:  # retrieval does not depend on the gold choice; reuse the earlier live run
            ret_items = prev_ret[(qid, d['question'])]
        else:
            try:
                ret, _ = retrieve_hybrid(d['question'], tree, run.version)
                ret_items = [_leaf_to_evidence_item(l, run, e['document_id']) for l in ret[:12]]
            except Exception as exc:  # keep E5's behaviour, but record it
                ret_items, ret_note = list(items), f'retrieve_hybrid failed: {type(exc).__name__}'
        merged, mlh, fn = _table_flags(best, leaves) if best else (False, False, False)
        q_rows.append(dict(
            question_id=qid, document_id=e['document_id'], split='test', question=d['question'],
            reference_answer=d['answer'], subject=d['table_title'] or '', attribute=d['structure_needed'] or '',
            value=d['answer'], unit=d['unit'] or '', condition=d['condition'] or 'none',
            source_region=';'.join(l['chunk_id'] for l in picked),
            has_merged_cells=str(d['stratum'] == 'MC').lower(), has_multi_level_headers=str(d['stratum'] == 'MLH').lower(),
            has_footnotes=str(d['stratum'] == 'FN').lower(), annotator_1_verified='false', annotator_2_verified='false',
            adjudication_status='pending_2human_review', notes=f'{d["draft_id"]}; stratum={d["stratum"]}; gold mapped automatically'))
        gold.append(dict(question_id=qid, document_id=e['document_id'], split='test',
                         graph_snapshot=((tree.get('graph_index') or {}).get('fingerprint') or '')[:12],
                         required_evidence_ids=[x['evidence_id'] for x in items], gold_evidence=items, retrieved_evidence=ret_items))
        diag.append(dict(
            question_id=qid, draft_id=d['draft_id'], stratum=d['stratum'], document_id=e['document_id'], original_page=orig,
            ingest_page=page, gold_table_leaf=best['chunk_id'] if best else '', gold_table_bbox=best.get('bbox') if best else '',
            gold_footnote_leaf=fn_leaf['chunk_id'] if fn_leaf else '',
            match_score=round(_score(best, want), 2) if best else 0,
            answer_tokens_in_gold=round(_score(best, ans), 2) if best else 0,  # what the formats will actually see
            answer_tokens_at_region=round(_locate(best, ans, want)[0], 2) if best else 0,
            gold_table_status=(best.get('structure_metadata') or {}).get('table_structure_status', '') if best else '',
            gold_is_cell_grid=bool(best and (best.get('structure_metadata') or {}).get('table_cells')),
            pipeline_merged=merged, pipeline_multi_header=mlh,
            gold_in_retrieved=bool(items) and items[0]['evidence_id'] in {x['evidence_id'] for x in ret_items},
            retrieval_note=ret_note, reviewer_gold_ok='', reviewer_note=''))
        print(qid, d['draft_id'], e['document_id'], page, diag[-1]['match_score'], diag[-1]['gold_in_retrieved'], ret_note, flush=True)
    with (OUT / 'E5T2_questions.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=QUESTION_FIELDS); w.writeheader(); w.writerows(q_rows)
    with (OUT / 'E5T2_gold_evidence.jsonl').open('w', encoding='utf-8') as f:
        for g in gold:
            f.write(json.dumps(g, ensure_ascii=False) + '\n')
    with (OUT / 'E5T2_gold_mapping.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(diag[0])); w.writeheader(); w.writerows(diag)
    weak = [x for x in diag if x['answer_tokens_in_gold'] < 0.5]
    print(f'{len(diag)} mapped; {len(weak)} with <50% answer tokens in the gold leaf (check first); '
          f'gold in retrieved top-12: {sum(x["gold_in_retrieved"] for x in diag)}/{len(diag)}', flush=True)


if __name__ == '__main__':
    main()
