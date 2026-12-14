"""HEP-RAG revision: Related Work. Adds a paragraph on context selection under a token budget (background of G4),
marks the cross-reference paragraph as background of a supporting component, and rewrites the closing paragraph so the
claims match the two contributions. References: liu2024lost, carbonell1998mmr (already in refs.bib), xu2023recomp and
jiang2024longllmlingua (added 2026-12-06, checked on arxiv.org/abs/2310.04408 and /2310.06839)."""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding='utf-8')
assert 'Context selection under a token budget' not in s, 'already applied'

BUDGET = r"""\begin{revtext}
\paragraph{Context selection under a token budget.} Adding more retrieved text does not make a generator use it well:
models use information at the start and end of a long context better than in the middle~\cite{liu2024lost}. One line of
work therefore shortens the context after retrieval, by extractive or abstractive compression of the retrieved
documents (RECOMP~\cite{xu2023recomp}) or by question-aware removal of tokens (LongLLMLingua~\cite{jiang2024longllmlingua});
another selects passages that are relevant but not redundant, as in maximal marginal relevance~\cite{carbonell1998mmr}.
Graph-based RAG systems add neighbors of retrieved nodes, but the graph RAG methods above do not bound this expansion by
the document structure. \texttt{G4} works at the level of whole source regions rather than tokens: it does not rewrite
the evidence, so every sentence the generator reads still carries its source ID, and it decides which graph neighbors to
add by heading scope and reranker relevance under a fixed token budget.
\end{revtext}

"""
a = s.index('\\paragraph{LLM-based evaluation.}')
s = s[:a] + BUDGET + s[a:]

old = s[s.index('Table~\\ref{tab:related} summarizes the differences.'):s.index('\\begin{table}[ht]\n\\caption{Comparison with related approaches.')]
NEW_CLOSE = r"""\begin{revtext}
Table~\ref{tab:related} summarizes the differences. We do not claim that combining existing components is new in
itself: the parts we reuse are listed in Table~\ref{tab:components}. The claims of this article are limited to the Pods
representation, the \texttt{G4} expansion policy and the measurements of each; the reference-linking component is part
of the pipeline that builds the graph and is evaluated separately in Appendix~\ref{app:reflinks}.
\end{revtext}

"""
s = s.replace(old, NEW_CLOSE, 1)
s = s.replace('\\paragraph{Cross-references.} SciFigAlign',
              '\\paragraph{Cross-references.} \\rev{This paragraph concerns the reference-linking component of the pipeline '
              '(Appendix~\\ref{app:reflinks}).} SciFigAlign', 1)
p.write_text(s, encoding='utf-8')
print('ok')
