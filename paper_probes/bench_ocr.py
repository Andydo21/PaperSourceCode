"""OCR throughput bench: the same pages, rendered as the pipeline does (150 + 300 dpi), sent to the running
runtime's /rag/extract_page one page at a time. Usage: $PY -X utf8 scratch/bench_ocr.py <label>
Writes scratch/bench_ocr/<label>.json (per-page seconds and text); `compare` prints all labels against the first."""
import base64
import difflib
import io
import json
import sys
import time
from pathlib import Path

import fitz
import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT/'research_evaluation_20261030'/'documents'
FILES = ['arxiv_180/060_1105.5425v2.pdf', 'arxiv_180/061_2603.22236v1.pdf', 'arxiv_180/062_2602.12364v1.pdf']
OUT = ROOT/'scratch'/'bench_ocr'


def png(pix):
    buffer = io.BytesIO()
    Image.frombytes('RGB', [pix.width, pix.height], pix.samples).save(buffer, format='PNG')
    return base64.b64encode(buffer.getvalue()).decode('ascii')


def run(label):
    pages = []
    started = time.perf_counter()
    for name in FILES:
        with fitz.open(DOCS/name) as pdf:
            for number, page in enumerate(pdf, 1):
                body = dict(image_base64=png(page.get_pixmap(dpi=150, colorspace=fitz.csRGB, alpha=False)),
                            high_resolution_image_base64=png(page.get_pixmap(dpi=300, colorspace=fitz.csRGB, alpha=False)))
                t = time.perf_counter()
                response = requests.post('http://127.0.0.1:8010/rag/extract_page', json=body, timeout=(5, 1800))
                response.raise_for_status()
                data = response.json()
                pages.append(dict(file=name, page=number, seconds=round(time.perf_counter()-t, 1),
                                  failed=data['metrics'].get('failed_regions'),
                                  text='\n'.join(line['text'] for line in data['ocr_lines'])))
                print(name, number, pages[-1]['seconds'], 's', flush=True)
    OUT.mkdir(exist_ok=True)
    total = round(time.perf_counter()-started, 1)
    (OUT/f'{label}.json').write_text(json.dumps(dict(label=label, total=total, pages=pages), ensure_ascii=False))
    print(label, 'total', total, 's')


def compare():
    runs = [json.loads(p.read_text(encoding='utf-8')) for p in sorted(OUT.glob('*.json'), key=lambda p: p.stat().st_mtime)]
    base = runs[0]
    for r in runs:
        ratios = [difflib.SequenceMatcher(None, a['text'], b['text']).ratio() for a, b in zip(base['pages'], r['pages'])]
        print(f"{r['label']:<24} total {r['total']:>7}s  failed {sum(p['failed'] or 0 for p in r['pages'])}  "
              f"text similarity to {base['label']}: min {min(ratios):.3f} mean {sum(ratios)/len(ratios):.3f}")


if __name__ == '__main__':
    compare() if sys.argv[1] == 'compare' else run(sys.argv[1])
