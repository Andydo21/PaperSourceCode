"""Ingest the 12 unseen non-DENSO E5 technical datasheets into an isolated company
'E5 Unseen Tables (local)' using the exact current pipeline (Surya 2 block-first,
TATR + v22 cell OCR, GLiNER2 reference linking, Neo4j graph, Qdrant; ColPali OFF).

Resumable: progress saved per document in research_evaluation_20261030/runs/E5/E5_ingest_log.json.
"""
import csv
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
for line in (ROOT / '.env').read_text(encoding='utf-8').splitlines():
    if '=' in line and not line.lstrip().startswith('#'):
        k, v = line.split('=', 1)
        os.environ.setdefault(k.strip(), v.strip().strip("'\""))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django  # noqa: E402
django.setup()

from django.core.files import File  # noqa: E402
from extraction.models import LayoutExtractionRun  # noqa: E402
from extraction.services.contract_pipeline_service import LayoutExtractionService  # noqa: E402
from webapp.models import Company, Contract  # noqa: E402
from webapp.services.contract_service import ContractService  # noqa: E402

E5_DIR = ROOT / 'research_evaluation_20261030' / 'runs' / 'E5'
DOC_DIR = E5_DIR / 'documents'
PLAN_CSV = E5_DIR / 'E5_corpus_plan.csv'
LOG_JSON = E5_DIR / 'E5_ingest_log.json'

SELECTED = [
    ('UNSEEN-01', 'dev',  'ur_ur5e_spec.pdf'),
    ('UNSEEN-02', 'dev',  'fanuc_lrmate200id.pdf'),
    ('UNSEEN-03', 'dev',  'infineon_ff600r12me4.pdf'),
    ('UNSEEN-04', 'dev',  'yaskawa_hc10.pdf'),
    ('UNSEEN-05', 'test', 'ur_ur10e_spec.pdf'),
    ('UNSEEN-06', 'test', 'yaskawa_gp7_gp8.pdf'),
    ('UNSEEN-07', 'test', 'fanuc_m10id_10l.pdf'),
    ('UNSEEN-08', 'test', 'epson_t3b_spec.pdf'),
    ('UNSEEN-09', 'test', 'kuka_kr6_r700.pdf'),
    ('UNSEEN-10', 'test', 'fanuc_sr6ia.pdf'),
    ('UNSEEN-11', 'test', 'yaskawa_gp12.pdf'),
    ('UNSEEN-12', 'test', 'kuka_kr10_r1100.pdf'),
    ('UNSEEN-13', 'test', 'ur_ur16e.pdf'),
    ('UNSEEN-14', 'test', 'epson_t6.pdf'),
]


def prepare_manifest():
    audit_path = E5_DIR / 'E5_downloaded_audit.json'
    audit = {r['file']: r for r in json.loads(audit_path.read_text(encoding='utf-8'))}
    extra_dir = E5_DIR / 'documents_extra'
    extra_dir.mkdir(exist_ok=True)
    selected_files = {fn for _, _, fn in SELECTED}
    for p in list(DOC_DIR.glob('*.pdf')):
        if p.name not in selected_files:
            p.replace(extra_dir / p.name)

    rows = []
    for doc_id, split, fn in SELECTED:
        info = audit[fn]
        rows.append(dict(
            document_id=doc_id,
            split=split,
            file=fn,
            vendor=info['vendor'],
            domain=info['domain'],
            title=info['title'],
            pages=info['pages'],
            tables_detected_pymupdf=info['tables_first15p'],
            has_footnotes=info['has_footnotes'],
            sha256=info['sha256'],
            source_url=info['resolved_url'],
            status='downloaded',
        ))
    with PLAN_CSV.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows


def main():
    rows = prepare_manifest()
    company, _ = Company.objects.get_or_create(
        company_name='E5 Unseen Tables (local)',
        defaults=dict(tax_code='E5-UNSEEN'),
    )
    service, extractor = ContractService(), LayoutExtractionService()
    done = json.loads(LOG_JSON.read_text(encoding='utf-8')) if LOG_JSON.exists() else {}

    for idx, row in enumerate(rows, 1):
        code = row['document_id']
        fn = row['file']
        pdf_path = DOC_DIR / fn
        contract = Contract.objects.filter(contract_code=code).first()
        if contract and not LayoutExtractionRun.objects.filter(version__contract=contract, status='COMPLETED').exists():
            if contract.title != row['title'][:200]:
                contract.delete()
                contract = None
        existing_run = (
            LayoutExtractionRun.objects.filter(version__contract=contract, status='COMPLETED').order_by('-id').first()
            if contract else None
        )
        if existing_run is not None:
            st = existing_run.structure or {}
            done[code] = dict(
                document_id=code, split=row['split'], file=fn, pages=row['pages'],
                status='COMPLETED', run_id=existing_run.id, version_id=existing_run.version_id,
                leaves=len(st.get('leaves') or []),
                tables=sum(1 for l in (st.get('leaves') or []) if (l.get('structure_metadata') or {}).get('table_rows')),
                graph=((st.get('graph_index') or {}).get('status')),
            )
            LOG_JSON.write_text(json.dumps(done, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f'[{idx}/{len(rows)}] {code} ALREADY COMPLETED (run={existing_run.id})', flush=True)
            continue

        started = time.perf_counter()
        entry = dict(document_id=code, split=row['split'], file=fn, pages=row['pages'])
        try:
            if contract is None:
                with pdf_path.open('rb') as handle:
                    contract = service.create_and_analyze_contract(
                        code, row['title'][:200], 'technical', None, None, None,
                        file_obj=File(handle, name=fn),
                    )
            if contract.company_id != company.id:
                contract.company = company
                contract.save(update_fields=['company'])
            run = extractor.extract_version(contract.latest_version, defer_colpali=True)
            st = run.structure or {}
            entry.update(
                status=run.status,
                run_id=run.id,
                version_id=contract.latest_version.pk,
                leaves=len(st.get('leaves') or []),
                tables=sum(1 for l in (st.get('leaves') or []) if (l.get('structure_metadata') or {}).get('table_rows')),
                refs=len((st.get('knowledge_graph') or {}).get('source_relations') or []),
                graph=((st.get('graph_index') or {}).get('status')),
            )
        except Exception as error:
            entry.update(status='FAILED', error=f'{type(error).__name__}: {error}'[:400])
        entry['seconds'] = round(time.perf_counter() - started, 1)
        done[code] = entry
        LOG_JSON.write_text(json.dumps(done, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'[{idx}/{len(rows)}] {code} ({row["split"]}) {json.dumps(entry, ensure_ascii=False)}', flush=True)

    ok = sum(e.get('status') == 'COMPLETED' for e in done.values())
    fail = sum(e.get('status') == 'FAILED' for e in done.values())
    print(f'E5 INGEST COMPLETE: {ok}/{len(rows)} COMPLETED, {fail} FAILED', flush=True)


if __name__ == '__main__':
    main()
