"""E5-T3 (cross-reference test) ingest: only the useful pages, with page positions kept.

Useful pages = source + target pages of the cross-page references found by paper_journal/probes/e10_xref_scan.py
(pipeline-independent). Every other page is replaced by a blank page of the same size, so printed page numbers
("see ... on page 150") still point at the right page. ABB refs are sampled (seed fixed) to bound ingest time.
Same pipeline, settings and isolated company as E5 / E5-T2. Resumable via E5T3_ingest_log.json.

  python -m evaluation.runners.e5t3_ingest
"""
import csv
import hashlib
import json
import random
import time

from evaluation.runners import e5_ingest_unseen as e5  # sets up Django exactly as E5 did

import pymupdf  # noqa: E402
from django.core.files import File  # noqa: E402
from extraction.models import LayoutExtractionRun  # noqa: E402
from extraction.services.contract_pipeline_service import LayoutExtractionService  # noqa: E402
from webapp.models import Company, Contract  # noqa: E402
from webapp.services.contract_service import ContractService  # noqa: E402

T3 = e5.ROOT / 'research_evaluation_20261030' / 'runs' / 'E5T3'
DOCS, OUT = T3 / 'documents', T3 / 'documents_pages'
LOG = T3 / 'E5T3_ingest_log.json'
FILES = {'ABB_IRB120_Product_Manual_3HAC035728.pdf': ('IRB 120 Product Manual (ABB)', 45),  # (title, refs sampled; 0 = none, spec pages only)
         'Motoman_178958-1CD.pdf': ('MOTOMAN-GP12 Instructions (Yaskawa)', 0),
         # sibling manuals, same template, different values: tests document/version scope across models
         'Motoman_180704-1CD.pdf': ('MOTOMAN-GP25 Instructions (Yaskawa)', 0),
         'Motoman_191351-1CD.pdf': ('MOTOMAN-GP25-12 Instructions (Yaskawa)', 0)}
NOT_CONTENT = ('updated', 'added', 'new section', 'removed')  # revision-history entries, not content references
SPEC_MARKS = ('Repeatability', 'Allowable Moment')  # Motoman spec table: same rows across GP12/GP25/GP25-12, values differ


def spec_pages(fn):
    """Spec-table page and the page after it (the table may continue), for the model-scope questions."""
    if not fn.startswith('Motoman_'):
        return set()
    with pymupdf.open(DOCS / fn) as d:
        hits = {i + 1 for i, p in enumerate(d) if any(m in p.get_text() for m in SPEC_MARKS)}
        return hits | {h + 1 for h in hits if h < d.page_count}


def select():
    rows = [r for r in csv.DictReader((T3 / 'E5T3_xref_candidates.csv').open(encoding='utf-8-sig'))
            if r['file'] in FILES and r['cross_page'] == 'True' and not any(w in r['context'].lower() for w in NOT_CONTENT)]
    chosen = []
    for fn, (_, k) in FILES.items():
        mine = [r for r in rows if r['file'] == fn]
        chosen += [] if k == 0 else random.Random(20261128).sample(mine, k) if k and len(mine) > k else mine
    with (T3 / 'E5T3_selected_refs.csv').open('w', encoding='utf-8-sig', newline='') as f:  # ABB sample unchanged (seeded)
        w = csv.DictWriter(f, fieldnames=list(chosen[0])); w.writeheader(); w.writerows(chosen)
    return {fn: sorted({int(r['src_page']) for r in chosen if r['file'] == fn} | {int(r['target_page']) for r in chosen if r['file'] == fn}
                       | spec_pages(fn)) for fn in FILES}


def blank_out(fn, keep):
    OUT.mkdir(exist_ok=True)
    with pymupdf.open(DOCS / fn) as src, pymupdf.open() as out:
        for i, page in enumerate(src, 1):
            if i in keep:
                out.insert_pdf(src, from_page=i - 1, to_page=i - 1)
            else:
                out.new_page(width=page.rect.width, height=page.rect.height)
        assert out.page_count == src.page_count
        out.save(OUT / fn)
    return hashlib.sha256((OUT / fn).read_bytes()).hexdigest()


def main():
    pages = select()
    company, _ = Company.objects.get_or_create(company_name='E5 Unseen Tables (local)', defaults=dict(tax_code='E5-UNSEEN'))
    service, extractor = ContractService(), LayoutExtractionService()
    done = json.loads(LOG.read_text(encoding='utf-8')) if LOG.exists() else {}
    for fn, (title, _) in FILES.items():
        code = 'E5T3-' + fn[:-4].upper().replace('_', '-')[:38] + ('-PS' if spec_pages(fn) else '-P')  # -PS: new page set incl. spec table
        sha = blank_out(fn, set(pages[fn]))
        entry = dict(document_id=code, file=fn, kept_pages=pages[fn], n_kept=len(pages[fn]), sha256=sha, page_positions='kept (blank pages)')
        contract = Contract.objects.filter(contract_code=code).first()
        run = LayoutExtractionRun.objects.filter(version__contract=contract, status='COMPLETED').order_by('-id').first() if contract else None
        started = time.perf_counter()
        try:
            if run is None:
                if contract is None:
                    with (OUT / fn).open('rb') as handle:
                        contract = service.create_and_analyze_contract(code, title, 'technical', None, None, None, file_obj=File(handle, name=fn))
                if contract.company_id != company.id:
                    contract.company = company
                    contract.save(update_fields=['company'])
                run = extractor.extract_version(contract.latest_version, defer_colpali=True)
            st = run.structure or {}
            entry.update(status=run.status, run_id=run.id, version_id=run.version_id, leaves=len(st.get('leaves') or []),
                         graph=(st.get('graph_index') or {}).get('status'))
        except Exception as error:  # keep going; the log records the failure
            entry.update(status='FAILED', error=f'{type(error).__name__}: {error}'[:400])
        entry['seconds'] = round(time.perf_counter() - started, 1)
        done[code] = entry
        LOG.write_text(json.dumps(done, ensure_ascii=False, indent=2), encoding='utf-8')
        print(code, json.dumps({k: v for k, v in entry.items() if k != 'kept_pages'}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
