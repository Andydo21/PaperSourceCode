"""POST every table of a completed run to the runtime's /rag/table_cells, cropped exactly as layout_service does,
and print the rows. Usage (MultiModelAndExtract, host.env): $PY -X utf8 ../paper_journal/probes/post_run_tables.py RUN_ID"""
import base64, io, os, sys
sys.path.insert(0, os.getcwd()); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
import requests
from PIL import Image
from extraction.models import LayoutExtractionRun
run = LayoutExtractionRun.objects.get(id=int(sys.argv[1]))
for leaf in run.structure['leaves']:
    if leaf.get('layout_type') != 'table':
        continue
    m = leaf['structure_metadata']; bbox = leaf['bbox']
    image = Image.open(os.path.join('media', m.get('structure_image_path') or leaf['page_image_path']))
    W, H = image.size; pad = round(W*.012)
    box = (max(0, int(W*bbox[0]/1000)-pad), max(0, int(H*bbox[1]/1000)-pad), min(W, int(W*bbox[2]/1000)+pad), min(H, int(H*bbox[3]/1000)+pad))
    buffer = io.BytesIO(); image.crop(box).convert('RGB').save(buffer, format='PNG')
    r = requests.post('http://127.0.0.1:8010/rag/table_cells', timeout=3600, json=dict(
        image_base64=base64.b64encode(buffer.getvalue()).decode(), source_cells=[dict(row=1, column=max(len(x) for x in m.get('table_rows') or [['']]), text='')]))
    print('== page', leaf['page_number'], r.status_code)
    if r.status_code == 200:
        for row in r.json()['table_rows']:
            print('  ', row)
    else:
        print(r.text[:300])
