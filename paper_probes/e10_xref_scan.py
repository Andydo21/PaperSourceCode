"""E10 page selection, independent of the pipeline: find cross-references whose target sits on another page.

Text comes from PyMuPDF only (no Surya, no pipeline graph). A reference is a phrase such as "see chapter 3.2",
"refer to Table 4", "(Fig. 3-1)"; its target is the caption/heading line that starts with the same id. TOC pages
(many dotted leaders) are excluded as targets. Test-set tooling only, not system logic.

  python -I paper_journal/probes/e10_xref_scan.py <pdf_dir> <out.csv>
"""
import csv
import re
import sys
from pathlib import Path

import pymupdf

KIND = r'(?P<kind>sections?|chapters?|tables?|tab\.|figures?|fig\.)'
ID = r'(?P<id>\d+(?:[.\-]\d+)*)'
REF = re.compile(r'(?i)\b(?:see|refer to|described in|shown in|listed in|given in|according to|in|as per|cf\.)\s+(?:the\s+)?'
                 + KIND + r'\s*' + ID)
PAGE = re.compile(r'(?i)\bon page (?P<id>\d+)')
EXTERNAL = re.compile(r'(?i)manual no|instructions? \(|\bin (?:the )?[A-Z0-9-]{3,} (?:instructions|manual)|product manual,|operating manual,')
NORM = {'section': 'S', 'sections': 'S', 'chapter': 'S', 'chapters': 'S', 'table': 'T', 'tables': 'T', 'tab.': 'T',
        'figure': 'F', 'figures': 'F', 'fig.': 'F'}


def targets(doc):
    found = {}
    for pno, page in enumerate(doc, 1):
        text = page.get_text()
        if text.count('....') > 8:  # table of contents
            continue
        for line in text.splitlines():
            s = line.strip()
            m = re.match(r'(?i)(table|tab\.|figure|fig\.)\s*(\d+(?:[.\-]\d+)*)\b', s)
            if m:
                found.setdefault(('T' if m.group(1).lower().startswith('tab') else 'F', m.group(2)), pno)
                continue
            m = re.match(r'(\d+(?:\.\d+)+|\d+)\s+[A-Z][A-Za-z]', s)  # numbered heading "3.2 Installation"
            if m and len(s) < 90:
                found.setdefault(('S', m.group(1)), pno)
    return found


def main(pdf_dir, out):
    rows = []
    for pdf in sorted(Path(pdf_dir).glob('*.pdf')):
        with pymupdf.open(pdf) as doc:
            tgt = targets(doc)
            for pno, page in enumerate(doc, 1):
                text = ' '.join(page.get_text().split())
                if text.count('....') > 8:
                    continue
                if text.count('has been updated') + text.count('added') > 3 and text.count('on page') > 5:  # revision history lists changes
                    continue
                labels = {doc[i].get_label() or str(i + 1): i + 1 for i in range(doc.page_count)}
                hits = [(m, NORM[m.group('kind').lower()]) for m in REF.finditer(text)] + [(m, 'P') for m in PAGE.finditer(text)]
                for m, kind in hits:
                    rid = m.group('id').rstrip('.-')
                    tp = labels.get(rid) if kind == 'P' else tgt.get((kind, rid))
                    ctx = text[max(0, m.start() - 120):m.end() + 80]
                    external = bool(EXTERNAL.search(text[m.start():m.end() + 80]))
                    rows.append(dict(file=pdf.name, src_page=pno, kind=kind, ref_id=rid, target_page=tp or '',
                                     external=external, cross_page=bool(tp and tp != pno and not external), context=ctx))
    with open(out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    by = {}
    for r in rows:
        b = by.setdefault(r['file'], dict(refs=0, resolved=0, cross=0, src=set(), tgt=set()))
        b['refs'] += 1; b['resolved'] += bool(r['target_page']); b['cross'] += r['cross_page']
        if r['cross_page']:
            b['src'].add(r['src_page']); b['tgt'].add(r['target_page'])
    for f, b in by.items():
        print(f, {k: (len(v) if isinstance(v, set) else v) for k, v in b.items()})


if __name__ == '__main__':
    main(*sys.argv[1:3])
