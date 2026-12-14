"""R3 human grading page: every distinct (question, answer) of arms F, B and G in one blind, shuffled HTML page.

The arm and the LLM grade are hidden; evidence ids are replaced by S1, S2, ... so their shape does not reveal the arm.
The page is the E7 page (autosave in the browser, "Xuất CSV"). The key (blind_id -> arms) stays in R3_blind_key.json.

  python -X utf8 -m evaluation.runners.r3_review_page        -> runs/R3/human/{R3_review_page.html, R3_annotator_sheet.csv, R3_blind_key.json}
"""
import csv
import json
import random

from .e3_flat_baseline import FROZEN, jsonl
from .e7_human_eval import _format_evidence, _load_evidence_lookup, _neutral_ids
from .e7_review_page import PAGE
from .pilot_run import Frozen
from .r3_g4_end_to_end import ARMS, OUT, answer_text, answers

COLS = ['blind_id', 'question_id', 'stratum', 'question', 'reference_answer', 'source_evidence_excerpt',
        'candidate_answer', 'citations', 'label', 'leaked_claims', 'missing_info_items', 'unsupported_citations',
        'cited_claims_total', 'note']


def main():
    fz = Frozen(FROZEN)
    questions = {q['question_id']: q for q in fz.questions}
    lookup = _load_evidence_lookup(FROZEN)
    by_answer = {}
    for (qid, arm), row in sorted(answers().items()):
        text = answer_text(row)
        if not text or arm not in ARMS:
            continue
        cited = list(dict.fromkeys(i for c in (row.get('parsed_output') or {}).get('claims', []) for i in c.get('evidence_ids', [])))
        item = by_answer.setdefault((qid, text), dict(arms=[], cited=cited))
        item['arms'].append(arm)
    keys = sorted(by_answer)
    random.Random(20261206).shuffle(keys)
    rows, key = [], {}
    for n, (qid, text) in enumerate(keys, 1):
        q, item = questions[qid], by_answer[(qid, text)]
        bid = f'R3_{n:03d}'
        key[bid] = dict(question_id=qid, arms=item['arms'])
        ev = list(dict.fromkeys(list(q['gold_evidence_ids']) + item['cited']))
        rows.append(_neutral_ids(dict(
            blind_id=bid, question_id=qid, stratum='', question=q['question'], reference_answer=q['reference_answer'],
            source_evidence_excerpt=_format_evidence(ev, lookup), candidate_answer=text, citations=', '.join(item['cited']),
            label='', leaked_claims='', missing_info_items='', unsupported_citations='', cited_claims_total='', note='')))
    out = OUT/'human'
    out.mkdir(parents=True, exist_ok=True)
    with (out/'R3_annotator_sheet.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    (out/'R3_blind_key.json').write_text(json.dumps(dict(seed=20261206, key=key), ensure_ascii=False, indent=1), encoding='utf-8')
    data = json.dumps(dict(cols=COLS, rows=rows), ensure_ascii=False).replace('<', '\\u003c')
    page = (PAGE.replace('Chấm E7', 'Chấm R3').replace("'e7_review_", "'r3_review_").replace('E7_annotator_', 'R3_annotator_')
            .replace('__SLOT__', '1').replace('__DATA__', data))
    (out/'R3_review_page.html').write_text(page, encoding='utf-8')
    print(out/'R3_review_page.html', len(rows), 'items;', sum(len(v['arms']) for v in key.values()), 'arm answers')


if __name__ == '__main__':
    main()
