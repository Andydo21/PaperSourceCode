"""E5 audit (2026-11-27): source check of the 60 gold tuples + paired E5-D vs A/B/C on the 40 test questions.
Grades are Gemini Neon LLM blind grades (not human). Writes into runs/E5/audit_20261127/."""
import ast, csv, json, re, sys, unicodedata
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

E5 = Path(sys.argv[1] if len(sys.argv) > 1 else 'research_evaluation_20261030/runs/E5')
OUT = E5 / 'audit_20261127'; OUT.mkdir(exist_ok=True)

def norm(s):
    s = unicodedata.normalize('NFKC', str(s or '')).lower()
    s = s.replace('−', '-').replace('–', '-').replace('±', '+-')
    return re.sub(r'\s+', '', s)

def mcnemar(a_only, b_only):
    n = a_only + b_only
    if n == 0: return 1.0
    k = min(a_only, b_only)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)

# 1. Source audit: is each tuple field literally present in the gold evidence text?
qs = list(csv.DictReader(open(E5 / 'E5_questions.csv', encoding='utf-8-sig')))
gold = {}
for line in open(E5 / 'E5_gold_evidence.jsonl', encoding='utf-8'):
    if line.strip():
        r = json.loads(line)
        ev = r['gold_evidence']; ev = ast.literal_eval(ev) if isinstance(ev, str) else ev
        gold[r['question_id']] = ' '.join(str(e.get('text') or e.get('content') or '') + ' ' + json.dumps(e.get('structure_metadata') or e.get('table_cells') or '', ensure_ascii=False) for e in ev)
audit = []
for q in qs:
    text = norm(gold.get(q['question_id'], ''))
    row = dict(question_id=q['question_id'], split=q['split'], document_id=q['document_id'], gold_text_chars=len(text))
    for f in ('subject', 'attribute', 'value', 'unit', 'condition'):
        v = q[f].strip()
        row[f'{f}_in_source'] = 'n/a' if not v else ('yes' if norm(v) in text else 'NO')
    row['flags_set'] = ','.join(k for k in ('has_merged_cells', 'has_multi_level_headers', 'has_footnotes') if q[k].lower() == 'true')
    audit.append(row)
with open(OUT / 'E5_source_audit_auto.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(audit[0])); w.writeheader(); w.writerows(audit)

# 2. Paired comparison on test.
rows = [json.loads(l) for l in open(E5 / 'E5_test_raw_qwen7b.jsonl', encoding='utf-8') if l.strip()]
by = defaultdict(dict)
for r in rows:
    by[(r['evidence_mode'], r['question_id'])][r['config_id']] = r
meta = {q['question_id']: q for q in qs}
def groups(qid):
    q = meta[qid]; g = ['all']
    g += [k[4:] for k in ('has_merged_cells', 'has_multi_level_headers', 'has_footnotes') if q[k].lower() == 'true']
    return g
ok = lambda r: r['grade'] == 'correct'
paired, perq = [], []
for mode in ('gold', 'retrieved'):
    for base in ('E5-A', 'E5-B', 'E5-C'):
        cnt = defaultdict(Counter)
        for (m, qid), arms in by.items():
            if m != mode: continue
            d, b = arms['E5-D'], arms[base]
            outcome = 'tie_correct' if ok(d) and ok(b) else 'tie_wrong' if not ok(d) and not ok(b) else 'D_wins' if ok(d) else 'D_loses'
            for g in groups(qid): cnt[g][outcome] += 1
            if outcome in ('D_wins', 'D_loses'):
                perq.append(dict(evidence_mode=mode, baseline=base, question_id=qid, outcome=outcome, groups=','.join(groups(qid)[1:]),
                                 question=d['question'], gold=d['gold_answer'], D_answer=d['final_answer'], D_grade=d['grade'], D_leaked=d['leaked_claims'],
                                 base_answer=b['final_answer'], base_grade=b['grade'], base_leaked=b['leaked_claims'],
                                 D_tokens=d['prompt_tokens'], base_tokens=b['prompt_tokens'], D_rationale=d.get('grade_rationale', '')))
        for g, c in cnt.items():
            paired.append(dict(evidence_mode=mode, comparison=f'E5-D vs {base}', subgroup=g, n=sum(c.values()),
                               D_wins=c['D_wins'], D_loses=c['D_loses'], tie_correct=c['tie_correct'], tie_wrong=c['tie_wrong'],
                               mcnemar_p=round(mcnemar(c['D_wins'], c['D_loses']), 4)))
for name, data in (('E5_test_paired_D_vs_ABC.csv', paired), ('E5_test_discordant_items.csv', perq)):
    with open(OUT / name, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(data[0])); w.writeheader(); w.writerows(data)

# 3. Per-config accuracy / ALR / tokens / latency.
cfg = defaultdict(list)
for r in rows:
    for g in groups(r['question_id']): cfg[(r['evidence_mode'], r['config_id'], g)].append(r)
summ = [dict(evidence_mode=m, config_id=c, subgroup=g, n=len(v), strict_acc=round(sum(map(ok, v)) / len(v), 4),
             alr=round(sum(int(x['leaked_claims'] or 0) > 0 for x in v) / len(v), 4),
             mean_prompt_tokens=round(sum(float(x['prompt_tokens']) for x in v) / len(v), 1),
             mean_output_tokens=round(sum(float(x['output_tokens']) for x in v) / len(v), 1),
             grade_source='gemini_neon_llm_blind_NOT_human') for (m, c, g), v in sorted(cfg.items())]
with open(OUT / 'E5_test_config_summary.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(summ[0])); w.writeheader(); w.writerows(summ)

bad = [a for a in audit if 'NO' in (a['subject_in_source'], a['value_in_source'], a['unit_in_source'])]
print('audit: questions with a tuple field not literally in gold text:', len(bad), [a['question_id'] for a in bad][:30])
print('empty gold text:', [a['question_id'] for a in audit if a['gold_text_chars'] == 0])
for p in paired:
    if p['subgroup'] in ('all', 'merged_cells', 'multi_level_headers', 'footnotes'):
        print(p)
