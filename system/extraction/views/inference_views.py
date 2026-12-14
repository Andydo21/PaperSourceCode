"""Register the inference gateway's HTTP routes over the A3 model services."""
import base64
import io
import math
import os
import threading
from extraction.services.inference_runtime_service import gpu_stage

def register_contract_rag(app):
    from fastapi import HTTPException
    from extraction.services.surya_inference_service import create_surya_predictor, surya_page
    ocr_lock = threading.Lock()
    models = {}
    from extraction.services.inference_runtime_service import TextModelRuntime, model_inputs, run_batches, configure_idle_model_cleanup
    runtime = TextModelRuntime()
    def release_idle_models():
        from extraction.services.surya_inference_service import release_surya_backend
        from extraction.services.gliner_identity_classifier import unload_classifier
        try:
            release_surya_backend()
        finally:
            try:
                unload_classifier()
            finally:
                runtime.unload_all()
    configure_idle_model_cleanup(release_idle_models, float(os.getenv('RAG_IDLE_UNLOAD_SECONDS', '120')))
    @app.get('/rag/structure_health')
    def structure_health():
        return dict(provider='source', model=None, loaded=False,
                    task='model_source_structure_projection', checkpoint_available=True)
    @app.post('/rag/gliner2_passages')
    def gliner2_passages(data:dict):
        from extraction.services.gliner_identity_classifier import infer_passage_links
        try:
            import torch
            with gpu_stage(),torch.inference_mode():
                from extraction.services.surya_inference_service import release_surya_backend
                release_surya_backend();runtime.park()
                return infer_passage_links(data.get('pairs'))
        except ValueError as error:
            raise HTTPException(400,'Invalid passage source pairs') from error
        except Exception as error:
            import logging
            logging.getLogger(__name__).exception('Passage review failed')
            raise HTTPException(503,'Passage review unavailable: '+type(error).__name__) from error

    @app.post('/rag/gliner2_references')
    def gliner2_references(data: dict):
        from extraction.services.gliner_entity_service import infer_reference_entities
        try:
            import torch
            with gpu_stage(),torch.inference_mode():
                from extraction.services.surya_inference_service import release_surya_backend
                release_surya_backend();runtime.park()
                return infer_reference_entities(data.get('blocks'))
        except ValueError as error:
            raise HTTPException(400,'Invalid described reference sources or output') from error
        except TimeoutError as error:
            raise HTTPException(503,'GPU stage busy',headers={'Retry-After':'30'}) from error
        except Exception as error:
            import logging
            logging.getLogger(__name__).exception('GLiNER2 described reference inference failed')
            raise HTTPException(503,f'Described reference inference unavailable: {type(error).__name__}') from error

    @app.post('/rag/gliner_structure')
    def gliner_structure(data: dict):
        from extraction.services import gliner_entity_service as service
        try:
            import torch
            with gpu_stage(), torch.inference_mode():
                from extraction.services.surya_inference_service import release_surya_backend
                release_surya_backend();runtime.park()
                return service.infer_structure_pairs(data.get('pairs'))
        except ValueError as error:
            raise HTTPException(400,'Invalid structure sources') from error
        except Exception as error:
            import logging
            logging.getLogger(__name__).exception('GLiNER structure pair classification failed')
            raise HTTPException(503,f'Structure review unavailable: {type(error).__name__}') from error

    @app.get('/rag/health')
    def health():
        import importlib.util
        return dict(model_family='contract-a3', loaded=list(models) + list(runtime.models), text_runtime=runtime.health(), dependencies={name: importlib.util.find_spec(name) is not None for name in ('torch', 'transformers', 'surya')})

    tokenizer_lock = threading.Lock()
    text_tokenizers = {}

    @app.post('/rag/tokenize')
    def tokenize(data: dict):
        from pathlib import Path
        import json
        import os
        path = Path(os.getenv('QWEN_TOKENIZER_PATH', 'scratch/a3-models/qwen-tokenizer'))
        try:
            manifest = json.loads((path/'tokenizer-manifest.json').read_text(encoding='utf-8'))
            if data.get('model') != manifest['model']:
                raise HTTPException(400, 'Tokenizer model mismatch')
            messages = data.get('messages')
            if not isinstance(messages,list) or not messages or any(not isinstance(m,dict)
                or not isinstance(m.get('content'),(str,list)) for m in messages):
                raise HTTPException(400, 'Invalid tokenizer messages')
            if any(isinstance(m['content'],list) and any(not isinstance(p,dict)
                or p.get('type')!='text' for p in m['content']) for m in messages):
                raise HTTPException(400, 'Use the serving multimodal tokenizer for image requests')
            with tokenizer_lock:
                from transformers import AutoTokenizer
                if 'qwen' not in text_tokenizers:
                    text_tokenizers['qwen'] = AutoTokenizer.from_pretrained(path,local_files_only=True)
                ids = text_tokenizers['qwen'].apply_chat_template(messages,tokenize=True,add_generation_prompt=True,return_dict=False)
            return dict(model=manifest['model'],revision=manifest['revision'],count=len(ids))
        except HTTPException:
            raise
        except Exception as error:
            raise HTTPException(503, f'Text tokenizer unavailable: {type(error).__name__}') from error

    @app.post('/rag/embed')
    def embed(data: dict):
        texts = data.get('texts', [])
        if not isinstance(texts, list) or not 0 < len(texts) <= 32 or any((not isinstance(t, str) or len(t) > 20000 for t in texts)):
            raise HTTPException(400, 'Invalid embedding batch')
        try:
            import torch
            with gpu_stage(), torch.inference_mode():
                from extraction.services.surya_inference_service import release_surya_backend
                release_surya_backend()
                import os
                tokenizer, network = runtime.get('BAAI/bge-m3')
                def encode(chunk):
                    batch = tokenizer(chunk, padding=True, truncation=True, max_length=1024, return_tensors='pt')
                    vectors = torch.nn.functional.normalize(network(**model_inputs(batch, network)).last_hidden_state[:, 0], p=2, dim=1)
                    return vectors.cpu().float().tolist()
                return dict(model='BAAI/bge-m3', embeddings=run_batches(texts, 8, encode, torch))
        except Exception as error:
            import logging
            logging.getLogger(__name__).exception('BGE embedding failed')
            raise HTTPException(503, f'BGE embedding unavailable: {type(error).__name__}: {error}') from error

    @app.post('/rag/rerank')
    def rerank(data: dict):
        passages = data.get('passages', [])
        query = data.get('query', '')
        pairs = data.get('pairs')
        valid_pairs = (isinstance(pairs, list) and 0 < len(pairs) <= 120
                       and all(isinstance(p, (list, tuple)) and len(p) == 2
                               and all(isinstance(t, str) for t in p) for p in pairs))
        if (pairs is not None and not valid_pairs) or (pairs is None and (not isinstance(query, str) or (not isinstance(passages, list)) or (not 0 < len(passages) <= 30) or any(not isinstance(p, str) for p in passages))):
            raise HTTPException(400, 'Invalid reranking batch')
        try:
            import torch
            with gpu_stage(), torch.inference_mode():
                from extraction.services.surya_inference_service import release_surya_backend
                release_surya_backend()
                import os
                from extraction.services.inference_runtime_service import rerank_passages, rerank_pairs
                scores = rerank_pairs(runtime, pairs) if pairs is not None else rerank_passages(runtime, query, passages)
                return dict(model='BAAI/bge-reranker-v2-m3', scores=scores)
        except Exception as error:
            import logging
            logging.getLogger(__name__).exception('BGE reranking failed')
            raise HTTPException(503, f'BGE reranker unavailable: {type(error).__name__}: {error}') from error

    @app.post('/rag/table_cells')
    def table_cells(data: dict):
        """Bounded physical-cell OCR used before source persistence."""
        try:
            from PIL import Image
            from extraction.services.surya_inference_service import recognize_physical_table
            encoded=data.get('image_base64','');source_cells=data.get('source_cells',[])
            if (not isinstance(encoded,str) or len(encoded)>16000000
                    or not isinstance(source_cells,list) or len(source_cells)>2048
                    or any(not isinstance(c,dict) or not isinstance(c.get('text',''),str)
                           or len(c.get('text',''))>32000
                           or any(type(c.get(k,1)) is not int or not 1<=c.get(k,1)<=2048
                                  for k in ('row','column','rowspan','colspan')) for c in source_cells)
                    or sum(len(c.get('text','')) for c in source_cells)>128000):
                raise ValueError('Invalid table crop')
            image=Image.open(io.BytesIO(base64.b64decode(encoded,validate=True))).convert('RGB')
            if image.width*image.height>16000000:raise ValueError('Table image too large')
            with gpu_stage(),ocr_lock:
                runtime.park()
                if 'surya' not in models:models['surya']=create_surya_predictor()
                models['surya'].manager.begin_page()
                return recognize_physical_table(image,models['surya'],source_cells)
        except ValueError as error:
            raise HTTPException(422,str(error)) from error
        except Exception as error:
            import logging
            logging.getLogger(__name__).exception('Physical table OCR failed')
            raise HTTPException(503,f'Table OCR unavailable: {type(error).__name__}') from error

    @app.post('/rag/table_cells_read')
    def table_cells_read(data: dict):
        """Read only the given cells of an already built grid (bbox in crop pixels); the grid is not inferred again."""
        try:
            from PIL import Image
            from extraction.services.surya_inference_service import (TABLE_CELL_POLICY,read_physical_cells,
                                                                    table_line_boxes,table_rule_observations)
            encoded=data.get('image_base64','');cells=data.get('cells',[]);x_cuts=data.get('x_cuts',[])
            if (not isinstance(encoded,str) or len(encoded)>16000000 or not isinstance(cells,list) or not 0<len(cells)<=2048
                    or any(not isinstance(c,dict) or not isinstance(c.get('bbox'),list) or len(c['bbox'])!=4
                           or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in c['bbox']) for c in cells)
                    or not isinstance(x_cuts,list) or not all(isinstance(v,(int,float)) for v in x_cuts)):
                raise ValueError('Invalid cell read request')
            image=Image.open(io.BytesIO(base64.b64decode(encoded,validate=True))).convert('RGB')
            if image.width*image.height>16000000:raise ValueError('Table image too large')
            cells=[dict(bbox=c['bbox']) for c in cells]
            with gpu_stage(),ocr_lock:
                runtime.park()
                if 'surya' not in models:models['surya']=create_surya_predictor()
                models['surya'].manager.begin_page()
                rules=table_rule_observations(image)
                boxes=table_line_boxes(image,sorted(x_cuts),rules.get('horizontal',()),rules.get('vertical',()))
                read_physical_cells(image,models['surya'],cells,rules,boxes)
            return dict(cells=[dict(text=c['text'],ocr_status=c['ocr_status']) for c in cells],
                        table_structure_policy=TABLE_CELL_POLICY,line_detector=boxes is not None)
        except ValueError as error:
            raise HTTPException(422,str(error)) from error
        except Exception as error:
            import logging
            logging.getLogger(__name__).exception('Cell read failed')
            raise HTTPException(503,f'Cell OCR unavailable: {type(error).__name__}') from error

    @app.post('/rag/extract_page')
    def extract_page(data: dict):
        encoded = data.get('image_base64', '')
        if not isinstance(encoded, str) or len(encoded) > 16000000:
            raise HTTPException(400, 'Invalid image')
        try:
            from PIL import Image
            image = Image.open(io.BytesIO(base64.b64decode(encoded, validate=True))).convert('RGB')
            sharp = decode_visual_source(data)
            if image.width * image.height > 16000000:
                raise ValueError('Image too large')
            with gpu_stage(), ocr_lock:
                runtime.park()
                if 'surya' not in models:
                    models['surya'] = create_surya_predictor()
                return surya_page(image, models['surya'], high_resolution_image=sharp) if sharp is not None else surya_page(image,models['surya'])
        except Exception as error:
            import logging
            logging.getLogger(__name__).exception('Surya page inference failed')
            raise HTTPException(503, f'Page extraction unavailable: {type(error).__name__}') from error

    @app.post('/rag/ocr_visual_regions')
    def ocr_visual_regions(data: dict):
        """Upgrade an exact-image OCR cache by reading only its visual regions."""
        try:
            from PIL import Image
            encoded, layout = data.get('image_base64',''),data.get('layout')
            if not isinstance(encoded,str) or len(encoded)>16000000 or not isinstance(layout,list) or len(layout)>300:
                raise ValueError('Invalid visual OCR request')
            image = Image.open(io.BytesIO(base64.b64decode(encoded,validate=True))).convert('RGB')
            sharp = decode_visual_source(data)
            if image.width*image.height>16000000: raise ValueError('Image too large')
            from extraction.services.surya_inference_service import surya_visual_page
            with gpu_stage(),ocr_lock:
                runtime.park()
                if 'surya' not in models: models['surya']=create_surya_predictor()
                return surya_visual_page(image,models['surya'],layout,high_resolution_image=sharp)
        except ValueError as error:
            raise HTTPException(400,'Invalid visual OCR request') from error
        except Exception as error:
            import logging
            logging.getLogger(__name__).exception('Surya visual OCR failed')
            raise HTTPException(503,f'Visual OCR unavailable: {type(error).__name__}') from error

    @app.post('/rag/page_orientation')
    def page_orientation(data: dict):
        encoded = data.get('image_base64', '')
        if not isinstance(encoded, str) or not encoded or len(encoded) > 16000000:
            raise HTTPException(400, 'Invalid image')
        try:
            from PIL import Image
            image = Image.open(io.BytesIO(base64.b64decode(encoded, validate=True)))
            if image.width*image.height > 16000000:
                raise ValueError('Image too large')
        except Exception as error:
            raise HTTPException(400, f'Invalid image: {type(error).__name__}') from error
        try:
            from extraction.services.page_orientation_service import infer
            return infer(image)
        except Exception as error:
            import logging
            logging.getLogger(__name__).exception('Page orientation failed')
            raise HTTPException(503, f'Page orientation unavailable: {type(error).__name__}') from error


def decode_visual_source(data):
    """Optional sharper rendering of the same page; never a PDF text layer."""
    from PIL import Image
    encoded=data.get('high_resolution_image_base64')
    if encoded is None:return None
    if not isinstance(encoded,str) or len(encoded)>32000000:raise ValueError('Invalid visual source image')
    image=Image.open(io.BytesIO(base64.b64decode(encoded,validate=True))).convert('RGB')
    if image.width*image.height>24000000:raise ValueError('Visual source image too large')
    return image

