"""Copy what the paper's public source repository needs into ../PaperSourceCode (a fresh folder).
Leaves out secrets, models, vendor/manual PDFs, page images, archives and files over 20 MB, then empties every
field that holds text copied from a source document (strip_source_text.py).
Run: python -X utf8 paper_data/stage_paper_source.py   (from D:/Django_project/Contract_DL)"""
import shutil
from pathlib import Path

OUT = Path("PaperSourceCode")
MAX = 20 * 1024 * 1024
SKIP_DIRS = {".git", "scratch", "media", ".venv", "venv", "__pycache__", "staticfiles", "node_modules", "paper",
             "documents", "documents_extra", "documents_pages", "pages", "review_pages", "img", ".ipynb_checkpoints",
             "E5T2_package_20261212"}  # superseded advisor package (gold D not Full Pods); _Dfull replaces it
SKIP_EXT = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".zip", ".pyc", ".sqlite3", ".stackdump", ".safetensors", ".bin",
            ".pt", ".onnx", ".gguf"}


def wanted(p: Path, full: Path):
    if any(part in SKIP_DIRS for part in p.parts) or p.name.startswith(".env") or p.name.startswith("newvision") or p.suffix.lower() in SKIP_EXT:
        return False
    return full.stat().st_size <= MAX


def copy_tree(src: Path, dst: Path):
    n = 0
    for f in src.rglob("*"):
        rel = f.relative_to(src)
        if f.is_file() and wanted(rel, f):
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst / rel)
            n += 1
    return n


KEEP = {".git", ".gitignore", "README.md"}  # the repo itself and its hand-written files survive a re-stage
for p in OUT.glob("*") if OUT.exists() else []:
    if p.name not in KEEP:
        shutil.rmtree(p) if p.is_dir() else p.unlink()
counts = {
    "system": copy_tree(Path("MultiModelAndExtract"), OUT / "system"),
    "paper_probes": copy_tree(Path("paper_journal/probes"), OUT / "paper_probes"),
    "dataset": copy_tree(Path("paper_data/TechDatasheetQA_v1.2"), OUT / "dataset/TechDatasheetQA"),
}
shutil.copy2("paper_data/TechDatasheetQA_v1.2/code/build_techdatasheetqa.py", OUT / "dataset/build_techdatasheetqa.py")  # reviewer names pseudonymized
copy_tree(Path("paper_data/release_extra_v1.2"), OUT / "dataset/release_extra")
shutil.copy2("paper_data/strip_source_text.py", OUT / "dataset/strip_source_text.py")
shutil.copy2(__file__, OUT / "dataset/stage_paper_source.py")
import subprocess, sys
subprocess.run([sys.executable, "-X", "utf8", "paper_data/strip_source_text.py", str(OUT)], check=True)
print(counts)
