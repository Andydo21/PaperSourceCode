"""E5 audit part 2 (2026-11-28): automatic check of `condition` and `source_region` for the 60 questions, a flag check
(merged / multi-level / footnotes) against the gold evidence, and a full per-question D vs A/B/C table on the 40 test
questions. Grades are LLM blind grades, not human. Writes into runs/E5/audit_20261127/. Nothing is changed in E5 inputs."""
import csv, json, re, sys, unicodedata
from collections import Counter
from pathlib import Path

E5 = Path(sys.argv[1] if len(sys.argv) > 1 else 'research_evaluation_20261030/runs/E5')
OUT = E5 / 'audit_20261127'

def norm(s):
    s = unicodedata.normalize('NFKC', str(s or '')).lower().replace('−', '-').replace('–', '-').replace('±', '+-')
    return re.sub(r'\s+', '', s)

def words(s):
    return set(re.findall(r'[a-z0-9]+', unicodedata.normalize('NFKC', str(s or '')).lower()))

qs = list(csv.DictReader(open(E5 / 'E5_questions.csv', encoding='utf-8-sig')))
gold = {r['question_id']: r for r in map(json.loads, open(E5 / 'E5_gold_evidence.jsonl', encoding='utf-8')) if r}

rows = []
for q in qs:
    g = gold[q['question_id']]
    ev = g['gold_evidence']
    text = ' '.join(str(e.get('text') or '') + ' ' + json.dumps(e.get('table') or '', ensure_ascii=False) for e in ev)
    ntext, wtext = norm(text), words(text)
    cond = q['condition'].strip()
    if not cond or cond.lower() == 'standard':
        cond_check = 'n/a'
    elif norm(cond) in ntext:
        cond_check = 'literal'
    else:
        cw = words(cond)
        cov = len(cw & wtext) / len(cw) if cw else 0
        cond_check = f'partial_{cov:.2f}' if cov >= 0.5 else f'NOT_FOUND_{cov:.2f}'
    # source_region lists chunk ids; each must be one of the gold evidence ids and have a page + valid bbox.
    regions = [s for s in q['source_region'].split(';') if s.strip()]
    ids = {e['evidence_id']: e for e in ev}
    matched = [next((i for i in ids if i.endswith(s.strip())), None) for s in regions]
    bad_box = [i for i in matched if i and not (lambda b: b and len(b) == 4 and b[2] > b[0] and b[3] > b[1])(ids[i].get('region'))]
    region_check = ('NO_REGION' if not regions else 'UNMATCHED' if None in matched
                    else 'BAD_BBOX' if bad_box else 'ok')
    # Flag check from the evidence itself: spans in production table cells, >=2 header rows, footnote evidence.
    cells = [c for e in ev for c in (((e.get('production_source') or {}).get('structure_metadata') or {}).get('table_cells') or [])]
    span = sum(1 for c in cells if (c.get('rowspan') or 1) > 1 or (c.get('colspan') or 1) > 1)
    header_rows = len({c.get('row') for c in cells if c.get('header')})
    fn_block = any(not e.get('table') for e in ev) and any(e.get('table') for e in ev)
    flags = {k: q[k].lower() == 'true' for k in ('has_merged_cells', 'has_multi_level_headers', 'has_footnotes')}
    rows.append(dict(
        question_id=q['question_id'], split=q['split'], condition=cond, condition_check=cond_check,
        source_region=q['source_region'], n_regions=len(regions), region_check=region_check,
        pages=';'.join(str(ids[i].get('page')) for i in matched if i),
        cells=len(cells), span_cells=span, header_rows=header_rows, table_plus_text_evidence=fn_block,
        flag_merged=flags['has_merged_cells'], merged_supported=(span > 0) if flags['has_merged_cells'] else '',
        flag_mlh=flags['has_multi_level_headers'], mlh_supported=(header_rows >= 2 or span > 0) if flags['has_multi_level_headers'] else '',
        flag_footnotes=flags['has_footnotes'], footnote_supported=fn_block if flags['has_footnotes'] else '',
        note='cell structure is Surya OCR output, unreviewed' if cells else 'no structured cells in gold evidence'))
assert len(rows) == 60 and all(r['region_check'] != 'NO_REGION' for r in rows), 'every question needs a source_region'
with open(OUT / 'E5_condition_region_flag_audit.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

# Full per-question table on test: every config side by side, outcome of D vs each baseline.
raw = [json.loads(l) for l in open(E5 / 'E5_test_raw_qwen7b.jsonl', encoding='utf-8') if l.strip()]
by = {}
for r in raw:
    by.setdefault((r['evidence_mode'], r['question_id']), {})[r['config_id']] = r
meta = {q['question_id']: q for q in qs}
ok = lambda r: r['grade'] == 'correct'
perq = []
for (mode, qid), arms in sorted(by.items()):
    q = meta[qid]
    row = dict(evidence_mode=mode, question_id=qid,
               groups=','.join(k[4:] for k in ('has_merged_cells', 'has_multi_level_headers', 'has_footnotes') if q[k].lower() == 'true') or 'plain',
               question=q['question'], gold=q['reference_answer'])
    for c in ('E5-A', 'E5-B', 'E5-C', 'E5-D'):
        a = arms[c]
        row[f'{c}_grade'] = a['grade']; row[f'{c}_leaked'] = int(a['leaked_claims'] or 0); row[f'{c}_tokens'] = a['prompt_tokens']
    for c in ('E5-A', 'E5-B', 'E5-C'):
        d, b = ok(arms['E5-D']), ok(arms[c])
        row[f'D_vs_{c[-1]}'] = 'tie' if d == b else 'win' if d else 'loss'
    perq.append(row)
assert len(perq) == 80, len(perq)
with open(OUT / 'E5_test_per_question_D_vs_ABC.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(perq[0])); w.writeheader(); w.writerows(perq)

print('condition:', Counter(r['condition_check'].split('_')[0] for r in rows))
print('not found:', [(r['question_id'], r['condition'], r['condition_check']) for r in rows if r['condition_check'].startswith('NOT')])
print('region:', Counter(r['region_check'] for r in rows))
print('flags merged supported:', Counter(r['merged_supported'] for r in rows if r['flag_merged']))
print('flags mlh supported:', Counter(r['mlh_supported'] for r in rows if r['flag_mlh']))
print('flags footnote supported:', Counter(r['footnote_supported'] for r in rows if r['flag_footnotes']))
for mode in ('gold', 'retrieved'):
    for c in 'ABC':
        print(mode, f'D vs {c}', Counter(r[f'D_vs_{c}'] for r in perq if r['evidence_mode'] == mode))
