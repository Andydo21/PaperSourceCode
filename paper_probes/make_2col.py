"""Build latex/main_2col.tex, a two-column version laid out like the sample paper (vijaykeerthy26a: AISTATS/PMLR
style, Letter, Times, title between rules, authors side by side, abstract in the first column, uppercase section
heads, references before the appendix). Content comes from latex/main.tex unchanged, so edit main.tex and rerun.

python -X utf8 paper_journal/probes/make_2col.py
"""
import re
from pathlib import Path

L = Path(__file__).resolve().parents[1]/'latex'
s = (L/'main.tex').read_text(encoding='utf-8')


def group(text, start):
    """Text of the brace group that opens at text[start] == '{', and the index after it."""
    depth = 0
    for i in range(start, len(text)):
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        if depth == 0:
            return text[start+1:i], i+1
    raise ValueError('unbalanced')


def take(cmd):
    i = s.index(cmd)
    j = s.index('{', i + len(cmd) - 1) if not cmd.endswith('{') else i + len(cmd) - 1
    return group(s, j)[0]


title = take('\\title[HEP-RAG for Technical Document QA]{')
abstract = take('\\abstract{')
keywords = take('\\keywords{')
packages = s[s.index('\\usepackage{graphicx}'):s.index('\\begin{document}')]
body = s[s.index('\\maketitle') + len('\\maketitle'):s.index('\\end{document}')]

# references go before the appendix, as in the sample
bib = '\\bibliography{refs}'
assert body.count(bib) == 1 and body.count('\\begin{appendices}') == 1
body = body.replace(bib, '').replace('\\begin{appendices}', bib + '\n\n\\clearpage\n\\appendix\n').replace('\\end{appendices}', '')
# floats span both columns (tables and figures were sized for one wide column)
for env in ('table', 'figure', 'algorithm'):
    body = re.sub(r'\\(begin|end)\{' + env + r'\}', r'\\\1{' + env + '*}', body)

PRE = r"""%% Two-column version generated from main.tex by paper_journal/probes/make_2col.py -- do not edit by hand.
\documentclass[10pt,twocolumn,letterpaper]{article}
\usepackage[letterpaper,top=1in,bottom=1in,left=0.75in,right=0.75in,columnsep=0.25in]{geometry}
\usepackage{newtxtext}
\usepackage[numbers,sort&compress]{natbib}
\usepackage{titlesec}
\usepackage[hidelinks]{hyperref}
\titleformat{\section}{\large\bfseries}{\thesection}{1em}{\MakeUppercase}
\titleformat{\subsection}{\normalsize\bfseries}{\thesubsection}{1em}{}
\titleformat{\subsubsection}{\normalsize\bfseries}{\thesubsubsection}{1em}{}
\titlespacing*{\section}{0pt}{1.2ex plus .3ex}{0.8ex}
\setlength{\parindent}{0pt}\setlength{\parskip}{0.6ex}
% sn-jnl commands used in the body
\newcommand{\backmatter}{}
\newcommand{\bmhead}[1]{\paragraph*{#1}}
"""

FRONT = r"""
\begin{document}
\twocolumn[{
\begin{center}
\rule{\textwidth}{4pt}\\[10pt]
{\Large\bfseries __TITLE__\par}
\vspace{8pt}\rule{\textwidth}{1pt}\\[18pt]
\begin{tabular}{c@{\hspace{5em}}c}
\textbf{Dang An Do} & \textbf{Thi Thuy Quynh Dao} \\
Posts and Telecommunications Institute & Posts and Telecommunications Institute \\
of Technology (PTIT), Hanoi, Vietnam & of Technology (PTIT), Hanoi, Vietnam \\
\end{tabular}
\vspace{20pt}
\end{center}
}]
\begin{center}{\large\bfseries Abstract}\end{center}
\begin{quote}\small
__ABSTRACT__

\smallskip\textbf{Keywords:} __KEYWORDS__
\end{quote}
"""

out = (PRE + packages + FRONT.replace('__TITLE__', title).replace('__ABSTRACT__', abstract).replace('__KEYWORDS__', keywords)
       + '\\bibliographystyle{plainnat}\n' + body + '\\end{document}\n')
(L/'main_2col.tex').write_text(out, encoding='utf-8')
print('written', L/'main_2col.tex')
