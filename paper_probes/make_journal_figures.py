"""Redraw the E9 and E5 figures of the journal draft from the final CSVs (advisor revision).

  cd MultiModelAndExtract && python -X utf8 ../paper_journal/probes/make_journal_figures.py

fig4_e9_crossref_robustness.png: (a) detection F1 / link P / link R / link F1 per C0-C3 on the AI-audited E9 gold
  (E9/relink_20261213/E9_metrics_audited.csv, current linker); (b) live target recall with and without reference edges (E9/E9_query_impact.csv).
fig6_e5_unseen_tables.png: (a) strict accuracy per format and evidence mode, (b) gold-mode subgroups, human grades
  (E5/retrieved_rerun_20261211/scored/E5_summary.csv since 2026-12-11; gold rows = human_grading_20261128).
Old figures are kept as *_before_advisor_revision.png. Colors: validated 4-slot palette + hatching for grayscale print.
"""
import csv
import shutil
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

R = Path('research_evaluation_20261030/runs')
FIG = Path('../paper_journal/latex/figures')
COLORS = ['#257de0', '#f47230', '#00b894', '#f2a600']
HATCH = ['', '//', '..', 'xx']
plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.edgecolor': '#666666', 'axes.labelcolor': '#191919', 'xtick.color': '#666666', 'ytick.color': '#666666'})


def bars(ax, groups, series, values, ylabel, labels_fmt='{:.3f}'):
    n = len(series)
    w = 0.8 / n
    for j, s in enumerate(series):
        xs = [i + (j - (n - 1) / 2) * w for i in range(len(groups))]
        b = ax.bar(xs, values[j], w * 0.92, color=COLORS[j], hatch=HATCH[j], edgecolor='white', linewidth=0.5, label=s)
        ax.bar_label(b, [labels_fmt.format(v) for v in values[j]], fontsize=6, padding=2, color='#191919', rotation=90)
    ax.set_xticks(range(len(groups)), groups)
    ax.set_ylim(0, 1.25)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_ylabel(ylabel)
    ax.yaxis.grid(True, color='#e5e5e5', linewidth=0.6)
    ax.set_axisbelow(True)


def keep_old(name):
    old = FIG / name.replace('.png', '_before_advisor_revision.png')
    if not old.exists():
        shutil.copy2(FIG / name, old)


def fig_e9():
    m = {(r['config_id'], r['subset']): r for r in csv.DictReader((R / 'E9/relink_20261213/E9_metrics_audited.csv').open(encoding='utf-8'))}
    cfg = ['R0', 'R1', 'R2', 'R3']  # ids in E9_metrics_audited.csv; the paper calls them C0-C3
    names = ['C0 regex', 'C1 GLiNER2', 'C2 linker v7', 'C3 C2 + confirm.']
    metr = [('det_f1', 'Detection F1'), ('link_precision', 'Link P'), ('link_recall', 'Link R'), ('link_f1', 'Link F1')]
    q = list(csv.DictReader((R / 'E9/E9_query_impact.csv').open(encoding='utf-8')))
    n = len(q)
    without, with_ = sum(int(r['hit_without_refs']) for r in q) / n, sum(int(r['hit_with_refs']) for r in q) / n
    assert n == 78 and round(without, 4) == 0.5897 and round(with_, 4) == 0.7821  # published values
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 2.8), gridspec_kw=dict(width_ratios=[3, 1]))
    bars(a, [t for _, t in metr], names, [[float(m[(c, 'all')][k]) for k, _ in metr] for c in cfg], 'Score')
    a.set_title('(a) Linking on audited gold (4 docs, 122 mentions)', fontsize=9, loc='left')
    a.legend(ncol=4, fontsize=7, frameon=False, loc='upper center', bbox_to_anchor=(0.5, -0.12))
    bb = b.bar([0, 1], [without, with_], 0.6, color=['#9c9c9c', COLORS[2]], hatch=['', '..'], edgecolor='white')
    b.bar_label(bb, [f'{without:.3f}\n(46/78)', f'{with_:.3f}\n(61/78)'], fontsize=7, padding=1.5)
    b.set_xticks([0, 1], ['without\nref. edges', 'with\nref. edges'])
    b.set_ylim(0, 1.12)
    b.set_ylabel('Target recall')
    b.set_title('(b) Retrieval, n = 78', fontsize=9, loc='left')
    b.yaxis.grid(True, color='#e5e5e5', linewidth=0.6)
    b.set_axisbelow(True)
    fig.tight_layout()
    keep_old('fig4_e9_crossref_robustness.png')
    fig.savefig(FIG / 'fig4_e9_crossref_robustness.png', dpi=300)


