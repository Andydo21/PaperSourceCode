"""Find DOIs for refs.bib entries: Crossref title search for published papers, doi.org handle check for arXiv DOIs.
Prints candidates only; a DOI is accepted when the Crossref title matches the bib title (normalized) or the arXiv
handle resolves.  python -X utf8 paper_journal/probes/doi_lookup.py paper_journal/latex/refs.bib > doi_candidates.json
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request

UA = {'User-Agent': 'doi-lookup-script/1.0'}
# venues that do not issue DOIs (NeurIPS, ICLR) or entries with no DOI yet
NO_DOI = ('Neural Information Processing', 'Learning Representations', 'INISCOM')


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.load(r)


def norm(t):
    return re.sub(r'[^a-z0-9]', '', re.sub(r'\\[a-z]+|[{}]', '', t.lower()))


bib = open(sys.argv[1], encoding='utf-8').read()
out = {}
for m in re.finditer(r'@(\w+)\{([^,]+),(.*?)\n\}', bib, re.S):
    typ, key, body = m.groups()
    if re.search(r'\bdoi\s*=', body, re.I):
        continue
    title = re.search(r'title\s*=\s*\{(.+?)\},?\s*\n', body, re.S)
    title = re.sub(r'\s+', ' ', title.group(1)) if title else ''
    venue = (re.search(r'(?:journal|booktitle)\s*=\s*\{(.+?)\}', body, re.S) or [None, ''])[1]
    arx = re.search(r'(\d{4}\.\d{4,5})', body)
    res = dict(title=title, venue=venue[:60])
    if venue and not any(v in venue for v in NO_DOI) and 'arXiv' not in venue:
        try:
            q = urllib.parse.quote(title)
            items = get(f'https://api.crossref.org/works?query.bibliographic={q}&rows=3')['message']['items']
            for it in items:
                ct = (it.get('title') or [''])[0]
                if norm(ct) == norm(title):
                    res.update(crossref_doi=it['DOI'], crossref_title=ct)
                    break
            else:
                res['crossref_top'] = [((it.get('title') or [''])[0], it['DOI']) for it in items]
        except Exception as e:
            res['crossref_error'] = str(e)
        time.sleep(1)
    if arx and 'crossref_doi' not in res and not any(v in venue for v in NO_DOI if v != 'INISCOM'):
        doi = f'10.48550/arXiv.{arx.group(1)}'
        try:
            ok = get(f'https://doi.org/api/handles/{doi}').get('responseCode') == 1
        except Exception as e:
            ok = f'error {e}'
        res.update(arxiv_doi=doi, arxiv_resolves=ok)
        time.sleep(0.5)
    out[key] = res
print(json.dumps(out, ensure_ascii=False, indent=1))
