"""Switch revision marks in latex/main.tex from blue text to yellow (soul \\hl inline, tcolorbox for passages)."""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / 'latex' / 'main.tex'
s = p.read_text(encoding='utf-8')
old = r"""\newcommand{\rev}[1]{{\color{blue}#1}}
\newenvironment{revtext}{\color{blue}}{}"""
new = r"""\usepackage{soul}
\usepackage[breakable]{tcolorbox}
\sethlcolor{yellow}
\soulregister{\cite}{7}\soulregister{\ref}{7}\soulregister{\texttt}{1}\soulregister{\emph}{1}
% Revision marks for the advisor: short edits highlighted, long passages on a yellow background.
\DeclareRobustCommand{\rev}[1]{\hl{#1}}
\newenvironment{revtext}{\begin{tcolorbox}[breakable,colback=yellow!35,colframe=yellow!35,boxrule=0pt,arc=0pt,
  left=2pt,right=2pt,top=2pt,bottom=2pt,before skip=4pt,after skip=4pt]}{\end{tcolorbox}}"""
assert old in s
s = s.replace(old, new)
# the R3 table is a float and cannot sit inside a tcolorbox: close the box around it and shade the tabular instead
t0 = s.index('\\begin{table}[ht]\n\\caption{R3:')
t1 = s.index('\\end{table}', t0) + len('\\end{table}')
tab = s[t0:t1].replace('\\begin{tabular}', '\\colorbox{yellow!35}{\\begin{tabular}').replace('\\end{tabular}', '\\end{tabular}}')
s = s[:t0] + '\\end{revtext}\n' + tab + '\n\\begin{revtext}' + s[t1:]
p.write_text(s, encoding='utf-8')
print('ok')
