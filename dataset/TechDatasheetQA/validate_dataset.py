"""Check a TechDatasheetQA v1.2 folder without the project repository (Python 3.10+, standard library only).
Usage: python validate_dataset.py [--pdf-dir DIR]
  --pdf-dir  also check the downloaded PDFs (fetch_documents.py): SHA-256, page count, page size; needs PyMuPDF.
Exit code 0 = all checks passed; every failed check is printed."""
import csv, hashlib, json, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# SHA-256 of "question_id<TAB>question<TAB>reference_answer\n" over the 135 rows: the question set used in the
# HEP-RAG article and in v1.0; no later version may change it.
LOCKED_QA = "1d2af3fb0f75d9bea8dcbfe8ee84c51a6acec62531b014f8c09550de12dd3238"
FIELDS = ["question_id", "subset", "split", "stratum", "document", "page", "question", "reference_answer", "subject",
          "attribute", "value", "unit", "condition", "structure_needed", "why_flat_fails", "n_evidence_regions",
          "has_merged_cells", "has_multi_level_headers", "has_footnotes",
          "draft_id", "draft_answer", "reviewed_answer", "answer_changed_from_draft", "answer_change_source",
          "reviewer1_initial_verdict", "reviewer2_initial_verdict", "reviewer2_accepts", "ai_edited",
          "extraction_failed_original", "gold_evidence_amended"]
errors = []


def check(ok, msg):
    if not ok:
        errors.append(msg)
    return ok


def rows(p):
    return list(csv.DictReader(open(p, encoding="utf-8-sig")))


sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

# 1. checksums: every file listed and unchanged, nothing unlisted
listed = {}
for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
    h, name = line.split("  ", 1)
    listed[name] = h
    check((ROOT / name).is_file() and sha(ROOT / name) == h, f"SHA256SUMS: {name} missing or changed")
present = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
check(present - set(listed) <= {"SHA256SUMS"}, f"files not in SHA256SUMS: {sorted(present - set(listed) - {'SHA256SUMS'})}")

# 2. questions
docs = {d["document"]: d for d in rows(ROOT / "documents.csv")}
qs = rows(ROOT / "questions.csv")
check(list(qs[0]) == FIELDS, "questions.csv columns differ from the README")
ids = [q["question_id"] for q in qs]
check(len(ids) == len(set(ids)) == 135, "question ids: expected 135 unique")
check(ids == [f"E5_{i:03d}" for i in range(1, 61)] + sorted(i for i in ids if i.startswith("E5T2_")), "id order")
digest = hashlib.sha256("".join(f"{q['question_id']}\t{q['question']}\t{q['reference_answer']}\n" for q in qs).encode()).hexdigest()
check(digest == LOCKED_QA, "questions or reference answers differ from the locked set")
check(Counter(q["subset"] for q in qs) == {"lookup": 60, "structure": 75}, "subset sizes")
check(Counter(q["split"] for q in qs if q["subset"] == "lookup") == {"dev": 20, "test": 40}, "lookup splits")
check(Counter(q["stratum"] for q in qs if q["subset"] == "structure") == {"MLH": 32, "FN": 24, "MC": 14, "heading_scope": 5}, "strata")
check(all(q["document"] in docs and docs[q["document"]]["subset"] == q["subset"] for q in qs), "document / subset")
check(all(1 <= int(q["page"]) <= int(docs[q["document"]]["pages"]) for q in qs), "page out of range")
look = [q for q in qs if q["subset"] == "lookup"]
struct = [q for q in qs if q["subset"] == "structure"]
changed = [q for q in qs if q["answer_changed_from_draft"] == "true"]
check(all((q["draft_answer"] != q["reference_answer"]) == (q["answer_changed_from_draft"] == "true") for q in qs), "answer_changed_from_draft")
check(sum(q["subset"] == "lookup" for q in changed) == 20, "lookup answers changed from draft: expected 20")
check(all(q["reviewed_answer"] == q["draft_answer"] for q in look), "lookup: reviewers saw the draft answer")
check(all(q["reviewed_answer"] == q["reference_answer"] for q in struct), "structure: reviewed answer is the released one")
check(all(q["draft_id"].startswith(("T2D_", "T2F_")) for q in struct) and len({q["draft_id"] for q in struct}) == 75, "draft_id")
ef = {q["question_id"] for q in struct if q["extraction_failed_original"] == "true"}
am = {q["question_id"] for q in qs if q["gold_evidence_amended"] == "true"}
check((len(ef), len(am), len(ef & am)) == (10, 10, 8), f"extraction_failed_original / gold_evidence_amended: {len(ef)}/{len(am)}/{len(ef & am)}")
check(sum(q["reviewer2_accepts"] == "true" for q in struct) == 71, "reviewer2_accepts: expected 71")

