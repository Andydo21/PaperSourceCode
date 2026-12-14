"""HEP-RAG revision: Discussion and Conclusion. Numbers: R3 (FINDINGS_2026-12-06 §3-§5), E3/E7, E6, E9 (unchanged)."""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding='utf-8')
assert 'Inside the end-to-end pipeline (R3)' not in s, 'already applied'

# 1. G4 discussion: add R3
old = r"""question, but generation time grows with prompt length, so the 32\% shorter prompt made end-to-end answering about
6\,s faster on our setup."""
assert old in s
s = s.replace(old, old + r"""
\rev{Inside the end-to-end pipeline (R3) the picture is the same: \texttt{G4} matched the accuracy of the typed one-hop
expansion (0.44 vs.\ 0.44) and its recall (0.963 vs.\ 0.955) with 19.7\% fewer prompt tokens. Its higher leakage
count (6 vs.\ 3 questions) does not come from the expansion: one question had no required evidence in any arm, and in
the two others the evidence was complete and the generator misread it.}""", 1)

# 2. move the E9 discussion paragraph to the end of Appendix A
a = s.index('\\paragraph{Why regular expressions beat GLiNER2 in E9.}')
b = s.index('\\paragraph{Effects of the generator, OCR, table extraction and grading.}')
e9 = s[a:b]
s = s[:a] + s[b:]
s = s.replace('\\end{appendices}', '\\subsection{\\rev{Discussion}}\n\n' + e9 + '\\end{appendices}', 1)

# 3. limitation on G4
old = r"""(5)~\emph{Status of \texttt{G4}.} The adaptive policy was evaluated only in E6; E3, the live DENSO run and
MMLongBench-Doc use the typed-gate expansion of Sect.~\ref{sec:retrieval}."""
assert old in s
s = s.replace(old, r"""(5)~\emph{Status of \texttt{G4}.} \rev{The adaptive policy was evaluated with fixed seeds (E6) and inside the
end-to-end pipeline on the 50 DENSO questions with one generator (R3); the R3 answers were graded by one LLM and have no
human labels. E3, the live DENSO run and MMLongBench-Doc use the typed-gate expansion of
Sect.~\ref{sec:retrieval}.}""", 1)

# 4. Conclusion
a = s.index('\\section{Conclusion}\\label{sec:conclusion}')
b = s.index('\\backmatter')
s = s[:a] + r"""\section{Conclusion}\label{sec:conclusion}

\begin{revtext}
We presented HEP-RAG, a structure-preserving RAG framework for technical documents, and studied its two components:
Hierarchical Evidence Pods, which decide how retrieved evidence is shown to the generator, and adaptive scope-aware
graph expansion, which decides which graph neighbors are added under a token budget. No answer-level difference in
this article is statistically significant, so the findings concern where effects appear and why, not a proven gain.

Pods were ahead of flat chunks at an equal budget on the technical manuals (human-graded 0.460 vs.\ 0.340, $p=0.263$)
and tied Markdown with a heading breadcrumb on unseen single-table lookups while using more tokens; on merged-cell
tables a header-path format that repeats row-group labels did better. A pod helps when the answer needs a binding
outside the cell text, such as a footnote, a condition or a section scope.

Adaptive expansion kept the evidence recall of one-hop expansion with fewer sources and tokens, both with fixed seeds
(36.6\% fewer sources, 32.3\% fewer tokens) and inside the end-to-end pipeline (19.7\% fewer prompt tokens at equal
accuracy). Its benefit is context cost, not accuracy, because the remaining errors are bindings misread inside relevant
evidence; its price is the latency of the reranker gate.

Two further findings concern evaluation. Self-graded accuracy should not be reported, and two blind graders from
different vendors with a deterministic check agreed with human labels at $\kappa=0.857$. Where we changed the generator
(E3, E6, MMLongBench-Doc), it had a larger effect than any format or expansion change. Future work will render
row-group labels inside pod grids, make \texttt{G4} the default expansion with a cheaper relevance gate, add human
labels for the end-to-end expansion comparison, and repeat the comparisons with larger question sets and several
generators.
\end{revtext}

""" + s[b:]
p.write_text(s, encoding='utf-8')
print('ok')
