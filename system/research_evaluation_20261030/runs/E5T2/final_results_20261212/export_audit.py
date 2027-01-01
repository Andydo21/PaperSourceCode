"""E5T2 final audit exports (2026-12-13). Run: python -I export_audit.py   (paths relative to this file)
Writes audit/:
  E5T2_labels_per_answer.csv   one row per config x question x format: answer, L (protocol grader), Claude, An (independent
                               and after own entry-error corrections), reviewer2, H (final), round and blind id that set H
  E5T2_evidence_ids.csv        evidence ids each format received (logged, or reconstructed from the freeze the run read)
  E5T2_binary_disagreements.csv answers on which the available graders disagree on correct vs not correct
  final_grading/               the same answers, one row per distinct (question, answer text), blind and shuffled, + key
  E5T2_freeze_changes.csv      per question: gold / retrieved evidence of the first vs amended freeze
  E5T2_freeze_checksums.csv    SHA-256 of every frozen file against its SHA256SUMS
"""
import csv, hashlib, json, random, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))  # -I drops the script folder
from pathlib import Path
import build_final_results as B

OUT = B.HERE / 'audit'
QWEN = 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ'
CONF = {'C01': ('Qwen Gold', QWEN), 'C02': ('Qwen Retrieved', QWEN), 'C03': ('Gemini Lite Gold', B.LITE),
        'C04': ('Gemini Lite Retrieved', B.LITE), 'C05': ('Gemini Flash Gold', B.FLASH), 'C06': ('Gemini Flash Retrieved', B.FLASH)}
assert all(f'C{list(B.SETS).index(n) + 1:02d}' == c for c, (n, _) in CONF.items())
LAYERS = ('L', 'Claude', 'An_independent', 'An', 'reviewer2', 'review3')
ok = lambda x: None if x is None else x == 'correct'


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


labels, evid = [], []
for cid, (name, gen) in CONF.items():
    s = B.load_set(name)
    mode = B.SETS[name][1]
    byk = {(r['config_id'], r['question_id']): r for r in s['rows']}
    for (fmt, q), r in sorted(byk.items(), key=lambda x: (x[0][1], x[0][0])):
        g = s['layers'].get((fmt, q), {})
        row = dict(config_id=cid, set=name, generator=gen, evidence_mode=mode, question_id=q, format=fmt,
                   answer=B.norm(r['final_answer']), L=s['L'][(fmt, q)], Claude=g.get('Claude'),
                   An_independent=g.get('An_independent'), An=g.get('An'), reviewer2=g.get('reviewer2'), review3=g.get('review3'),
                   H_before_final=g.get('H_before_final', s['label'][(fmt, q)]), H=s['label'][(fmt, q)],
                   H_set_by=g.get('H_round') or ('Claude' if g.get('Claude') else 'L (protocol grader)'),
                   H_blind_id=g.get('H_blind_id') or g.get('claude_blind_id'), final_blind_id=g.get('final_blind_id'), source_file=r['_src'])
        labels.append(row)
        evid.append(dict(config_id=cid, question_id=q, format=fmt, n=len(r['evidence_ids']), evidence_ids=';'.join(r['evidence_ids']),
                         evidence_ids_source=r['evidence_ids_source'], source_file=r['_src']))
for cid, spec in B.PROTOCOL.items():
    rows, lab, _ = B.protocol_retrieved(*spec)
    for r in sorted(rows, key=lambda r: (r['question_id'], r['config_id'])):
        k = (r['config_id'], r['question_id'])
        labels.append(dict(config_id=cid, set=f'{spec[1]} retrieved, same evidence (protocol)', generator=spec[1], evidence_mode='retrieved',
                           question_id=k[1], format=k[0], answer=B.norm(r['final_answer']), L=lab.get(k), Claude=None,
                           An_independent=None, An=None, reviewer2=None, review3=None, H_before_final=None, H=None,
                           H_set_by='no human grading for this configuration', H_blind_id=None, final_blind_id=None, source_file=r['_src']))
        evid.append(dict(config_id=cid, question_id=k[1], format=k[0], n=len(r['evidence_ids']), evidence_ids=';'.join(r['evidence_ids']),
                         evidence_ids_source=r['evidence_ids_source'], source_file=r['_src']))
# identical evidence across A-D, per config and question
same = {}
for e in evid:
    same.setdefault((e['config_id'], e['question_id']), set()).add(e['evidence_ids'])
for e in evid:
    e['identical_across_A_D'] = len(same[(e['config_id'], e['question_id'])]) == 1
