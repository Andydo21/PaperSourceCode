"""Download the 24 vendor PDFs listed in documents.csv and check each against its SHA-256.
The PDFs are not redistributed (vendor copyright). A changed or moved file is reported, never silently accepted.
Usage: python fetch_documents.py [target_dir]   (default: ./pdfs)"""
import csv, hashlib, sys, urllib.request
from pathlib import Path

target = Path(sys.argv[1] if len(sys.argv) > 1 else "pdfs")
target.mkdir(exist_ok=True)
ok = bad = 0
for d in csv.DictReader(open(Path(__file__).with_name("documents.csv"), encoding="utf-8")):
    path = target / d["file"]
    if not path.exists():
        try:
            req = urllib.request.Request(d["source_url"], headers={"User-Agent": "Mozilla/5.0"})
            path.write_bytes(urllib.request.urlopen(req, timeout=120).read())
        except Exception as error:
            print(f"FAILED  {d['file']}: {error}")
            bad += 1
            continue
    if hashlib.sha256(path.read_bytes()).hexdigest() == d["sha256"]:
        ok += 1
    else:
        print(f"CHANGED {d['file']}: the vendor file differs from the one the questions were written on")
        bad += 1
print(f"{ok} verified, {bad} failed or changed")
sys.exit(1 if bad else 0)
