"""Align the HEP-RAG paper with the sample paper (vijaykeerthy26a): a main-results table at the start of Results, a
cost table after the G4 results, and MMLongBench-Doc and the qualitative examples moved to the appendix with a short
summary left in Results. Numbers are copied from the existing tables/text of main.tex (sources in the % comments).

python -X utf8 paper_journal/probes/template_align.py
"""
from pathlib import Path

p = Path(__file__).resolve().parents[1]/'latex'/'main.tex'
s = p.read_text(encoding='utf-8')


def cut(start, end):
    """Remove s[start_marker : end_marker) and return it."""
    global s
    i, j = s.index(start), s.index(end)
    assert i < j
    block, s = s[i:j], s[:i] + s[j:]
    return block


# 1. move MMLongBench-Doc and the qualitative examples out of Results
mmlb = cut('\\subsection{Public benchmark generalization and component ablation on MMLongBench-Doc}',
           '\\subsection{Independent multi-LLM evaluation')
qual = cut('\\subsection{Qualitative examples and end-to-end walkthrough}',
           '%% ---------------------------------------------------------------------------------------------------------------\n\\section{Discussion}')


def to_appendix(block):
    return block.replace('\\subsection{', '\\section{', 1)


MAIN = r"""
\begin{revtext}
\paragraph{Main results.} Table~\ref{tab:main} collects the main comparison of each experiment; the subsections below
give the details. No difference between HEP-RAG and a baseline is significant at $p<0.05$.
\end{revtext}

% sources: tab:e3 and E3 Gemini paragraph (E3); tab:r3 (R3); tab:e6-adaptive (E6); tab:e1 (E1); tab:e5-unseen (E5); tab:mmlb-gen (MMLB)
\begin{table}[ht]
\caption{\rev{Main results.} Each row compares HEP-RAG (or one of its two components) with the strongest baseline of
that experiment under the same evidence and generator. Acc.: strict accuracy; $p$: exact two-sided McNemar test (sign
test for MMLongBench-Doc). Graders: H = human labels, L = blind LLM grading, A = automatic answer extractor.}\label{tab:main}
\centering\tiny\setlength{\tabcolsep}{2.5pt}
\begin{tabular}{@{}llllccc@{}}
\toprule
Experiment & Data ($n$) & Generator / grader & Comparison & Ours & Baseline & $p$ \\
\midrule
E3 end to end & DENSO (50) & Qwen 7B / H & Pods vs.\ flat-chunk RAG, equal budget & .460 & .340 & .263 \\
E3 end to end & DENSO (50) & Gemini lite / L & Pods vs.\ flat-chunk RAG, equal budget & .920 & .900 & 1.00 \\
E1 format & DENSO (50) & Qwen 7B / L & Pods vs.\ flat text, gold evidence & .620 & .560 & --- \\
E5 format & Datasheets (40) & Qwen 7B / H & Pods vs.\ Markdown + breadcrumb, gold & .850 & .825 & 1.00 \\
E5 format & Datasheets (40) & Qwen 7B / H & Pods vs.\ Markdown + breadcrumb, retrieved & .900 & .900 & 1.00 \\
\midrule
E6 expansion & DENSO (50) & --- & \texttt{G4} vs.\ \texttt{G2}: required-evidence recall & .950 & .952 & --- \\
E6 expansion & DENSO (50) & Qwen 7B / L & \texttt{G4} vs.\ \texttt{G2}, fixed seeds & .500 & .440 & ${\ge}.07$ \\
R3 end to end & DENSO (50) & Qwen 7B / L & HEP + \texttt{G4} vs.\ HEP typed one-hop & .44 & .44 & 1.00 \\
R3 end to end & DENSO (50) & Qwen 7B / L & HEP + \texttt{G4} vs.\ flat-chunk RAG & .44 & .40 & .815 \\
\midrule
MMLongBench-Doc & 17 docs (152) & Gemini lite / A & \texttt{full} vs.\ \texttt{no\_grid} & .331 & .352 & .774 \\
\bottomrule
\end{tabular}
\end{table}
"""

