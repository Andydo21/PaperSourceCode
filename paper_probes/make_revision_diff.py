"""Marked-up view of the advisor revision: side-by-side HTML diff of the LaTeX source (stdlib difflib only).

  python -X utf8 paper_journal/probes/make_revision_diff.py

Writes paper_journal/latex/main_diff.html (old = main_before_advisor_revision.tex, new = main.tex) and
refs_diff.html. shortcut: source-level diff, not a rendered latexdiff PDF; use latexdiff once Perl's
Algorithm::Diff is installed for the MiKTeX script.
"""
import difflib
from pathlib import Path

L = Path(__file__).resolve().parents[1] / 'latex'


def diff(old, new, out, title):
    a = (L / old).read_text(encoding='utf-8').splitlines()
    b = (L / new).read_text(encoding='utf-8').splitlines()
    html = difflib.HtmlDiff(tabsize=2, wrapcolumn=110).make_file(a, b, old, new, context=True, numlines=2)
    html = html.replace('<title></title>', f'<title>{title}</title>')
    (L / out).write_text(html, encoding='utf-8')
    changed = sum(1 for t in difflib.ndiff(a, b) if t[:1] in '+-')
    print(f'{out}: {len(a)} -> {len(b)} lines, {changed} changed lines')
    assert changed > 0


if __name__ == '__main__':
    diff('main_before_advisor_revision.tex', 'main.tex', 'main_diff.html', 'main.tex revision diff')
    diff('refs_before_advisor_revision.bib', 'refs.bib', 'refs_diff.html', 'refs.bib revision diff')
