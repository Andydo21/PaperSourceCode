"""E5T2 documents: list leaves (tables/figures/text) with empty text or a failed/unverified OCR status, and mark the
ones that are gold evidence of a question. Read-only."""
import os, sys, json
sys.path.insert(0, os.getcwd()); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from extraction.models import RetrievalSnapshot
G = [json.loads(x) for x in open('research_evaluation_20261030/runs/E5T2/frozen_20261128/E5_gold_evidence.jsonl', encoding='utf-8')]
gold = {}
for g in G:
    for e in g['gold_evidence']:
        gold.setdefault(e['evidence_id'].split(':', 3)[3] if e['evidence_id'].count(':') >= 3 else e['evidence_id'], []).append((int(e['version']), g['question_id']))
versions = sorted({int(e['version']) for g in G for e in g['gold_evidence'] + g['retrieved_evidence']})
for v in versions:
    t = RetrievalSnapshot.objects.select_related('run').get(version_id=v).run.structure
    for l in t['leaves']:
        st = l.get('ocr_status') or ''
        empty = not (l.get('text') or '').strip()
        if (empty and l.get('layout_type') in ('table', 'text', 'paragraph', 'list_group', 'footnote')) or st in ('failed', 'ocr_failed', 'unverified'):
            qs = [q for vv, q in gold.get(l['chunk_id'], []) if vv == v]
            print(f"v{v} {l['chunk_id']} p{l.get('page_number')} {l.get('layout_type')} status={st or '-'} empty={empty} gold={qs} img={l.get('image_path')}")

print('\n-- empty tables: page OCR kept in table_original_text?')
for v in versions:
    t = RetrievalSnapshot.objects.select_related('run').get(version_id=v).run.structure
    for l in t['leaves']:
        if l.get('layout_type') == 'table' and not (l.get('text') or '').strip():
            m = l.get('structure_metadata') or {}
            o = m.get('table_original_text') or ''
            print(f"v{v} {l['chunk_id']} status={m.get('table_structure_status')} reason={(m.get('table_structure_review') or {}).get('reason','')[:90]!r} original={len(o)} chars {o[:70]!r}")
