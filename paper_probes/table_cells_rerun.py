"""Send one stored table back through the runtime's /rag/table_cells (current OCR code) and compare cell texts with
what is stored. The crop is made as in layout_service.refine_page_tables; stored cells go in as source cells with their
text removed, so no stored OCR text can be reused. Usage (project venv, MultiModelAndExtract): python table_cells_rerun.py BLOCK_ID"""
import base64,io,os,sys
sys.path.insert(0,os.getcwd());os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django;django.setup()
import requests
from django.conf import settings
from PIL import Image
from extraction.models import LayoutExtractionBlock

block=LayoutExtractionBlock.objects.get(id=int(sys.argv[1]));m=block.structure_metadata
with Image.open(os.path.join(settings.MEDIA_ROOT,m.get('structure_image_path') or block.page.image_path)) as image:
    w,h=image.size;pad=round(w*.012);b=block.bbox
    crop=image.crop((max(0,int(w*b[0]/1000)-pad),max(0,int(h*b[1]/1000)-pad),min(w,int(w*b[2]/1000)+pad),min(h,int(h*b[3]/1000)+pad))).convert('RGB')
buffer=io.BytesIO();crop.save(buffer,format='PNG')
source=[{k:c[k] for k in ('row','column','rowspan','colspan')}|dict(text='') for c in m['table_cells']]
r=requests.post(settings.RAG_INFERENCE_URL.rstrip('/')+'/rag/table_cells',json=dict(
    image_base64=base64.b64encode(buffer.getvalue()).decode(),source_cells=source),timeout=(5,1800))
print(r.status_code)
new={(c['row'],c['column']):c for c in r.json()['table_cells']} if r.ok else {}
for c in m['table_cells']:
    n=new.get((c['row'],c['column']),{})
    if c['text']!=n.get('text') or c.get('ocr_status')!=n.get('ocr_status'):
        print(c['row'],c['column'],repr(c['text'][:40]),c.get('ocr_status'),'->',repr(n.get('text','')[:40]),n.get('ocr_status'))
print('policy',r.json().get('table_structure_policy') if r.ok else r.text[:300])
