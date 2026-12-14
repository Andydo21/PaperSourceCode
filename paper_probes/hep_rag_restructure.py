"""HEP-RAG revision: reorganize Method and Results around the two contributions; add R3; move reference linking to
Appendix A. Blocks are moved whole (text unchanged) except the headings, the G4 status paragraph and the new R3
subsection. R3 numbers: runs/R3/R3_summary.csv, R3_per_question.csv (FINDINGS_2026-12-06 §3-§5)."""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding='utf-8')
assert 'label{app:reflinks}' not in s, 'already applied'


def cut(text, start, end):
    a = text.index(start)
    b = text.index(end, a)
    return text[:a], text[a:b], text[b:]


# ---- Method: move the reference-link subsection out, add a reading guide, update the G4 status paragraph
head, ref_method, tail = cut(s, '\\subsection{Reference links}\\label{sec:reflinks}', '\\subsection{Per-document graph model')
s = head + tail
s = s.replace('\\section{Proposed method}\\label{sec:system}\n', r"""\section{Proposed method}\label{sec:system}

\begin{revtext}
HEP-RAG has four parts. The first three build the evidence and find it: offline extraction with table hardening
(Sect.~\ref{sec:extraction}), a per-document graph (Sect.~\ref{sec:graph-model}) and retrieval
(Sect.~\ref{sec:retrieval}). They reuse existing models and are described briefly. The two contributions of this
article decide how the retrieved evidence is shown to the generator, \emph{Hierarchical Evidence Pods}
(Sect.~\ref{sec:pods}), and which graph neighbors are added to it, \emph{adaptive scope-aware graph expansion}
(Sect.~\ref{sec:g4}). The reference links used by the graph are described in Appendix~\ref{app:reflinks}.
\end{revtext}
""", 1)
s = s.replace('\\subsection{Offline extraction and table cell hardening}\n',
              '\\subsection{Offline extraction and table cell hardening}\\label{sec:extraction}\n', 1)
s = s.replace('\\subsection{Hierarchical Evidence Pods}\\label{sec:pods}',
              '\\subsection{\\rev{Contribution 1:} Hierarchical Evidence Pods}\\label{sec:pods}', 1)
s = s.replace('\\subsection{Adaptive scope-aware graph expansion (G4)}\\label{sec:g4}',
              '\\subsection{\\rev{Contribution 2:} Adaptive scope-aware graph expansion (G4)}\\label{sec:g4}', 1)
a = s.index('\\paragraph{Status of \\texttt{G4}.}')
b = s.index('%% ----', a)
s = s[:a] + r"""\paragraph{Status of \texttt{G4}.} \rev{\texttt{G4} is evaluated with fixed seeds on frozen retrieval outputs (E6)
and inside the end-to-end pipeline, where it replaces the typed one-hop expansion of Sect.~\ref{sec:retrieval} on the
seeds that production retrieval selected (R3, Sect.~\ref{sec:res-r3}). It is not yet the default expansion of the
production system, so the E3, live DENSO and MMLongBench-Doc results use the typed-gate expansion. In E6 and R3 no
confirmer is attached, so \texttt{G4} admits no \texttt{REFERENCES\_UNCERTAIN} target there.}

""" + s[b:]

# ---- Results: cut the blocks
head, ref_res, tail = cut(s, '\\subsection{Reference links}\\label{sec:res-ref}', '\\subsection{Evidence format by stratum (E1)}')
_, e1, tail = cut(tail, '\\subsection{Evidence format by stratum (E1)}', '\\subsection{Unseen hierarchical-table benchmark (E5)}')
_, e5, tail = cut(tail, '\\subsection{Unseen hierarchical-table benchmark (E5)}', '\\subsection{Independent multi-LLM evaluation')
_, e7, tail = cut(tail, '\\subsection{Independent multi-LLM evaluation', '\\subsection{Graph expansion (E2) and flat-chunk RAG comparison (E3)}')
_, e2e6, tail = cut(tail, '\\subsection{Graph expansion (E2) and flat-chunk RAG comparison (E3)}', '% FINDINGS_2026-11-25 §52-§53')
_, e3, tail = cut(tail, '% FINDINGS_2026-11-25 §52-§53', '\\subsection{Public benchmark generalization')
_, mmlb, tail = cut(tail, '\\subsection{Public benchmark generalization', '\\subsection{Qualitative examples')
d = tail.index('\\section{Discussion}')
d = tail.rindex('%% ----', 0, d)
qual, rest = tail[:d], tail[d:]

e1 = e1.replace('\\subsection{Evidence format by stratum (E1)}', '\\subsubsection{Evidence format by stratum (E1)}', 1)
e5 = e5.replace('\\subsection{Unseen hierarchical-table benchmark (E5)}', '\\subsubsection{Unseen hierarchical-table benchmark (E5)}', 1)
e2e6 = e2e6.replace('\\subsection{Graph expansion (E2) and flat-chunk RAG comparison (E3)}',
                    '\\subsubsection{\\rev{Expansion policies with fixed seeds (E2, E6)}}', 1)
e3 = '\\subsubsection{\\rev{Comparison with flat-chunk RAG at an equal budget (E3)}}\\label{sec:res-e3}\n' + e3

