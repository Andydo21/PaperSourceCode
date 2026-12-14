"""HEP-RAG revision: replace title, abstract and keywords of paper_journal/latex/main.tex; add revision macros."""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding='utf-8')

TITLE = r"""\title[HEP-RAG for Technical Document QA]{\rev{HEP-RAG: An Empirical Study of Hierarchical Evidence Pods and Adaptive
Graph Expansion for Technical Document Question Answering}}

"""
ABSTRACT = r"""\abstract{\rev{Question answering over technical documents remains challenging because factual information is often
distributed across hierarchical tables, section headings, footnotes, and cross-referenced regions. Conventional
retrieval-augmented generation (RAG) approaches may disrupt these structural dependencies, leading to incorrect
associations between subjects, attributes, values, and their corresponding conditions. This paper presents HEP-RAG, a
structure-preserving RAG framework that integrates Hierarchical Evidence Pods with adaptive scope-aware graph expansion
for technical document question answering. The framework constructs source-grounded document graphs offline and
organizes retrieved evidence into hierarchical representations that preserve table structures, contextual dependencies,
and source provenance. An adaptive graph expansion strategy further controls evidence redundancy under a constrained
token budget. Experiments were conducted on a 50-question technical-manual benchmark, a 60-question benchmark
constructed from previously unseen industrial datasheets (40 held-out test questions), and a 152-question subset of
MMLongBench-Doc. On the technical-manual benchmark, HEP-RAG achieved a human-graded strict answer accuracy of 46.0\%,
compared with 34.0\% for conventional flat-chunk RAG under an equal evidence budget, although the difference was not
statistically significant. In a controlled setting with fixed seeds, adaptive graph expansion reduced the number of
evidence sources by 36.6\% and prompt tokens by 32.3\%, while retaining comparable required-evidence recall (95.0\%
versus 95.2\%). Results on unseen datasheets and cross-domain documents further reveal the interplay between evidence
representation, document structure, extraction quality, and generator capability. These findings provide empirical
insights into the benefits and limitations of structure-preserving evidence representations and inform the design of
context-efficient, source-grounded RAG systems for technical documents.}}

\keywords{\rev{Retrieval-augmented generation, Technical document question answering, Hierarchical evidence
representation, Adaptive graph expansion, Attribute leakage, Knowledge graphs}}

"""
MACROS = r"""\usepackage{algpseudocode}
% Revision marks for the advisor (2026-12-06): blue text is new or rewritten for the HEP-RAG version.
\newcommand{\rev}[1]{{\color{blue}#1}}
\newenvironment{revtext}{\color{blue}}{}
"""

assert '\\newcommand{\\rev}' not in s, 'already applied'
a, b = s.index('\\title['), s.index('\\author*[1]')
s = s[:a] + TITLE + s[b:]
a, b = s.index('\\abstract{'), s.index('\\maketitle')
s = s[:a] + ABSTRACT + s[b:]
s = s.replace('\\usepackage{algpseudocode}\n', MACROS, 1)
p.write_text(s, encoding='utf-8')
print('ok')