def fig_e5():
    s = {(r['evidence_mode'], r['subgroup'], r['config_id']): r for r in
         csv.DictReader((R / 'E5/retrieved_rerun_20261211/scored/E5_summary.csv').open(encoding='utf-8-sig'))}  # 2026-12-11: corrected retrieved mode; gold rows unchanged
    cfg = ['E5-A', 'E5-B', 'E5-C', 'E5-D']
    names = ['A flat OCR', 'B flat header-path', 'C Markdown + breadcrumb', 'D Full Pods']
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 2.8))
    bars(a, ['gold evidence', 'retrieved evidence'], names,
         [[float(s[(md, 'all', c)]['strict_accuracy']) for md in ('gold', 'retrieved')] for c in cfg], 'Strict accuracy')
    a.set_title('(a) Test split, n = 40 (human grades)', fontsize=9, loc='left')
    subs = [('merged_cells', 'merged cells'), ('multi_level_headers', 'multi-level hdr.'), ('footnotes', 'footnotes')]
    bars(b, [f"{t}\n(n={s[('gold', k, 'E5-A')]['n']})" for k, t in subs], names,
         [[float(s[('gold', k, c)]['strict_accuracy']) for k, _ in subs] for c in cfg], 'Strict accuracy')
    b.set_title('(b) Gold-evidence subgroups', fontsize=9, loc='left')
    h, l = a.get_legend_handles_labels()
    fig.legend(h, l, ncol=4, fontsize=7, frameon=False, loc='lower center')
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    keep_old('fig6_e5_unseen_tables.png')
    fig.savefig(FIG / 'fig6_e5_unseen_tables.png', dpi=300)


def rows_csv(p):
    return list(csv.DictReader((R / p).open(encoding='utf-8-sig')))


def fig_e3():
    """fig2: E3 Full Pods (F) vs flat chunks (B), two generators; accuracy panel shows LLM and human grades."""
    import json
    q = {r['arm']: r for r in rows_csv('E3/E3_summary.csv')}
    g = {r['arm']: r for r in rows_csv('E3_gemini35/E3_summary.csv')}
    qb = json.load((R / 'E3/E3_gemini_blind_summary.json').open(encoding='utf-8'))['all_50']['all']
    gb = json.load((R / 'E3_gemini35/E3_gemini35_blind_summary.json').open(encoding='utf-8'))['all']
    hl = rows_csv('E7/final232/E7_resolved_labels.csv')
    hum = {a: sum(r['label'] == 'correct' for r in hl if r['config_id'] == f'E3_qwen7b:{a}') / 50 for a in 'FB'}
    assert (round(hum['F'], 3), round(hum['B'], 3)) == (0.46, 0.34)  # E7_final_report.md
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(7.2, 2.9), gridspec_kw=dict(width_ratios=[3, 3, 1.6]))
    assert q['F']['required_evidence_recall'] == g['F']['required_evidence_recall']  # same frozen prompts
    groups = [(q, 'required_evidence_recall', 'Req.\nrecall'), (q, 'key_value_recall', 'KV rec.\nQwen'),
              (g, 'key_value_recall', 'KV rec.\nGemini'), (q, 'citation_precision', 'Cit. P\nQwen'),
              (g, 'citation_precision', 'Cit. P\nGemini')]
    vals = [[float(src[arm][k]) for src, k, _ in groups] for arm in 'BF']
    bars(a, [t for _, _, t in groups], ['flat chunks (B)', 'Full Pods (F)'], vals, 'Score', '{:.2f}')
    a.tick_params(axis='x', labelsize=7)
    a.set_title('(a) Evidence level (no grader)', fontsize=9, loc='left')
    acc = [[qb['B']['strict_acc'], hum['B'], gb['B_strict']], [qb['F']['strict_acc'], hum['F'], gb['F_strict']]]
    bars(b, ['Qwen 7B\nLLM grade', 'Qwen 7B\nhuman', 'Gemini\nLLM grade'], ['flat (B)', 'pods (F)'], acc,
         'Strict accuracy', '{:.2f}')
    b.tick_params(axis='x', labelsize=7)
    b.set_title('(b) Answer level, n = 50', fontsize=9, loc='left')
    lk = [[qb['B']['total_leaked_claims'], gb['B_leaked']], [qb['F']['total_leaked_claims'], gb['F_leaked']]]
    for j, s in enumerate(['flat (B)', 'pods (F)']):
        xs = [i + (j - 0.5) * 0.4 for i in range(2)]
        bb = c.bar(xs, lk[j], 0.37, color=COLORS[j], hatch=HATCH[j], edgecolor='white', linewidth=0.5)
        c.bar_label(bb, [str(v) for v in lk[j]], fontsize=7, padding=2)
    c.set_xticks([0, 1], ['Qwen\n7B', 'Gemini'], fontsize=7)
    c.set_ylim(0, 12)
    c.set_ylabel('Leaked claims (LLM count)')
    c.set_title('(c) Leakage', fontsize=9, loc='left')
    c.yaxis.grid(True, color='#e5e5e5', linewidth=0.6)
    c.set_axisbelow(True)
    h, l = a.get_legend_handles_labels()
    fig.legend(h, l, ncol=4, fontsize=7, frameon=False, loc='lower center')
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    keep_old('fig2_e3_structure_by_scale.png')
    fig.savefig(FIG / 'fig2_e3_structure_by_scale.png', dpi=300)