# 3. evidence
ev = [json.loads(line) for line in open(ROOT / "evidence.jsonl", encoding="utf-8")]
check([e["question_id"] for e in ev] == ids, "evidence.jsonl: one line per question, same order")
qby = {q["question_id"]: q for q in qs}
for e in ev:
    q = qby.get(e["question_id"], {})
    check(len(e["regions"]) == int(q.get("n_evidence_regions", -1)), f"{e['question_id']}: n_evidence_regions")
    check(int(q.get("page", 0)) in {r["page"] for r in e["regions"]}, f"{e['question_id']}: question page not among evidence pages")
    check(any(r["text_amended_20261213"] for r in e["regions"]) == (q.get("gold_evidence_amended") == "true"), f"{e['question_id']}: amended flag")
    for r in e["regions"]:
        check("text" not in r, f"{e['question_id']}: datasheet text is not distributed (extract_region_text.py)")
        b, p, w, h = r["bbox_norm1000"], r["bbox_pdf_pt"], r["page_width_pt"], r["page_height_pt"]
        check(all(0 <= v <= 1000 for v in b) and b[0] < b[2] and b[1] < b[3], f"{e['question_id']}: bbox_norm1000")
        check(all(abs(p[i] - b[i] * (w if i % 2 == 0 else h) / 1000) < 0.02 for i in range(4)), f"{e['question_id']}: bbox_pdf_pt")

# 4. freezes: the shipped frozen question file matches its SHA256SUMS and the released structure rows
for sub in ("freeze_20261128_first", "freeze_20261213_amended"):
    d = ROOT / "provenance" / sub
    sums = dict(reversed(line.split(" *", 1)) for line in (d / "SHA256SUMS").read_text().splitlines() if line.strip())
    check(sums.get("E5_questions.csv") == sha(d / "E5_questions.csv"), f"{sub}: E5_questions.csv vs its SHA256SUMS")
    check(sums.get("FREEZE_MANIFEST.json") == sha(d / "FREEZE_MANIFEST.json"), f"{sub}: manifest vs its SHA256SUMS")
    frozen = {r["question_id"]: r for r in rows(d / "E5_questions.csv")}
    check(set(frozen) == {q["question_id"] for q in struct} and all(
        frozen[q["question_id"]]["reference_answer"] == q["reference_answer"] and frozen[q["question_id"]]["question"] == q["question"]
        for q in struct), f"{sub}: structure questions differ from the frozen file")

# 5. optional: the PDFs themselves
if "--pdf-dir" in sys.argv:
    import fitz
    pdf_dir = Path(sys.argv[sys.argv.index("--pdf-dir") + 1])
    size = {}
    for d in docs.values():
        f = pdf_dir / d["file"]
        if not check(f.exists(), f"PDF missing: {f}"):
            continue
        check(sha(f) == d["sha256"], f"{d['file']}: SHA-256 differs (vendor changed the file?)")
        pdf = fitz.open(f)
        check(len(pdf) == int(d["pages"]), f"{d['file']}: page count")
        size[d["document"]] = [(p.rect.width, p.rect.height) for p in pdf]
    for e in ev:
        for r in e["regions"]:
            if e["document"] in size:
                w, h = size[e["document"]][r["page"] - 1]
                check(abs(w - r["page_width_pt"]) < 0.02 and abs(h - r["page_height_pt"]) < 0.02, f"{e['question_id']}: page size")

print("\n".join(errors) if errors else "all checks passed")
sys.exit(1 if errors else 0)
