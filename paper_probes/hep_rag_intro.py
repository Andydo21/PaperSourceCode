"""HEP-RAG revision: rewrite the Introduction from 'We take a structure-as-text approach.' to the end of the section.
Numbers: E3/E7 (final232/E7_final_report.md), E6 (runs/E6/E6_summary.csv), R3 (runs/R3/R3_summary.csv,
R3_per_question.csv; FINDINGS_2026-12-06 §3-§5), E6 latency (FINDINGS / final_conclusions.csv), MMLB (tab:mmlb-*)."""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding='utf-8')

NEW = r"""\begin{revtext}
We study this question with HEP-RAG, a structure-preserving RAG framework. Layout, table and cross-reference analysis is
done once offline with existing models, and its output is stored as a source-grounded graph per document. At question
time, two components decide what the generator reads and how it reads it. The article makes two method contributions
and one empirical contribution:
\begin{enumerate}
\item \textbf{Hierarchical Evidence Pods} (Sect.~\ref{sec:pods}), an evidence representation that groups retrieved
regions by document and heading scope, renders validated table grids with their header rows and merged cells, and keeps
the source of every region. We compare Pods with flat text, a header-path baseline and Markdown with a heading
breadcrumb at fixed evidence (E1, E5), and with flat-chunk RAG at an equal evidence budget (E3).
\item \textbf{Adaptive scope-aware graph expansion} (\texttt{G4}, Sect.~\ref{sec:g4}), which adds graph neighbors of the
retrieved seeds inside their heading scope first and admits neighbors from other sections only through a reranker gate,
all under a token budget. We evaluate it with fixed seeds against four other expansion policies (E6), and inside the
end-to-end pipeline against the typed one-hop expansion used so far and against flat-chunk RAG (R3).
\item \textbf{An empirical study} on three benchmarks: 50 questions on technical manuals, 60 questions on unseen
industrial datasheets (40 held-out test questions), and a 152-question subset of
MMLongBench-Doc~\cite{ma2024mmlongbenchdoc}. Answers are graded by humans and by two blind LLM graders from different
vendors with a deterministic check (E7), and every comparison is paired, with exact McNemar tests and bootstrap
confidence intervals.
\end{enumerate}

The results are mixed, and we report them as such. On the technical manuals, Pods answered more questions correctly than
flat chunks at an equal budget under human grading (0.460 vs.\ 0.340), but the paired difference is not significant
($p=0.263$; 95\% bootstrap interval of the difference $[-0.06, 0.30]$). On the unseen datasheets, Pods tied Markdown with
a breadcrumb, and a header-path baseline was better on merged-cell tables. With fixed seeds, \texttt{G4} kept the
required-evidence recall of unrestricted one-hop expansion (0.950 vs.\ 0.952) with 36.6\% fewer sources and 32.3\%
fewer tokens. Inside the full pipeline, it matched the accuracy of typed one-hop expansion (0.44 vs.\ 0.44, LLM-graded,
$p=1.0$) and kept its recall (0.963 vs.\ 0.955) with 19.7\% fewer prompt tokens, at the cost of about 3.8\,s more
expansion time per question, which is spent mostly in the reranker gate. Across the benchmarks, the generator had a
larger effect on accuracy than the evidence format.

\emph{Relation to our conference paper.} This article extends our conference paper
[TODO: cite the published conference version], which introduced the pipeline and the Pods serialization, evaluated the
production flow on the 50 technical-manual questions with one LLM-assisted grader, compared it with flat-chunk RAG at the
evidence level only, and reported the format, expansion and visual-input ablations as worked examples on four or five
questions. The new material is: the adaptive expansion policy \texttt{G4}, which replaces the strict scope-aware mode of
the conference paper, with its evaluation on all 50 questions (E6) and inside the end-to-end pipeline (R3); the format
ablation on all 50 questions by structural stratum (E1); the answer-level comparison with flat-chunk RAG (E3); the
benchmark of unseen datasheets (E5); the cross-domain study on MMLongBench-Doc; human grading by two annotators and the
two-grader protocol (E7); and confidence intervals for all paired comparisons. The
reference-linking component of the pipeline and its evaluation (E9) are summarized in Appendix~\ref{app:reflinks}.

The rest of the article is organized as follows. Section~\ref{sec:related} reviews related work,
Section~\ref{sec:system} describes HEP-RAG with its two components, Section~\ref{sec:setup} the data, baselines and
grading, Section~\ref{sec:results} the results, Section~\ref{sec:discussion} discusses them with the limitations, and
Section~\ref{sec:conclusion} concludes.
\end{revtext}

"""

a = s.index('We take a structure-as-text approach.')
b = s.index('%% ----', a)
s = s[:a] + NEW + s[b:]
p.write_text(s, encoding='utf-8')
print('ok')
