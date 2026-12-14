"""Read the text of every evidence region from the vendor PDFs (TechDatasheetQA does not distribute it).
Usage: python extract_region_text.py PDF_DIR OUT.jsonl      (PDFs from fetch_documents.py; needs PyMuPDF)
Writes one line per question: question_id, document and, per region, evidence_id, page and the PDF text-layer text
inside bbox_pdf_pt. This is not the pipeline OCR used in the related article; a page without a text layer (the scanned
page 1 of epson_ls3_spec) gives empty text."""
import csv, hashlib, json, sys
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parent
pdf_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
docs = {r["document"]: r for r in csv.DictReader(open(ROOT / "documents.csv", encoding="utf-8-sig"))}
pdfs = {}
with open(out, "w", encoding="utf-8") as fh:
    for e in map(json.loads, open(ROOT / "evidence.jsonl", encoding="utf-8")):
        d = docs[e["document"]]
        if d["document"] not in pdfs:
            f = pdf_dir / d["file"]
            if hashlib.sha256(f.read_bytes()).hexdigest() != d["sha256"]:
                sys.exit(f"{f}: SHA-256 differs from documents.csv; boxes refer to the listed bytes")
            pdfs[d["document"]] = fitz.open(f)
        pdf = pdfs[d["document"]]
        regions = [dict(evidence_id=r["evidence_id"], page=r["page"],
                        text=pdf[r["page"] - 1].get_text("text", clip=fitz.Rect(*r["bbox_pdf_pt"])).strip())
                   for r in e["regions"]]
        fh.write(json.dumps(dict(question_id=e["question_id"], document=e["document"], regions=regions),
                            ensure_ascii=False) + "\n")
print("wrote", out)
