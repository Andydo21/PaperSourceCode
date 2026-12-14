"""Re-read table cells that Surya returned empty, sending the same crops as _recognize_physical_table straight to the
running llama.cpp Surya server (8011) with Surya's block prompt and sampling (temperature 0, top_p 0.1). No torch, so it
runs in the project venv while the 8010 runtime holds the GPU. Variants:
  pipeline      expand 8 px white -> frame_text_crop (what the first pass sends)
  rescue        upscale to >=128 px high -> frame_text_crop(rescue) (what the retry sends)
  framed        frame_text_crop(rescue) without the extra upscale
Usage: python cell_ocr_empty.py CELLS.json   (dumped from the DB: {"image": structure image path, "cells": table_cells})"""
import base64,io,json,math,re,sys
import requests
from PIL import Image,ImageOps


def frame_text_crop(image, rescue=False):  # copy of extraction.services.surya_inference_service.frame_text_crop
    if not rescue and image.height>=48 and image.width<=12*image.height:
        return image
    crop=image.convert('RGB')
    if rescue:crop=ImageOps.autocontrast(crop)
    scale=min(4,max(1,64/crop.height),2048/crop.width)
    if scale>1:crop=crop.resize((round(crop.width*scale),round(crop.height*scale)),Image.Resampling.LANCZOS)
    frame=Image.new('RGB',(max(256,crop.width+32),max(128,crop.height+32)),'white')
    frame.paste(crop,((frame.width-crop.width)//2,(frame.height-crop.height)//2))
    return frame


def ink_crop(crop):
    # Pixels clearly darker than the cell's own background (its median), minus a 3 px border for the ruling lines.
    import numpy as np
    gray=np.asarray(crop.convert('L')).astype(int)[3:-3,3:-3]
    ys,xs=np.nonzero(gray<np.median(gray)-60)
    if not len(xs):return crop
    return crop.crop((xs.min()+3-4,ys.min()+3-4,xs.max()+3+5,ys.max()+3+5))


def wake():
    # The 8010 runtime unloads the Surya server when idle; one tiny page through it starts the server again.
    blank=io.BytesIO();Image.new('RGB',(64,64),'white').save(blank,format='PNG')
    requests.post('http://127.0.0.1:8010/rag/extract_page',json=dict(image_base64=base64.b64encode(blank.getvalue()).decode()),timeout=600)


def read(image):
    try:
        return send(image)
    except requests.ConnectionError:
        wake()
        return send(image)


def send(image):
    buffer=io.BytesIO();image.save(buffer,format='PNG')
    body=dict(model='datalab-to/surya-ocr-2',max_tokens=200,temperature=0.0,top_p=0.1,logprobs=True,messages=[dict(role='user',content=[
        dict(type='image_url',image_url=dict(url='data:image/png;base64,'+base64.b64encode(buffer.getvalue()).decode())),
        dict(type='text',text='OCR this block image to HTML.')])])
    choice=requests.post('http://127.0.0.1:8011/v1/chat/completions',json=body,timeout=120).json()['choices'][0]
    raw=choice['message']['content'] or ''
    probs=[math.exp(t['logprob']) for t in ((choice.get('logprobs') or {}).get('content') or []) if t.get('logprob') is not None]
    return re.sub(r'<[^>]+>',' ',raw).split()+[f'[p={sum(probs)/len(probs):.2f}]' if probs else '[p=?]']


data=json.load(open(sys.argv[1]))
page=Image.open(data['image']).convert('RGB');W,H=page.size
for cell in data['cells']:
    if cell['column']<3:continue
    a,b,c,d=cell['bbox']
    base=ImageOps.expand(page.crop((round(a*W/1000),round(b*H/1000),round(c*W/1000),round(d*H/1000))),border=8,fill='white')
    s=min(3,max(1,128/base.height),2048/base.width)
    tight=ink_crop(page.crop((round(a*W/1000),round(b*H/1000),round(c*W/1000),round(d*H/1000))))
    variants=dict(tight=frame_text_crop(ImageOps.expand(tight,border=8,fill='white')),
                  tight_rescue=frame_text_crop(ImageOps.expand(tight,border=8,fill='white'),rescue=True),
                  pipeline=frame_text_crop(base),
                  rescue=frame_text_crop(base.resize((round(base.width*s),round(base.height*s)),Image.Resampling.LANCZOS),rescue=True),
                  framed=frame_text_crop(base,rescue=True))
    print(cell['row'],cell['column'],cell.get('ocr_status'),repr(cell['text']),base.size,
          {k:' '.join(read(v)) for k,v in variants.items()},flush=True)
