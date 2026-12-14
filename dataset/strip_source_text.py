"""Remove the text of the source documents (vendor datasheets, DENSO manuals, papers) from the public paper repository.
Ids, pages, boxes, scores, labels, questions and model answers stay; only fields that hold copied document text are
emptied ("[source text removed]"). Run after stage_paper_source.py, or on the repository itself:
    python -X utf8 paper_data/strip_source_text.py PaperSourceCode
Prints the files changed. With --verify it also looks for a sample of the removed passages still present in any
other file of the repository."""
import csv, json, re, sys
from pathlib import Path

csv.field_size_limit(10**9)
MARK = "[source text removed]"
# fields that hold text copied from a source document (OCR, table cells, retrieved passages, graph node text)
SOURCE_KEYS = {"text", "source_evidence_excerpt", "table_original_text", "occurrences_json", "rendered", "quote",
               "target_quote", "block_text", "context", "table_rows", "source_text", "rows", "target_text",
               "source_snippet", "gold_evidence_text", "nearest", "passage", "sentence", "citations",
               "relation_review_json", "evidence_text", "chunk_text", "page_text", "excerpt", "snippet"}
LONG_ONLY = {"label": 80}  # graph node labels hold document text; grading labels are short
KEEP_TEXT_IN = {"paper_probes/questions_translated.json"}  # there "text" is the question
PROMPT_ROLES = {"user", "system"}  # chat prompts carry the evidence; model replies are kept
removed = []


def redact(o, rel):
    """Return (new object, changed)."""
    changed = False
    if isinstance(o, dict):
        out = {}
        prompt = o.get("role") in PROMPT_ROLES
        for k, v in o.items():
            hit = (k in SOURCE_KEYS and not (k == "text" and rel in KEEP_TEXT_IN)) or (k == "content" and prompt)
            if isinstance(v, str) and v and v != MARK and (hit or (k in LONG_ONLY and len(v) >= LONG_ONLY[k])):
                removed.append(v)
                out[k], changed = MARK, True
            elif hit and isinstance(v, (list, dict)) and v:
                removed.extend(s for s in flat(v))
                out[k], changed = MARK, True
            else:
                out[k], c = redact(v, rel)
                changed |= c
        return out, changed
    if isinstance(o, list):
        new = [redact(v, rel) for v in o]
        return [n for n, _ in new], any(c for _, c in new)
    return o, False


def flat(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from flat(v)
    elif isinstance(o, list):
        for v in o:
            yield from flat(v)


def strip_csv(p, rel):
    rows = list(csv.reader(open(p, encoding="utf-8-sig", newline="")))
    if not rows:
        return False
    head = rows[0]
    # a header holding document text (an export whose first row was a passage) is renamed and its column emptied
    cols = {i for i, h in enumerate(head) if h in SOURCE_KEYS or len(h) > 80}
    if not cols:
        return False
    for i in cols:
        if len(head[i]) > 80:
            removed.append(head[i])
            head[i] = f"removed_column_{i}"
    for r in rows[1:]:
        for i in cols:
            if i < len(r) and r[i] and r[i] != MARK:
                removed.append(r[i])
                r[i] = MARK
    with open(p, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(rows)
    return True


def strip(root):
    changed = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or ".git" in p.parts:
            continue
        rel = p.relative_to(root).as_posix()
        ext = p.suffix.lower()
        try:
            if ext == ".jsonl":
                lines, hit = [], False
                for line in open(p, encoding="utf-8"):
                    if not line.strip():
                        lines.append(line.rstrip("\n"))
                        continue
                    try:
                        o, c = redact(json.loads(line), rel)
                    except json.JSONDecodeError:
                        lines.append(line.rstrip("\n"))
                        continue
                    hit |= c
                    lines.append(json.dumps(o, ensure_ascii=False))
                if hit:
                    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    changed.append(rel)
            elif ext == ".json":
                o, c = redact(json.load(open(p, encoding="utf-8")), rel)
                if c:
                    p.write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
                    changed.append(rel)
            elif ext == ".csv" and strip_csv(p, rel):
                changed.append(rel)
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
    return changed


def leftovers(root, passages):
    """Files that still contain a 60-character window of a removed passage."""
    norm = lambda s: re.sub(r"\s+", " ", s)
    probes = set()
    for s in passages:
        s = norm(s)
        if len(s) >= 120:
            probes.add(s[20:80])
    found = {}
    for p in root.rglob("*"):
        if not p.is_file() or ".git" in p.parts or p.suffix.lower() in (".npy", ".png", ".pdf", ".zip"):
            continue
        try:
            t = norm(p.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, OSError):
            continue
        n = sum(1 for w in probes if w in t)
        if n:
            found[p.relative_to(root).as_posix()] = n
    return found


if __name__ == "__main__":
    root = Path(sys.argv[1])
    files = strip(root)
    print(len(files), "files changed;", len(removed), "values removed,", round(sum(map(len, removed)) / 1e6, 2), "MB")
    for f in files:
        print("  ", f)
    if "--verify" not in sys.argv:
        sys.exit(0)
    import random
    long = sorted({s for s in removed if len(s) >= 120})
    # shortcut: a random sample of 4000 passages, a full scan takes hours; raise the sample before a release
    rest = leftovers(root, random.Random(0).sample(long, min(4000, len(long))))
    print(len(rest), "files still holding removed passages:")
    for f, n in sorted(rest.items(), key=lambda x: -x[1]):
        print(f"  {n:6d}  {f}")
