"""ColPali v1.2 embedding server for the Kaggle ColPali notebook (port 8000, exposed by its own ngrok tunnel).
Contract used by MMAE (extraction/services/contract_pipeline_service.py), with COLPALI_BASE_URL=<public url>/colpali:
  GET  /colpali/health
  POST /colpali/embed_page  {"image_base64": str} -> {"embeddings": [[128 floats], ...]}
  POST /colpali/embed_query {"query": str}        -> {"embeddings": [[128 floats], ...]}
The notebook writes this file next to itself (%%writefile) before starting uvicorn."""
import base64
import io
import os
import threading

import torch
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from PIL import Image
from pydantic import BaseModel

MODEL_ID = 'vidore/colpali-v1.2'
DEVICE = os.getenv('COLPALI_DEVICE', 'cuda:0')
app = FastAPI()
state = dict(model=None, processor=None, error=None)
lock = threading.Lock()  # one GPU, one request at a time


def load():
    try:
        from colpali_engine.models import ColPali, ColPaliProcessor
        # T4 has no native bfloat16; float16 keeps the 128-d vectors and runs on the tensor cores.
        model = ColPali.from_pretrained(MODEL_ID, torch_dtype=torch.float16, device_map=DEVICE).eval()
        state.update(processor=ColPaliProcessor.from_pretrained(MODEL_ID), model=model)
    except Exception as error:  # reported by /colpali/health
        state['error'] = f'{type(error).__name__}: {error}'[:500]


threading.Thread(target=load, daemon=True).start()


def embed(make_batch):
    if state['model'] is None:
        raise HTTPException(503, state['error'] or 'ColPali is loading')
    with lock, torch.no_grad():
        output = state['model'](**make_batch(state['processor']).to(state['model'].device))
    vectors = output[0].float().cpu().tolist()
    if not vectors or any(len(v) != 128 for v in vectors):
        raise HTTPException(500, 'unexpected ColPali output shape')
    return {'embeddings': vectors}


class Page(BaseModel):
    image_base64: str


class Query(BaseModel):
    query: str


@app.get('/colpali/health')
def health():
    if state['model'] is None:
        return JSONResponse({'status': 'error' if state['error'] else 'loading', 'error': state['error']}, 503)
    return {'status': 'ok', 'model': MODEL_ID, 'device': DEVICE}


@app.post('/colpali/embed_page')
def embed_page(page: Page):
    try:
        image = Image.open(io.BytesIO(base64.b64decode(page.image_base64, validate=True))).convert('RGB')
    except Exception as error:
        raise HTTPException(422, f'invalid image_base64: {type(error).__name__}')
    return embed(lambda processor: processor.process_images([image]))


@app.post('/colpali/embed_query')
def embed_query(query: Query):
    if not query.query.strip():
        raise HTTPException(422, 'empty query')
    return embed(lambda processor: processor.process_queries([query.query]))
