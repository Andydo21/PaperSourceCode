"""Find text copied from source documents in a folder that is meant to be published.
Reference = every string of >= 40 characters in the reference files (corpus passages, gold evidence, retrieved
contexts of the original repo). A hit is a run of RUN consecutive 8-word shingles that all occur in the reference,
i.e. about RUN+7 words copied verbatim. Short quoted values (a spec, a unit, a model code) stay below the run length.
Usage: python -X utf8 check_source_overlap.py REF_ROOT TARGET_ROOT [--run 15]"""
import json, re, sys
from pathlib import Path

N, RUN = 8, int(sys.argv[sys.argv.index("--run") + 1]) if "--run" in sys.argv else 15
REF_ROOT, TARGET = Path(sys.argv[1]), Path(sys.argv[2])
REF_GLOBS = ["**/frozen_20261030/*", "**/*gold_evidence*.jsonl", "**/*graph_context*.json", "**/retrieved*.jsonl",
             "**/E3/chunks.jsonl", "**/pilot_source_export.json", "**/E9_live_blocks_and_spans.jsonl",
             "dataset/TechDatasheetQA/evidence.jsonl", "**/E1*/questions.jsonl", "**/E2/questions.jsonl"]
TEXT_EXT = {".json", ".jsonl", ".csv", ".tsv", ".md", ".txt", ".log", ".html", ".out", ".py", ".js", ".ipynb", ".yml",
            ".yaml", ".sh", ".css", ""}
WORD = re.compile(r"\w+", re.U)


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def texts(path: Path):
    raw = path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix == ".json":
        try:
            yield from strings(json.loads(raw)); return
        except ValueError:
            pass
    if path.suffix == ".jsonl":
        for line in raw.splitlines():
            try:
                yield from strings(json.loads(line))
            except ValueError:
                yield line
        return
    yield raw


def shingles(text):
    w = WORD.findall(text.lower())
    return [hash(" ".join(w[i:i + N])) for i in range(len(w) - N + 1)]


ref = set()
for g in REF_GLOBS:
    for p in REF_ROOT.glob(g):
        if p.is_file():
            for t in texts(p):
                if len(t) >= 40:
                    ref.update(shingles(t))
print(f"reference shingles: {len(ref):,}", flush=True)

flagged = []
for p in sorted(TARGET.rglob("*")):
    if not p.is_file() or ".git" in p.parts or p.suffix.lower() not in TEXT_EXT:
        continue
    best = copied = 0
    for t in texts(p):
        run = 0
        for h in shingles(t):
            run = run + 1 if h in ref else 0
            best = max(best, run)
            copied += run == RUN  # count each copied passage once, when it reaches the run length
    if best >= RUN:
        flagged.append((copied, best, p.relative_to(TARGET).as_posix()))
for copied, best, rel in sorted(flagged, reverse=True):
    print(f"{copied:7d} passages  longest {best + N - 1:5d} words  {rel}")
print(f"{len(flagged)} files with text copied from sources (>= {RUN + N - 1} words)")