def fig_e6():
    """fig5: E6 recall vs context (evidence level) and blind-LLM strict accuracy per policy and generator."""
    s = {r['config_id']: r for r in rows_csv('E6/E6_summary.csv')}
    qw = {r['config_id']: r for r in rows_csv('E6/E6_summary_qwen7b.csv')}
    ge = {r['config_id']: r for r in rows_csv('E6/E6_summary_gemini35.csv')}
    cfg = ['G0', 'G1', 'G2', 'G3', 'G4']
    lab = {'G0': 'G0 seeds', 'G1': 'G1 adjacent', 'G2': 'G2 one-hop', 'G3': 'G3 strict scope', 'G4': 'G4 adaptive'}
    assert round(float(s['G4']['req_evidence_recall']), 3) == 0.95 and round(float(s['G2']['req_evidence_recall']), 3) == 0.952
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 2.9))
    for c in cfg:
        x, y, n = float(s[c]['mean_prompt_tokens']), float(s[c]['req_evidence_recall']), float(s[c]['mean_sources'])
        a.scatter(x, y, s=n * 9, color=COLORS[2] if c == 'G4' else '#9c9c9c', edgecolor='#191919', linewidth=0.6, zorder=3)
        dx, dy, ha = {'G0': (60, 0.004, 'left'), 'G1': (60, 0.006, 'left'), 'G2': (0, -0.022, 'center'),
                      'G3': (60, -0.012, 'left'), 'G4': (-60, 0.006, 'right')}[c]
        a.annotate(f'{lab[c]}\n{y:.3f}, {n:.1f} src', (x + dx, y + dy), fontsize=6.5, ha=ha, color='#191919')
    a.set_xlim(600, 4900)
    a.set_ylim(0.84, 0.98)
    a.set_xlabel('Mean prompt tokens (marker area = mean sources)')
    a.set_ylabel('Required-evidence recall')
    a.set_title('(a) Recall vs. context, n = 50', fontsize=9, loc='left')
    a.grid(True, color='#e5e5e5', linewidth=0.6)
    a.set_axisbelow(True)
    bars(b, cfg, ['Qwen 7B', 'Gemini'], [[float(qw[c]['strict_acc']) for c in cfg], [float(ge[c]['strict_acc']) for c in cfg]],
         'Strict accuracy (blind LLM grade)', '{:.2f}')
    b.set_title('(b) Answer level; G4 vs. others p $\\geq$ 0.07', fontsize=9, loc='left')
    b.legend(ncol=2, fontsize=7, frameon=False, loc='upper left')
    fig.tight_layout()
    keep_old('fig5_e6_adaptive_graph.png')
    fig.savefig(FIG / 'fig5_e6_adaptive_graph.png', dpi=300)


