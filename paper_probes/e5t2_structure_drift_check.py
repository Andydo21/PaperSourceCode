"""Before the OCR-text fix: does analyze_document_structure on the stored blocks (unchanged) reproduce run.structure
leaves of the E5T2 runs? If yes, rebuilding after the fix changes only what the fix changes. Read-only."""
import os, sys
sys.path.insert(0, os.getcwd()); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from extraction.models import RetrievalSnapshot
from extraction.repositories import layout_repository
from extraction.services.document_structure_service import analyze_document_structure
KEYS = ('chunk_id', 'text', 'heading_path', 'layout_type', 'page_number', 'node_id', 'ancestor_ids', 'retrieval_excluded')
for v in (234, 236, 237, 238, 240, 241, 242, 243, 244, 245):
    run = RetrievalSnapshot.objects.select_related('run__version__contract').get(version_id=v).run
    new = analyze_document_structure(layout_repository.structure_records(run), run.version.contract.title)
    a = {l['chunk_id']: tuple(str(l.get(k)) for k in KEYS) for l in run.structure['leaves']}
    b = {l['chunk_id']: tuple(str(l.get(k)) for k in KEYS) for l in new['leaves']}
    diff = [k for k in a.keys() | b.keys() if a.get(k) != b.get(k)]
    print(f'v{v}: leaves {len(a)} -> {len(b)}, differing {len(diff)}', diff[:3])
