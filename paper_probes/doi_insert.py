"""Insert verified DOIs (from doi_lookup.py output) into refs.bib. Crossref DOIs only on an exact title match; arXiv
DOIs only when the doi.org handle resolves. carbonell1998mmr: Crossref matched the 2017 SIGIR Forum reprint, so the
original SIGIR '98 DOI (checked on Crossref) is used instead.

python -X utf8 paper_journal/probes/doi_insert.py paper_journal/latex/refs.bib <doi_candidates.json>
"""
import json
import re
import sys
from pathlib import Path

bib_path, cand = Path(sys.argv[1]), json.load(open(sys.argv[2], encoding='utf-8'))
OVERRIDE = {'carbonell1998mmr': '10.1145/290941.291025'}
dois = {k: OVERRIDE.get(k) or v.get('crossref_doi') or (v.get('arxiv_doi') if v.get('arxiv_resolves') is True else None)
        for k, v in cand.items()}
dois = {k: v for k, v in dois.items() if v}

s = bib_path.read_text(encoding='utf-8')
n = 0
for key, doi in dois.items():
    m = re.search(r'(@\w+\{' + re.escape(key) + r',.*?)(\s*,?\s*)\n\}', s, re.S)
    assert m, key
    assert not re.search(r'\bdoi\s*=', m.group(1), re.I), key
    s = s[:m.start()] + m.group(1) + f',\n  doi = {{{doi}}}\n}}' + s[m.end():]
    n += 1
bib_path.write_text(s, encoding='utf-8')
print(n, 'DOIs added')
