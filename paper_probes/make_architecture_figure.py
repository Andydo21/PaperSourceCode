"""Redraw Fig. 1 (pipeline architecture) of the journal draft from the Method section (Sect. 3 of main.tex).

  python -X utf8 paper_journal/probes/make_architecture_figure.py

Every box paraphrases main.tex Sect. 3 (offline extraction, reference links, graph model, retrieval, pods, G4).
Blue boxes = parts this article contributes (Table tab:components); white = reused components; orange = G4 (E6, R3 and R4).
Writes paper_journal/latex/figures/fig1_architecture.png (old one kept as *_before_advisor_revision.png).
"""
import shutil
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

FIG = Path(__file__).resolve().parents[1] / 'latex' / 'figures'
INK, MUTED, LINE = '#191919', '#4d4d4d', '#666666'
NEW = ('#dceafb', '#257de0')      # new in this article
OLD = ('#ffffff', '#666666')      # reused component
ALT = ('#fde3d2', '#f47230')      # G4, evaluated in E6 and R3
BLUE, BROWN = '#1f5fae', '#b4531f'
BODY = 5.0

fig = plt.figure(figsize=(7.2, 5.2))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 144)
ax.set_ylim(0, 100)
ax.axis('off')


def box(x, y, w, h, title, body='', kind=OLD, tsize=6.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=1.0', fc=kind[0], ec=kind[1], lw=0.9))
    ax.text(x + w / 2, y + h - 1.5, title, ha='center', va='top', fontsize=tsize, fontweight='bold', color=INK)
    if body:
        ax.text(x + w / 2, y + h - 5.0, body, ha='center', va='top', fontsize=BODY, color=MUTED, linespacing=1.3)
    return x, y, w, h


def arrow(p, q, dashed=False, color=LINE):
    ax.annotate('', xy=q, xytext=p, arrowprops=dict(arrowstyle='-|>', color=color, lw=0.8, mutation_scale=7,
                                                     linestyle=(0, (3, 2)) if dashed else '-', shrinkA=0, shrinkB=0))


def band(y, h, title, color):
    ax.add_patch(FancyBboxPatch((1, y), 142, h, boxstyle='round,pad=0,rounding_size=1.5', fc='#f6f7f9', ec=color, lw=1.0))
    ax.text(3, y + h - 1.6, title, fontsize=7.0, fontweight='bold', color=color, va='top')


def right(b): return b[0] + b[2], b[1] + b[3] / 2
def left(b): return b[0], b[1] + b[3] / 2
def bottom(b, x=None): return (b[0] + b[2] / 2 if x is None else x), b[1]
def top(b, x=None): return (b[0] + b[2] / 2 if x is None else x), b[1] + b[3]


# ---------------- A. offline ----------------
band(51.5, 47.5, 'A. Offline extraction and indexing (no language model builds an edge)', BLUE)
W, H, Y1 = 25.2, 18, 75
xs = [3 + i * 28.2 for i in range(5)]
a1 = box(xs[0], Y1, W, H, 'PDF pages', 'each page rendered at\n150 and 300 DPI;\none snapshot per\ndocument version and run')
a2 = box(xs[1], Y1, W, H, 'Layout-first block OCR', 'Surya 2 via llama.cpp:\nlayout first, then OCR per\nblock in parallel (8 slots,\nshared 32k KV); full-page\nfallback on layout loops', NEW)
a3 = box(xs[2], Y1, W, H, 'Table hardening', 'Table Transformer grid:\nIoU > 0.5 suppression,\nheader split; detect-then-\nassign cell OCR (v22);\ngrid validation, spans', NEW)
a4 = box(xs[3], Y1, W, H, 'Reference linker', 'GLiNER2 mentions + part-\nspan pass; label registry;\nkind + number: REFERENCES;\nnumberless + BGE-M3:\nREFERENCES_UNCERTAIN', NEW)
a5 = box(xs[4], Y1, W, H, 'Similarity links', 'BGE-M3 top-5, then\nbge-reranker-v2-m3\n(logit >= 0, keep 2), then\nGLiNER2 topic check:\nRELATED_PASSAGE')
Y2, H2 = 54, 17
a7 = box(3, Y2, 40, H2, 'Search indexes', 'BM25 lexical index\nBGE-M3 dense vectors (Qdrant)\nColPali page index: optional, off')
a8 = box(46, Y2, 40, H2, 'Document store', 'authoritative region text, table grids,\npage and crop images; text is always\nread from here at question time')
a6 = box(89, Y2, 52, H2, 'Per-document graph snapshot (Neo4j)',
         'keyed by (company, document, version, run, fingerprint)\n8 node types (structure, layout_block, evidence, table, ...)\n15 typed relations: hierarchy, reading order, 2D layout,\nfigure-text, REFERENCES(_UNCERTAIN), RELATED_PASSAGE', NEW)
for p, q in [(a1, a2), (a2, a3), (a3, a4), (a4, a5)]:
    arrow(right(p), left(q))
arrow(bottom(a2, 37), top(a7, 37))
arrow(bottom(a3, 70), top(a8, 70))
arrow(bottom(a4, 101), top(a6, 101))
arrow(bottom(a5, 129), top(a6, 129))

# ---------------- B. question time ----------------
band(2, 47, 'B. Question time', BROWN)
YB, HB = 28, 16
b1 = box(3, YB, 19, HB, 'Question', 'user question,\nany language')
b2 = box(25, YB, 30, HB, 'Query planner', 'generator rewrites it into\nretrieval sub-queries; splits\nratios into line items;\ntranslates to doc. language')
b3 = box(58, YB, 32, HB, 'Hybrid retrieval', 'BM25 + BGE-M3, RRF (k = 60);\nbge-reranker-v2-m3;\ncoverage-first seeds (<= 24)')
ax.text(74, 29.2, 'seed selection: new', fontsize=4.8, color=NEW[1], ha='center', fontweight='bold')
b4 = box(93, 22, 48, 25, 'One-hop graph expansion', 'inside the seed\'s snapshot; never through the root', NEW)
ax.text(95, 38.2, 'Typed gates (E3, DENSO, MMLB, E5/E5T2 retr.):', fontsize=BODY, fontweight='bold', color=NEW[1], va='top')
ax.text(95, 35.6, 'direct: table join, figure text, REFERENCES\nreranker logit >= 0: RELATED_PASSAGE, section\nconfirmed pair: REFERENCES_UNCERTAIN',
        fontsize=BODY, color=MUTED, va='top', linespacing=1.3)
box(95, 23.2, 44, 6.4, '', kind=ALT)
ax.text(117, 26.4, 'G4 adaptive (E6, R3, R4): tier 1 in scope | tier 2 sibling\nvia reranker | tier 3 confirmed pair; 6k-token budget',
        fontsize=4.7, color=INK, ha='center', va='center', linespacing=1.25)
YR, HR = 4.5, 15
b5 = box(107, YR, 34, HR, 'Rehydrate and order', 'region text from the document\nstore; deduplicate; reading\norder; cap 16 sources (MMLB)')
b6 = box(66, YR, 38, HR, 'Hierarchical Evidence Pods', 'group by document, version, stream\nand heading path; checked grid with\nheader rows + merged-cell spans, or\nOCR text + warning; in-prompt links', NEW)
b7 = box(33, YR, 30, HR, 'Generator', 'Qwen2.5-VL-7B (vLLM) or\ngemini-3.5-flash-lite;\ncited claims, abstention;\noptional page images')
b8 = box(3, YR, 27, HR, 'Answer', 'claims cite source ids;\nonly supplied ids\nare accepted')
for p, q in [(b1, b2), (b2, b3)]:
    arrow(right(p), left(q))
arrow(right(b3), (93, 36))
arrow(bottom(b4, 124), top(b5, 124))
arrow(left(b5), right(b6)); arrow(left(b6), right(b7)); arrow(left(b7), right(b8))
arrow((60, YR + HR + 0.3), (93, 23.5), dashed=True, color=ALT[1])
ax.text(80, 22.6, 'pair check of numberless links', fontsize=4.7, color=ALT[1], ha='center', rotation=7.5)

# offline -> online
arrow(bottom(a7, 23), top(b3, 70), dashed=True, color=BLUE)
ax.text(31, 49.2, 'index query', fontsize=5.0, color=BLUE, style='italic')
arrow(bottom(a6, 117), top(b4, 117), dashed=True, color=BLUE)
ax.text(118.5, 49.6, 'graph lookup', fontsize=5.0, color=BLUE, style='italic')

# legend (top right of band A)
for i, (kind, t) in enumerate([(NEW, 'new in this article'), (OLD, 'reused component'), (ALT, 'G4: E6, R3, R4')]):
    x = 86 + i * 19
    ax.add_patch(FancyBboxPatch((x, 95.3), 2.6, 1.6, boxstyle='round,pad=0,rounding_size=0.4', fc=kind[0], ec=kind[1], lw=0.8))
    ax.text(x + 3.4, 96.1, t, fontsize=5.0, va='center', color=INK)

out = FIG / 'fig1_architecture.png'
old = FIG / 'fig1_architecture_before_advisor_revision.png'
if not old.exists():
    shutil.copy2(out, old)
fig.savefig(out, dpi=300)
print('ok', out)