COST = r"""
\subsubsection{\rev{Computational cost}}\label{sec:res-cost}
% sources: tab:e3, tab:r3, E6 latency paragraph, E5 overall-result paragraph, E9 cost-of-confirmation paragraph
\begin{revtext}
Table~\ref{tab:cost} gathers the context size and time measured in the experiments above. \texttt{G4} reduces the
context but adds a reranker call; with the generator it saved time end to end in E6 because the generator read a
shorter prompt. Pods make the prompt longer than flat text at the same evidence. Times were measured on different
setups (Sect.~\ref{sec:res-r3}), so they are comparable only within a row group.
\end{revtext}

\begin{table}[ht]
\caption{\rev{Computational cost} collected from the experiments. Tokens are prompt tokens per question; times are
per question unless stated.}\label{tab:cost}
\centering\tiny\setlength{\tabcolsep}{3pt}
\begin{tabular}{@{}lllr@{}}
\toprule
Experiment & Item & Configuration & Value \\
\midrule
E3 / R3 & Mean prompt tokens & Pods, typed one-hop (F) / flat-chunk RAG (B) / Pods + \texttt{G4} (G) & 7{,}043 / 7{,}160 / 6{,}005 \\
R3 & Expansion time, mean (median) & F, production log & 671\,ms (396\,ms) \\
R3 & Expansion time, mean (median) & G, live reranker & 4{,}445\,ms (2{,}954\,ms) \\
\midrule
E6 & Mean evidence tokens, fixed seeds & \texttt{G2} / \texttt{G4} & 4.3k / 2.9k \\
E6 & Graph traversal & \texttt{G2} / \texttt{G4} & 6.3\,ms / 2.3\,ms \\
E6 & \texttt{G4} expansion (of which reranker HTTP call) & live reranker & 2{,}744\,ms (2{,}708\,ms) \\
E6 & Expansion with cached reranker logits & \texttt{G2} / \texttt{G4} & 264\,ms / 77\,ms \\
E6 & End to end with Qwen 7B, mean (median) & \texttt{G2} / \texttt{G4} & 21.2\,s (22.7\,s) / 15.0\,s (12.8\,s) \\
\midrule
E5 & Prompt length, Pods vs.\ flat OCR text & gold / retrieved evidence & 1.4$\times$ / 2.1$\times$ \\
\midrule
E9 & Reference linking, eight documents & linker / embeddings (local GPU) & 0.24\,s / 21.9\,s \\
E9 & Pair-wise confirmation, per run & 188 pairs, API time & 232.0\,s \\
E9 & Confirmation request, mean (P95) & \texttt{gemini-3.5-flash-lite} & 1.24\,s (1.66\,s) \\
\bottomrule
\end{tabular}
\end{table}
"""

MMLB_SUMMARY = r"""\subsection{\rev{Generalization to MMLongBench-Doc}}\label{sec:res-mmlb-summary}
\begin{revtext}
On a 152-question subset of MMLongBench-Doc (17 documents), the full pipeline is not better than its ablations: with
\texttt{gemini-3.5-flash-lite} the \texttt{full} and \texttt{no\_grid} arms reached 0.331 and 0.352 ($p=0.774$), and
changing the generator from Qwen2.5-VL-7B to Gemini raised accuracy from 0.242 to 0.331 ($p=0.047$). Most text-only
errors need a figure or chart (54 of 118). The bug fixes, the error decomposition, the image gating, the four-arm
ablation and the generator comparison are in Appendix~\ref{sec:res-mmlb}; qualitative examples and an end-to-end
walkthrough are in Appendix~\ref{sec:qualitative}.
\end{revtext}

"""

# main-results table right after the Results guide paragraph; also point the guide at the appendix
guide = 'generalization to MMLongBench-Doc (Sect.~\\ref{sec:res-mmlb})'
assert guide in s
s = s.replace(guide, 'generalization to MMLongBench-Doc (Sect.~\\ref{sec:res-mmlb-summary}), computational cost (Sect.~\\ref{sec:res-cost})')
anchor = '\\subsection{\\rev{Hierarchical Evidence Pods}}\\label{sec:res-pods}'
assert s.count(anchor) == 1
s = s.replace(anchor, MAIN.strip() + '\n\n' + anchor)

# cost subsection at the end of the G4 results, then the MMLB summary
e7 = '\\subsection{Independent multi-LLM evaluation'
assert s.count(e7) == 1
s = s.replace(e7, COST.strip() + '\n\n' + MMLB_SUMMARY + e7)

# appendix B and C
end = '\\end{appendices}'
assert s.count(end) == 1
s = s.replace(end, to_appendix(mmlb) + '\n' + to_appendix(qual) + '\n' + end)
p.write_text(s, encoding='utf-8')
print('ok', len(mmlb.splitlines()), 'MMLB lines,', len(qual.splitlines()), 'qualitative lines moved')