for r in labels:
    bins = {ok(r[k]) for k in ('L', 'Claude', 'An', 'reviewer2') if r[k] is not None}
    r['graders_disagree_correct_vs_not'] = len(bins) > 1
    r['H_vs_L_correct_changed'] = r['H_before_final'] is not None and r['L'] is not None and ok(r['H_before_final']) != ok(r['L'])
    r['final_changed_correct'] = r['review3'] is not None and ok(r['H']) != ok(r['H_before_final'])
write(OUT / 'E5T2_labels_per_answer.csv', labels)
write(OUT / 'E5T2_evidence_ids.csv', evid)
dis = [r for r in labels if r['graders_disagree_correct_vs_not'] or r['H_vs_L_correct_changed']]
write(OUT / 'E5T2_binary_disagreements.csv', dis)

# final independent grading: one blind row per distinct (question, answer); the key keeps every use
qmeta = {r['question_id']: r for r in csv.DictReader(open(B.E5T2 / B.AMENDED / 'E5_questions.csv', encoding='utf-8-sig'))}
uniq = {}
for r in dis:
    uniq.setdefault((r['question_id'], r['answer']), []).append(f"{r['config_id']}|{r['format']}")
items = sorted(uniq)
random.Random(20261213).shuffle(items)
blind, key = [], {}
for i, (q, a) in enumerate(items, 1):
    bid = f'X{i:03d}'; m = qmeta[q]
    blind.append(dict(blind_id=bid, question=m['question'], gold_answer=m['reference_answer'],
                      gold_tuple=f"subject={m['subject']}; attribute={m['attribute']}; value={m['value']} {m['unit']}; condition={m['condition']}",
                      candidate_answer=a, label='', note=''))
    key[bid] = dict(question_id=q, answer=a, uses=uniq[(q, a)])
write(OUT / 'final_grading' / 'E5T2_final_grading_blind.csv', blind)
(OUT / 'final_grading' / 'key.json').write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding='utf-8')
assert key == B.fk_key, 'final-round items changed: the frozen key no longer matches the disagreements'
assert {(c, r['question_id'], r['format']) for r in dis for c in [r['config_id']]} == {(r['config_id'], r['question_id'], r['format']) for r in labels if r['review3']}

# first vs amended freeze, per question
sig = lambda items: [(e['evidence_id'], e.get('text'), json.dumps(e.get('table'), sort_keys=True, ensure_ascii=False)) for e in items]
F1, F2 = B.FREEZE[B.FIRST], B.FREEZE[B.AMENDED]
q1 = {r['question_id']: r for r in csv.DictReader(open(B.E5T2 / B.FIRST / 'E5_questions.csv', encoding='utf-8-sig'))}
assert set(F1) == set(F2) == set(q1) == set(qmeta) and len(F2) == 75
ch = []
for q in sorted(F2):
    assert q1[q] == qmeta[q], f'question row changed: {q}'
    row = dict(question_id=q, question_and_answer_unchanged=True)
    for mode in ('gold', 'retrieved'):
        a, b = F1[q][f'{mode}_evidence'], F2[q][f'{mode}_evidence']
        ia, ib = [e['evidence_id'] for e in a], [e['evidence_id'] for e in b]
        row.update({f'{mode}_changed': sig(a) != sig(b), f'{mode}_ids_changed': ia != ib,
                    f'{mode}_text_changed_ids': ';'.join(e for (e, *x), (f, *y) in zip(sig(a), sig(b)) if e == f and x != y),
                    f'{mode}_ids_first': ';'.join(ia), f'{mode}_ids_amended': ';'.join(ib)})
    ch.append(row)
write(OUT / 'E5T2_freeze_changes.csv', ch)
sums = []
for fz in (B.FIRST, B.AMENDED):
    for line in (B.E5T2 / fz / 'SHA256SUMS').read_text().splitlines():
        h, name = line.split(maxsplit=1); name = name.lstrip('*')
        got = hashlib.sha256((B.E5T2 / fz / name).read_bytes()).hexdigest()
        sums.append(dict(freeze=fz, file=name, sha256_recorded=h, sha256_now=got, match=got == h))
assert all(s['match'] for s in sums), 'a frozen file changed'
write(OUT / 'E5T2_freeze_checksums.csv', sums)
print('labels', len(labels), '| final round changed correct/not', sum(r['final_changed_correct'] for r in labels), '| evidence rows', len(evid), '| disagreements', len(dis), '| blind items', len(blind),
      '| gold changed', sum(r['gold_changed'] for r in ch), '| retrieved changed', sum(r['retrieved_changed'] for r in ch),
      '| checksums ok', len(sums))
