"""MMLB-01 p5 Table 1 (crop exactly as layout_service does), runtime python, from MultiModelAndExtract.
  debug_table_mmlb01.py CROP.png            TATR columns/rows only
  debug_table_mmlb01.py CROP.png full       full table reading against the running llama-server (8011); the OCR'd
                                            text lines are cached in CROP.lines.json
  debug_table_mmlb01.py CROP.png offline    rebuild rows from the cached lines (no OCR), to iterate on table_lines_service"""
import json
import os
import sys
sys.path.insert(0, os.getcwd())
from PIL import Image
from extraction.services import surya_inference_service as surya
from extraction.services.surya_inference_service import infer_table_structure, table_rule_observations

img = Image.open('media/extracted_images/pdf_page_contract_run_219_p5_structure.png')
W, H = img.size
bbox = [121.0, 64.0, 875.0, 575.0]
pad = round(W*.012)
box = (max(0, int(W*bbox[0]/1000)-pad), max(0, int(H*bbox[1]/1000)-pad), min(W, int(W*bbox[2]/1000)+pad), min(H, int(H*bbox[3]/1000)+pad))
crop = img.crop(box).convert('RGB')
crop.save(sys.argv[1])
cache = sys.argv[1]+'.lines.json'
mode = sys.argv[2] if len(sys.argv) > 2 else ''
source = [dict(row=1, column=6, text='')]   # Surya's block HTML had 6 columns


def show(rows, review):
    print('status rows', len(rows), review.get('row_origin'))
    for row in rows:
        print(row)
    print('warnings', review.get('structure_warnings'), 'issues', review.get('alignment_issues'))


if mode == 'full':
    pred = surya.create_surya_predictor()
    pred.manager.begin_page()
    original = surya.read_table_lines

    def keep(image, predictor, boxes):
        lines = original(image, predictor, boxes)
        json.dump(dict(boxes=boxes, lines=lines), open(cache, 'w', encoding='utf-8'), ensure_ascii=False)
        return lines
    surya.read_table_lines = keep
    out = surya.recognize_physical_table(crop, pred, source)
    show(out['table_rows'], out['table_structure_review'])
elif mode == 'offline':
    from types import SimpleNamespace
    from unittest.mock import patch
    saved = json.load(open(cache, encoding='utf-8'))
    predictor = SimpleNamespace(manager=SimpleNamespace(generate=lambda batch: [SimpleNamespace(raw='x', error=None)]*len(batch)))
    with patch.object(surya, 'table_line_boxes', lambda *a, **k: saved['boxes']), \
            patch.object(surya, 'read_table_lines', lambda *a, **k: saved['lines']):
        out = surya.recognize_physical_table(crop, predictor, source)
    show(out['table_rows'], out['table_structure_review'])
else:
    p = infer_table_structure(crop)
    print('columns', len(p['columns']), [[round(v) for v in b] for b in p['columns']])
    print('rows', len(p['rows']), 'spans', len(p['spans']))
    r = table_rule_observations(crop, p['columns'])
    print('horizontal rules', len(r['horizontal']), 'vertical', len(r['vertical']))
