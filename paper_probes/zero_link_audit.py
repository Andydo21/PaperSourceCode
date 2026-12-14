"""For documents with 0 stored reference links: pointer-like phrases in the source PDF (for reading, not extraction) and
footnote blocks found by layout. Usage (from MultiModelAndExtract): $PY -X utf8 ../paper_journal/probes/zero_link_audit.py MMLB-02 ..."""
import json, os, re, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd())); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
import pymupdf
from extraction.models import LayoutExtractionRun
BASE = 'research_evaluation_20261030/benchmark/mmlongbench_doc/'
docs = json.load(open(BASE + 'subset_manifest.json', encoding='utf-8'))['documents']
POINTER = re.compile(r"[^.]{0,60}\b(?:see|shown (?:in|below|above)|as (?:shown|noted|discussed)|(?:chart|table|figure|graph|slide|page)s? (?:below|above)|(?:following|next|previous) (?:chart|table|figure|page|slide|section)|appendix|methodology|chapter \d|page \d+)\b[^.]{0,60}", re.I)
for code in sys.argv[1:]:
    pdf = pymupdf.open(BASE + 'documents/' + docs[int(code.split('-')[1]) - 1])
    hits = [(i, m.group().replace('\n', ' ').strip()) for i, p in enumerate(pdf, 1) for m in POINTER.finditer(p.get_text())]
    run = LayoutExtractionRun.objects.filter(version__contract__contract_code=code, status='COMPLETED').latest('id')
    footnotes = sum(1 for l in run.structure['leaves'] if l.get('layout_type') == 'footnote')
    print(f'== {code}: {len(hits)} pointer-like phrases, {footnotes} footnote blocks')
    for page, text in hits[:12]:
        print(f'   p{page}: {text[:150]}')
