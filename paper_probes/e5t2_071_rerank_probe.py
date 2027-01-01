"""E5T2_071: why retrieval took the SNCS table (p11) over the gold SNCL table (p12). Prints heading paths and
bge-reranker-v2-m3 logits for the question vs both tables (text as lexical_search sees it: heading path + text)."""
import os, sys, torch
sys.path.insert(0, os.getcwd()); os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django; django.setup()
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from extraction.models import RetrievalSnapshot
Q = 'For the swivel flange SNCL, what is the XC dimension for piston diameter 32 under the DSBC-... column?'
t = RetrievalSnapshot.objects.select_related('run').get(version_id=243).run.structure
L = {l['chunk_id']: l for l in t['leaves']}
M = 'scratch/a3-models/bge-reranker-v2-m3'
tok = AutoTokenizer.from_pretrained(M); mod = AutoModelForSequenceClassification.from_pretrained(M).eval()
for c in ('block:36731:1:0', 'block:36745:1:0'):
    l = L[c]; doc = ' > '.join(l['heading_path']) + '\n' + l['text']
    with torch.no_grad():
        s = mod(**tok([[Q, doc]], truncation=True, max_length=1024, return_tensors='pt')).logits.item()
    print(c, 'p', l.get('page_number'), '| heading:', ' > '.join(l['heading_path']), '| logit %.2f' % s)
    print('   text:', repr(l['text'][:220]))
