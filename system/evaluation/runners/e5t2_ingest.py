"""Ingest the 11 E5-T2 PDFs (runs/E5/documents_extra) with the same pipeline and settings as E5
(see e5_ingest_unseen.py), into the same isolated company. Resumable via runs/E5T2/E5T2_ingest_log.json.
Unlike e5_ingest_unseen it never moves files."""
import json
import time

from evaluation.runners import e5_ingest_unseen as e5  # sets up Django exactly as E5 did

from django.core.files import File  # noqa: E402
from extraction.models import LayoutExtractionRun  # noqa: E402
from extraction.services.contract_pipeline_service import LayoutExtractionService  # noqa: E402
from webapp.models import Company, Contract  # noqa: E402
from webapp.services.contract_service import ContractService  # noqa: E402

DOC_DIR = e5.E5_DIR / 'documents_extra'
T2_DIR = e5.ROOT / 'research_evaluation_20261030' / 'runs' / 'E5T2'
LOG_JSON = T2_DIR / 'E5T2_ingest_log.json'
PAGE_DIR = T2_DIR / 'documents_pages'  # question pages only (PROTOCOL deviation 2026-11-28); page_map.json maps back
PAGE_MAP = PAGE_DIR / 'page_map.json'


def make_page_subsets():
    """Cut each not-yet-ingested PDF down to the pages that carry a draft in the review sheet."""
    import hashlib
    import openpyxl
    import pymupdf
    ws = openpyxl.load_workbook(T2_DIR / 'E5T2_review_annotator_1.xlsx', read_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    h = rows[0]
    need = {}
    for r in rows[1:]:
        need.setdefault(r[h.index('file')], set()).add(int(r[h.index('page')]))
    done = json.loads(LOG_JSON.read_text(encoding='utf-8')) if LOG_JSON.exists() else {}
    full_done = {e['file'] for e in done.values() if e.get('status') == 'COMPLETED' and not e.get('page_subset')}
    PAGE_DIR.mkdir(exist_ok=True)
    pmap = {}
    for fn, pages in sorted(need.items()):
        if fn in full_done:
            continue
        pages = sorted(pages)
        with pymupdf.open(DOC_DIR / fn) as src, pymupdf.open() as out:
            for p in pages:
                out.insert_pdf(src, from_page=p - 1, to_page=p - 1)
            out.save(PAGE_DIR / fn)
        pmap[fn] = dict(original_pages=pages, sha256=hashlib.sha256((PAGE_DIR / fn).read_bytes()).hexdigest()[:12])
    PAGE_MAP.write_text(json.dumps(pmap, indent=2), encoding='utf-8')
    print('page subsets:', {k: len(v['original_pages']) for k, v in pmap.items()}, flush=True)
    return pmap
AUDIT = {r['file']: r for r in json.loads((e5.E5_DIR / 'E5_downloaded_audit.json').read_text(encoding='utf-8'))}
# Small documents first so a long ABB ingest does not block the rest.
FILES = sorted((p.name for p in DOC_DIR.glob('*.pdf')), key=lambda n: (AUDIT[n]['pages'], n))


def main():
    company, _ = Company.objects.get_or_create(company_name='E5 Unseen Tables (local)', defaults=dict(tax_code='E5-UNSEEN'))
    service, extractor = ContractService(), LayoutExtractionService()
    done = json.loads(LOG_JSON.read_text(encoding='utf-8')) if LOG_JSON.exists() else {}
    pmap = make_page_subsets()
    for idx, fn in enumerate(FILES, 1):
        code = 'E5T2-' + fn[:-4].upper().replace('_', '-')[:40]
        info, src_dir = AUDIT[fn], DOC_DIR
        if fn in pmap:  # new code so a stopped full-document contract is never reused
            code = code[:38] + '-P'
            info = dict(info, pages=len(pmap[fn]['original_pages']), sha256=pmap[fn]['sha256'])
            src_dir = PAGE_DIR
        elif code not in done:
            continue  # not in the review sheet: nothing to ask about it
        contract = Contract.objects.filter(contract_code=code).first()
        run = LayoutExtractionRun.objects.filter(version__contract=contract, status='COMPLETED').order_by('-id').first() if contract else None
        started = time.perf_counter()
        entry = dict(document_id=code, file=fn, pages=info['pages'], sha256=info['sha256'])
        if fn in pmap:
            entry.update(page_subset=True, original_pages=pmap[fn]['original_pages'])
        try:
            if run is None:
                if contract is None:
                    with (src_dir / fn).open('rb') as handle:
                        contract = service.create_and_analyze_contract(code, info['title'][:200], 'technical', None, None, None,
                                                                       file_obj=File(handle, name=fn))
                if contract.company_id != company.id:
                    contract.company = company
                    contract.save(update_fields=['company'])
                run = extractor.extract_version(contract.latest_version, defer_colpali=True)
            st = run.structure or {}
            entry.update(status=run.status, run_id=run.id, version_id=run.version_id, leaves=len(st.get('leaves') or []),
                         tables=sum(1 for l in (st.get('leaves') or []) if (l.get('structure_metadata') or {}).get('table_rows')),
                         graph=((st.get('graph_index') or {}).get('status')))
        except Exception as error:  # keep going; the log records the failure
            entry.update(status='FAILED', error=f'{type(error).__name__}: {error}'[:400])
        entry['seconds'] = round(time.perf_counter() - started, 1)
        done[code] = entry
        LOG_JSON.write_text(json.dumps(done, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'[{idx}/{len(FILES)}] {code} {json.dumps(entry, ensure_ascii=False)}', flush=True)
    ok = sum(e.get('status') == 'COMPLETED' and (e.get('page_subset') or e['file'] not in pmap) for e in done.values())
    print(f'E5T2 INGEST COMPLETE: {ok}/{len(FILES)} COMPLETED', flush=True)


if __name__ == '__main__':
    main()