def fig_mmlb():
    """fig3: MMLongBench-Doc text-only error decomposition and accuracy per subset (official eval score)."""
    import json

    def load(p):
        return [json.loads(x) for x in (R / p).open(encoding='utf-8') if x.strip()]

    rows = load('MMLB_ablation/scores_full.jsonl')
    cnt = {'unans': 0, 'vis_ret': 0, 'vis_miss': 0, 'ret_miss': 0, 'gen': 0}
    for r in rows:
        if r['score'] >= 1:
            continue
        if not r['sources']:
            k = 'unans'
        elif any(x in ('Chart', 'Figure') for x in r['sources']):
            k = 'vis_ret' if r['evidence_page_recall'] == 1 else 'vis_miss'
        else:
            k = 'ret_miss' if r['evidence_page_recall'] != 1 else 'gen'
        cnt[k] += 1
    assert len(rows) == 152 and sum(cnt.values()) == 118 and cnt == {'unans': 20, 'vis_ret': 42, 'vis_miss': 12, 'ret_miss': 24, 'gen': 20}
    cats = [('vis_ret', 'Chart/figure,\ngold page in prompt'), ('vis_miss', 'Chart/figure,\ngold page missed'),
            ('ret_miss', 'Text/table,\ngold page missed'), ('gen', 'Generator/extractor,\ngold page in prompt'),
            ('unans', 'Unanswerable,\nnot abstained')]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.0), gridspec_kw=dict(width_ratios=[1, 1.5]))
    ys = list(range(len(cats)))[::-1]
    v = [cnt[k] for k, _ in cats]
    bb = a.barh(ys, v, 0.6, color='#9c9c9c', edgecolor='white')
    a.bar_label(bb, [f'{x} ({x / 118:.0%})' for x in v], fontsize=7, padding=2)
    a.set_yticks(ys, [t for _, t in cats], fontsize=7)
    a.set_xlim(0, 58)
    a.set_xlabel('Errors (of 118, text-only run)')
    a.set_title('(a) Text-only errors, 34/152 correct', fontsize=9, loc='left')
    a.xaxis.grid(True, color='#e5e5e5', linewidth=0.6)
    a.set_axisbelow(True)

    def subsets(rs):
        S = [rs, [r for r in rs if not r['sources']], [r for r in rs if 'Table' in r['sources']],
             [r for r in rs if r['doc_type'] == 'Academic paper'], [r for r in rs if r['doc_type'] == 'Financial report']]
        return [sum(r['score'] for r in x) / len(x) for x in S], [len(x) for x in S]

    runs = [('MMLB_v2_img/scores_full.jsonl', 'Qwen 7B, Qwen extractor'), ('MMLB_v2_img_gemext/scores_full.jsonl', 'Qwen 7B, Gemini extractor'),
            ('MMLB_gemini35_img/scores_full.jsonl', 'Gemini, full'), ('MMLB_gemini35_img/scores_no_grid.jsonl', 'Gemini, no_grid')]
    vals, ns = [], None
    for p, _ in runs:
        acc, ns = subsets(load(p))
        vals.append(acc)
    assert [round(x[0], 4) for x in vals] == [0.1776, 0.2415, 0.3313, 0.3521]  # summary_*.json
    bars(b, [f'{t}\n(n={n})' for t, n in zip(['All', 'Unans.', 'Table', 'Academic', '10-K'], ns)], [t for _, t in runs], vals,
         'Accuracy (official score)', '{:.2f}')
    b.set_ylim(0, 0.95)
    b.set_yticks([0, 0.2, 0.4, 0.6, 0.8])
    b.set_title('(b) Same 16-source pods with images', fontsize=9, loc='left')
    b.legend(ncol=2, fontsize=6.5, frameon=False, loc='upper right')
    fig.tight_layout()
    keep_old('fig3_mmlb_analysis.png')
    fig.savefig(FIG / 'fig3_mmlb_analysis.png', dpi=300)


if __name__ == '__main__':
    fig_e9()
    fig_e5()
    fig_e3()
    fig_e6()
    fig_mmlb()
    print('ok')
