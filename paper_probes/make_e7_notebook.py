import nbformat as nbf, sys
cells = [
("md", """# E7 – Chấm độc lập trên mẫu 60 câu (sample60)
Đầu vào: phiếu của 2 người trong `returned/` + blind key (chỉ dùng để tính điểm).
Notebook **không sửa nhãn**: chỉ kiểm tra, tính κ, liệt kê bất đồng, xuất file phân xử để hai người điền, rồi tính chỉ số."""),
("code", """from pathlib import Path
import json, sys
import pandas as pd
ROOT = Path.cwd()
while not (ROOT / 'evaluation').exists(): ROOT = ROOT.parent
sys.path.insert(0, str(ROOT))
from evaluation.exp_protocol import cohen_kappa, bootstrap_ci
S60 = ROOT / 'research_evaluation_20261030/runs/E7/sample60'
A1 = S60 / 'returned/E7_annotator_1_An_normalized.csv'   # An (đã chuẩn hoá cột đếm, xem log)
A2 = S60 / 'returned/E7_annotator_2_reviewer2_normalized.csv'  # reviewer2 (đã chuẩn hoá cột đếm, xem log)
NUM = ['leaked_claims', 'missing_info_items', 'unsupported_citations', 'cited_claims_total']
LABELS = ['correct', 'partial', 'wrong', 'no_answer']"""),
("md", "## 1. Đọc và kiểm tra hai phiếu"),
("code", """def load(p):
    d = pd.read_csv(p, encoding='utf-8-sig', dtype=str, keep_default_na=False).set_index('blind_id')
    d['label'] = d['label'].str.strip().str.lower().str.replace(' ', '_')
    return d
a1, a2 = load(A1), load(A2)
manifest = json.loads((S60 / 'SAMPLE_MANIFEST.json').read_text(encoding='utf-8'))
for name, d in (('A1', a1), ('A2', a2)):
    assert sorted(d.index) == sorted(manifest['blind_ids']), f'{name}: sai bộ câu'
    bad = d[~d['label'].isin(LABELS)]
    print(name, d['reviewer'].iloc[0] if 'reviewer' in d else '', '| nhãn:', d['label'].value_counts().to_dict(), '| thiếu nhãn:', list(bad.index))
same_note = ((a1['note'] != '') & (a1['note'] == a2.loc[a1.index, 'note'])).sum()
print('Ghi chú giống hệt nhau giữa 2 người:', same_note, '(>0 là dấu hiệu không độc lập)')"""),
("md", "## 2. Độ đồng thuận (trên nhãn gốc, trước khi bàn)"),
("code", """ids = sorted(a1.index)
l1, l2 = a1.loc[ids, 'label'].tolist(), a2.loc[ids, 'label'].tolist()
agree = sum(x == y for x, y in zip(l1, l2)) / len(ids)
k4 = cohen_kappa(l1, l2)
kb = cohen_kappa([x == 'correct' for x in l1], [x == 'correct' for x in l2])
print(f'Raw agreement {agree:.3f} | Cohen κ (4 nhãn) {k4:.3f} | κ (correct vs không) {kb:.3f}')
pd.crosstab(pd.Series(l1, name='A1'), pd.Series(l2, name='A2'))"""),
("md", "## 3. Câu bất đồng → file phân xử (hai người bàn rồi điền `final_label`, `adjudication_reason`)"),
("code", """dis = [b for b in ids if a1.at[b, 'label'] != a2.at[b, 'label']]
adj_path = S60 / 'returned/E7_sample60_adjudication.csv'
if not adj_path.exists():
    pd.DataFrame([dict(blind_id=b, question=a1.at[b, 'question'], candidate_answer=a1.at[b, 'candidate_answer'],
                       annotator_1_label=a1.at[b, 'label'], annotator_2_label=a2.at[b, 'label'],
                       annotator_1_note=a1.at[b, 'note'], annotator_2_note=a2.at[b, 'note'],
                       final_label='', adjudication_reason='') for b in dis]).to_csv(adj_path, index=False, encoding='utf-8-sig')
print(len(dis), 'câu bất đồng →', adj_path)"""),
("md", "## 4. Chỉ số (chạy sau khi file phân xử đã điền đủ)"),
("code", """adj = pd.read_csv(adj_path, encoding='utf-8-sig', dtype=str, keep_default_na=False).set_index('blind_id')
missing = [b for b in dis if adj.at[b, 'final_label'].strip().lower() not in LABELS]
assert not missing, f'Chưa phân xử: {missing}'
key = json.loads((S60 / 'E7_blind_key.json').read_text(encoding='utf-8'))['key']
num = lambda d, b, k: int(d.at[b, k]) if d.at[b, k] != '' else None
rows = []
for b in ids:
    final = adj.at[b, 'final_label'].strip().lower() if b in dis else l1[ids.index(b)]
    rows.append(dict(blind_id=b, arm=key[b]['arm'], stratum=key[b].get('stratum', ''), final=final, llm=key[b].get('llm_grade', ''),
                     leaked=num(a1, b, 'leaked_claims') or 0,   # ALR theo người 1; đổi nếu hai người thống nhất số khác
                     unsup=num(a1, b, 'unsupported_citations'), cited=num(a1, b, 'cited_claims_total')))
R = pd.DataFrame(rows)
R['correct'] = (R['final'] == 'correct').astype(int)
R['leak'] = (R['leaked'] > 0).astype(int)
def summary(g):
    ci = bootstrap_ci(g['correct'].tolist())
    v = g.dropna(subset=['cited']); v = v[v['cited'] > 0]
    cf = 1 - v['unsup'].sum() / v['cited'].sum() if len(v) else float('nan')
    return pd.Series(dict(n=len(g), accuracy=g['correct'].mean(), ci_low=ci['low'], ci_high=ci['high'], ALR=g['leak'].mean(),
                          citation_faithfulness=cf, cf_items=len(v)))
display(summary(R).to_frame('all').T)
R.groupby('arm').apply(summary)"""),
("code", """h = R[R['llm'].isin(LABELS)]
print(f'Người (final) vs LLM grader: agreement {(h.final == h.llm).mean():.3f}, κ {cohen_kappa(h.final.tolist(), h.llm.tolist()):.3f} trên {len(h)} câu')
excluded = R['cited'].isna().sum()
print(f'Citation faithfulness loại {excluded}/{len(R)} câu có số đếm không hợp lệ (xem returned/*normalization_log.json)')"""),
]
nb = nbf.v4.new_notebook(); nb.cells = [nbf.v4.new_markdown_cell(s) if t == 'md' else nbf.v4.new_code_cell(s) for t, s in cells]
nb.metadata['kernelspec'] = dict(name='python3', display_name='Python 3', language='python')
nbf.write(nb, sys.argv[1])