R3 = r"""\subsubsection{\rev{G4 in the end-to-end pipeline (R3)}}\label{sec:res-r3}
% runs/R3/{R3_summary.csv, R3_per_question.csv, R3_evidence.jsonl, R3_blind_grades.json}; FINDINGS_2026-12-06 §3-§5
\begin{revtext}
E6 fixes the seeds (the top three of a frozen retrieval) and the budget (6{,}000 tokens). R3 asks whether \texttt{G4}
keeps its behavior inside the pipeline of E3. The seeds are the regions that production retrieval selected for each
question (338 seeds, 6.8 per question), \texttt{G4} expands them with the live reranker gate instead of the typed one-hop
expansion, the budget is the evidence-token count of arm F for that question, and the evidence is serialized as Pods
with the E3 prompt and answer schema. We compare three arms: F, HEP with the current typed expansion (the E3 answers);
B, flat-chunk RAG at the same budget (the E3 answers); and G, HEP with \texttt{G4}, generated by the same
Qwen2.5-VL-7B-AWQ at temperature 0. To keep the arms on one grader, all 123 distinct answers of the three arms were
graded again in one shuffled blind pass with the E6 rubric (\texttt{gemini-3.5-flash-lite}); the three F generation
failures of E3 count as incorrect. Table~\ref{tab:r3} gives the results.

\begin{table}[ht]
\caption{R3: \texttt{G4} inside the end-to-end pipeline (50 DENSO questions, Qwen2.5-VL-7B-AWQ, one blind LLM grading
pass for all arms). Acc.: strict accuracy with 95\% bootstrap interval; Leak: share of questions with at least one
leaked claim; Recall: required-evidence recall; Src.\ and Tok.: mean sources and prompt tokens per answered question
(F: 47 answered); Exp.: expansion time per question, mean / median, taken from the production log for F and measured
with the live reranker for G, so the two are not measured under the same conditions.}\label{tab:r3}
\centering\scriptsize
\begin{tabular}{@{}lccccccc@{}}
\toprule
Arm & Acc. & 95\% CI & Leak & Recall & Src. & Tok. & Exp.\ (ms) \\
\midrule
F: HEP, typed one-hop & 0.44 & [0.30, 0.58] & 0.06 & 0.955 & 29.7 & 7{,}043 & 671 / 396 \\
B: flat-chunk RAG & 0.40 & [0.28, 0.54] & 0.10 & 0.915 & 26.8 & 7{,}160 & --- \\
G: HEP + \texttt{G4} & 0.44 & [0.30, 0.58] & 0.12 & 0.963 & 25.3 & 6{,}005 & 4{,}445 / 2{,}954 \\
\bottomrule
\end{tabular}
\end{table}

\emph{Accuracy and recall.} G and F answered the same number of questions correctly (4 vs.\ 4 discordant pairs, exact
McNemar $p=1.0$), and both were ahead of B without a significant difference (10 vs.\ 8, $p=0.81$ each). Recall was
higher for G than for F on 2 questions and lower on 1.

\emph{Context.} On the 47 questions that both F and G answered, G used 19.7\% fewer prompt tokens (5{,}656 vs.\
7{,}043) and 18.8\% fewer sources (24.1 vs.\ 29.7). The saving is smaller than in E6 (32.3\% of tokens against
unrestricted one-hop expansion) because the production typed expansion is already restricted by edge type.

\emph{Leakage.} G leaked on 6 questions and F on 3. The three F questions (\texttt{P044}, \texttt{P049}, \texttt{P050})
also leak under G. Of the three others, \texttt{P009} has a required-evidence recall of 0 in all three arms, a retrieval
failure; \texttt{P019} and \texttt{P026} have recall 1 under both F and G, and the G answers name the wrong mechanism or
measuring points, a generator error. We found no case in which \texttt{G4} added out-of-scope evidence that the answer
then used; with $n=50$ the difference is not tested.

\emph{Latency.} \texttt{G4} expansion took 4.4\,s per question on average, about 3.8\,s more than the logged typed
expansion; in the E6 latency audit almost all of this time was the reranker call. Generation times are not compared,
because G was generated in a different session of the cloud GPU than F and B.

\emph{Grader.} In this grading pass F and B scored 0.44 and 0.40; the E3 pass scored them 0.46 and 0.40. We therefore
compare arms only within one pass. R3 has no human labels.
\end{revtext}

"""

new_results = (head
               + '\\begin{revtext}\nThe results are grouped by contribution: Pods (Sect.~\\ref{sec:res-pods}), adaptive expansion '
                 '(Sect.~\\ref{sec:res-g4}), generalization to MMLongBench-Doc (Sect.~\\ref{sec:res-mmlb}) and the reliability '
                 'of the grading (Sect.~\\ref{sec:res-e7}). Reference-linking results are in Appendix~\\ref{app:reflinks}.\n'
                 '\\end{revtext}\n\n'
               + '\\subsection{\\rev{Hierarchical Evidence Pods}}\\label{sec:res-pods}\n\n' + e1 + e3 + e5
               + '\\subsection{\\rev{Adaptive scope-aware graph expansion}}\\label{sec:res-g4}\n\n' + e2e6 + R3
               + mmlb + e7 + qual + rest)
s = new_results

APPENDIX = ('\\begin{appendices}\n\n\\section{\\rev{Reference linking}}\\label{app:reflinks}\n\n'
            '\\rev{This appendix describes the reference-linking component that adds reference edges to the graph '
            '(Sect.~\\ref{sec:graph-model}) and reports its evaluation.}\n\n'
            + ref_method + ref_res + '\\end{appendices}\n\n')
s = s.replace('\\bibliography{refs}', APPENDIX + '\\bibliography{refs}', 1)
p.write_text(s, encoding='utf-8')
print('ok', len(s))
