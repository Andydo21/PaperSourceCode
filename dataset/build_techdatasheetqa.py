"""Build TechDatasheetQA v1.2 (E5 + E5T2) from the frozen evaluation files into paper_data/TechDatasheetQA_v1.2.
v1.0 and v1.1 (build_techdatasheetqa_v1.0.py, build_techdatasheetqa_v1.1.py) are left as they were. v1.2 drops the
region text (vendor content) from evidence.jsonl.
The 135 question ids, questions and reference answers are copied unchanged from the frozen files and asserted equal
to v1.0; v1.1 only adds provenance columns, corrects the description of the boxes and pseudonymizes the reviewers.
No PDF is copied: documents are listed with their source URL and full SHA-256.
Run: python -X utf8 paper_data/build_techdatasheetqa.py   (from D:/Django_project/Contract_DL)"""
import csv, hashlib, json, shutil
from collections import Counter
from pathlib import Path

import fitz

VERSION = "1.2.0"
RUNS = Path("MultiModelAndExtract/research_evaluation_20261030/runs")
E5, T2 = RUNS / "E5", RUNS / "E5T2"
F1, F2 = T2 / "frozen_20261128", T2 / "frozen_20261213"  # first freeze, amended freeze
V10 = Path("paper_data/TechDatasheetQA")
OUT = Path("paper_data/TechDatasheetQA_v1.2")
if OUT.exists():
    shutil.rmtree(OUT)  # generated folder only
for sub in ("provenance/freeze_20261128_first", "provenance/freeze_20261213_amended", "code"):
    (OUT / sub).mkdir(parents=True)
for extra in Path("paper_data/release_extra_v1.2").iterdir():  # hand-written README, licence, scripts
    shutil.copy2(extra, OUT / extra.name)
# how the release was made (needs the project repository); reviewer names in source file names are pseudonymized
code = Path(__file__).read_text(encoding="utf-8")
for name, alias in (("reviewer1", "reviewer1"), ("reviewer2", "reviewer2"), ("reviewer2_", "reviewer2_"),
                    ("_reviewer1", "_reviewer1"), ("_reviewer2", "_reviewer2")):
    code = code.replace(name, alias)
(OUT / "code" / Path(__file__).name).write_text(code, encoding="utf-8")
for name in ("region_check.csv",):  # v1.1 box/page check against the vendor PDFs (DATASET_AUDIT.md); its script read the removed text
    shutil.copy2(Path("paper_data/audit") / name, OUT / "code" / name)


def rows(path):
    return list(csv.DictReader(open(path, encoding="utf-8-sig")))


def write(path, data, fields=None):
    fields = fields or list(data[0])
    with open(OUT / path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(data)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


tf = lambda b: str(bool(b)).lower()

# ---- documents ---------------------------------------------------------------------------------------------------
plan = {r["file"]: r for r in rows(E5 / "E5_corpus_plan.csv")}
extra = {r["file"]: r for r in json.load(open(E5 / "E5_downloaded_audit.json", encoding="utf-8"))}
e5q, t2q = rows(E5 / "E5_questions.csv"), rows(F2 / "E5_questions.csv")
assert (len(e5q), len(t2q)) == (60, 75) and sha(F1 / "E5_questions.csv") == sha(F2 / "E5_questions.csv")
e5_file = {r["document_id"]: r["file"] for r in plan.values()}
mapping = {r["question_id"]: r for r in rows(T2 / "E5T2_gold_mapping.csv")}
drafts = {r["draft_id"]: r for r in rows(T2 / "E5T2_drafts.csv") + rows(T2 / "E5T2_drafts_fn.csv")}
t2_draft = {q["question_id"]: q["notes"].split(";")[0] for q in t2q}
assert all(mapping[q]["draft_id"] == d for q, d in t2_draft.items())
t2_file = {q: drafts[d]["file"] for q, d in t2_draft.items()}

used = {e5_file[q["document_id"]] for q in e5q} | set(t2_file.values())
docs, local = [], {}
for f in sorted(used):
    src = plan.get(f) or extra[f]
    local[f] = E5 / ("documents" if f in plan else "documents_extra") / f
    full = sha(local[f])
    assert full.startswith(src["sha256"]), f  # the logged 12-char prefix matches the bytes we used
    docs.append(dict(document=Path(f).stem, file=f, subset="lookup" if f in plan else "structure", vendor=src["vendor"],
                     domain=src["domain"], title=src["title"], pages=src["pages"], sha256=full,
                     source_url=src.get("source_url") or src.get("resolved_url")))
write("documents.csv", docs)

# ---- labels and provenance inputs ---------------------------------------------------------------------------------
gold5 = {g["question_id"]: g for g in map(json.loads, open(E5 / "E5_gold_evidence.jsonl", encoding="utf-8"))}
gold1 = {g["question_id"]: g for g in map(json.loads, open(F1 / "E5_gold_evidence.jsonl", encoding="utf-8"))}
gold2 = {g["question_id"]: g for g in map(json.loads, open(F2 / "E5_gold_evidence.jsonl", encoding="utf-8"))}
page_map = json.load(open(T2 / "documents_pages/page_map.json", encoding="utf-8"))
an = {r["question_id"]: r for r in rows(E5 / "human_review_20261128/E5_review_annotator_1_reviewer1.csv")}
kh = {r["question_id"]: r for r in rows(E5 / "reviewer2_rereview_20261129/returned/E5_gold_review_reviewer2.csv")}
# Accepted structure labels are the HTML-page exports (FINDINGS_2026-11-28); the xlsx sheets were rejected.
HTML = T2 / "human_review_html"
r1 = {r["draft_id"]: r for r in rows(HTML / "E5T2_review_annotator_1_reviewer1.csv")}
r2 = {r["draft_id"]: r for r in rows(HTML / "E5T2_review_annotator_2_reviewer2.csv")}
assert len(r1) == len(r2) == 103
edits = {r["draft_id"]: r for r in rows(T2 / "E5T2_claude_edits.csv")}
kept = {r["draft_id"]: r for r in rows(T2 / "E5T2_kept_R1.csv")}
# pre-registered subgroup used in the HEP-RAG article: e5t2_run.EXTRACTION_FAILED, as recorded in the frozen run
ef_original = {r["question_id"] for r in map(json.loads, open(T2 / "run_qwen/E5_raw_results.jsonl", encoding="utf-8"))
               if r.get("extraction_failed")}
amended = {q for q in gold2 if gold1[q]["gold_evidence"] != gold2[q]["gold_evidence"]}
for q in gold2:  # the amendment changed region text only: same ids, pages and boxes
    assert gold1[q]["required_evidence_ids"] == gold2[q]["required_evidence_ids"]
    for a, b in zip(gold1[q]["gold_evidence"], gold2[q]["gold_evidence"], strict=True):
        assert (a["evidence_id"], a["page"], a["region"]) == (b["evidence_id"], b["page"], b["region"])
        assert a["text"] == b["text"] or a["text"] == "", q  # only emptied texts were filled
assert len(ef_original) == len(amended) == 10 and len(ef_original & amended) == 8
assert amended == {q for q in gold2 if mapping[q]["gold_table_status"] == "unresolved"}  # v1.0 'extraction_failed'

CRITERIA = ("answer_correct", "depends_on_structure", "unambiguous", "stratum_correct")
FIELDS = ["question_id", "subset", "split", "stratum", "document", "page", "question", "reference_answer", "subject",
          "attribute", "value", "unit", "condition", "structure_needed", "why_flat_fails", "n_evidence_regions",
          "has_merged_cells", "has_multi_level_headers", "has_footnotes",
          "draft_id", "draft_answer", "reviewed_answer", "answer_changed_from_draft", "answer_change_source",
          "reviewer1_initial_verdict", "reviewer2_initial_verdict", "reviewer2_accepts", "ai_edited",
          "extraction_failed_original", "gold_evidence_amended"]


def original_page(file, ev):
    """Subset PDFs (-P documents) hold only question pages; page_map turns their page back into the vendor page."""
    if ev["document_id"].endswith("-P"):
        return page_map[file]["original_pages"][ev["page"] - 1]
    return ev["page"]


out, evidence = [], []
for q in e5q:
    qid, f, g = q["question_id"], e5_file[q["document_id"]], gold5[q["question_id"]]
    draft = kh[qid]["draft_answer"]  # both reviewers judged this draft; reviewer 1's correction is the release answer
    changed = draft != q["reference_answer"]
    assert not changed or an[qid]["corrected_answer"] == q["reference_answer"], qid
    out.append(dict(q, subset="lookup", stratum="lookup", document=Path(f).stem, page=g["gold_evidence"][0]["page"],
                    n_evidence_regions=len(g["required_evidence_ids"]), draft_answer=draft, reviewed_answer=draft,
                    answer_changed_from_draft=tf(changed),
                    answer_change_source="reviewer1_corrected_answer" if changed else "",
                    reviewer1_initial_verdict=an[qid]["answer_correct"].lower(),
                    reviewer2_initial_verdict=kh[qid]["answer_correct"].lower(), gold_evidence_amended="false"))
    evidence.append((qid, f, g))
for q in t2q:
    qid, d = q["question_id"], t2_draft[q["question_id"]]
    f, g, m = t2_file[qid], gold2[qid], mapping[qid]
    pages = {original_page(f, e) for e in g["gold_evidence"]}
    assert int(m["original_page"]) in pages and int(drafts[d]["page"]) == int(m["original_page"]), qid
    reviewed = edits[d]["answer_final"] if d in edits else drafts[d]["answer"]  # reviewers saw the edited text
    assert reviewed == q["reference_answer"], qid  # no structure answer changed after review
    changed = drafts[d]["answer"] != q["reference_answer"]
    out.append(dict(q, subset="structure", stratum=kept[d]["final_stratum"], document=Path(f).stem,
                    page=int(m["original_page"]), structure_needed=drafts[d]["structure_needed"],
                    why_flat_fails=drafts[d]["why_flat_fails"], n_evidence_regions=len(g["required_evidence_ids"]),
                    draft_id=d, draft_answer=drafts[d]["answer"], reviewed_answer=reviewed,
                    answer_changed_from_draft=tf(changed), answer_change_source="ai_edit_before_review" if changed else "",
                    reviewer1_initial_verdict=r1[d]["answer_correct"], reviewer2_initial_verdict=r2[d]["answer_correct"],
                    reviewer2_accepts=tf(all(r2[d][k] == "yes" for k in CRITERIA)), ai_edited=tf(d in edits),
                    extraction_failed_original=tf(qid in ef_original), gold_evidence_amended=tf(qid in amended)))
    evidence.append((qid, f, g))

# the locked question set: same ids, questions and answers as v1.0 and as the frozen files used in HEP-RAG
v10 = {r["question_id"]: r for r in rows(V10 / "questions.csv")}
assert [r["question_id"] for r in out] == list(v10) and len(out) == 135
LOCKED = ("question", "reference_answer", "subject", "attribute", "value", "unit", "condition", "split", "stratum",
          "document", "page", "structure_needed", "why_flat_fails", "n_evidence_regions")
for r in out:
    assert all(str(r.get(k, "")) == v10[r["question_id"]][k] for k in LOCKED), r["question_id"]
assert sum(r["answer_changed_from_draft"] == "true" for r in out if r["subset"] == "lookup") == 20
write("questions.csv", out, FIELDS)

with open(OUT / "evidence.jsonl", "w", encoding="utf-8") as fh:
    pdfs = {}
    for qid, f, g in evidence:
        pdf = pdfs.setdefault(f, fitz.open(local[f]))
        regions, first = [], {x["evidence_id"]: x["text"] for x in gold1[qid]["gold_evidence"]} if qid in gold1 else {}
        for e in g["gold_evidence"]:
            page = original_page(f, e)
            rect = pdf[page - 1].rect
            b = e["region"]  # per-axis 0..1000 of the page (checked against the PDF text layer, audit/check_regions.py)
            assert pdf[page - 1].rotation == 0 and all(0 <= v <= 1000 for v in b) and b[0] < b[2] and b[1] < b[3]
            regions.append(dict(evidence_id=e["evidence_id"], page=page, page_width_pt=round(rect.width, 2),
                                page_height_pt=round(rect.height, 2), bbox_norm1000=b,
                                bbox_pdf_pt=[round(b[0] * rect.width / 1000, 2), round(b[1] * rect.height / 1000, 2),
                                             round(b[2] * rect.width / 1000, 2), round(b[3] * rect.height / 1000, 2)],
                                text_amended_20261213=e["text"] != first.get(e["evidence_id"], e["text"])))  # text: vendor content, not shipped
        fh.write(json.dumps(dict(question_id=qid, document=Path(f).stem, regions=regions), ensure_ascii=False) + "\n")

# ---- provenance: drafts, AI steps, review sheets (reviewers pseudonymized), protocol, both freezes ----------------
for src, dst in [(T2 / "E5T2_drafts.csv", "E5T2_drafts_round1.csv"), (T2 / "E5T2_drafts_fn.csv", "E5T2_drafts_round2_footnote.csv"),
                 (T2 / "E5T2_ai_prescreen.csv", "E5T2_ai_prescreen.csv"), (T2 / "E5T2_claude_edits.csv", "E5T2_ai_edits.csv"),
                 (T2 / "E5T2_adjudication.csv", "E5T2_review_disagreements.csv"), (T2 / "PROTOCOL.md", "E5T2_protocol.md")]:
    shutil.copy2(src, OUT / "provenance" / dst)
for src, dst, who in [(E5 / "human_review_20261128/E5_review_annotator_1_reviewer1.csv", "E5_review_reviewer1.csv", "reviewer1"),
                      (E5 / "reviewer2_rereview_20261129/returned/E5_gold_review_reviewer2.csv", "E5_review_reviewer2.csv", "reviewer2"),
                      (HTML / "E5T2_review_annotator_1_reviewer1.csv", "E5T2_review_reviewer1.csv", "reviewer1"),
                      (HTML / "E5T2_review_annotator_2_reviewer2.csv", "E5T2_review_reviewer2.csv", "reviewer2"),
                      (HTML / "E5T2_review_annotator_1_reviewer1 (1).csv", "E5T2_review_reviewer1_reexport_with_timing.csv", "reviewer1"),
                      (HTML / "E5T2_review_annotator_2_reviewer2 (1).csv", "E5T2_review_reviewer2_reexport_with_timing.csv", "reviewer2")]:
    sheet = rows(src)
    for r in sheet:
        r["reviewer"] = who  # names replaced by role; the article states who the reviewers are
    write(f"provenance/{dst}", sheet)
for d, sub in ((F1, "freeze_20261128_first"), (F2, "freeze_20261213_amended")):  # manifests verbatim (hashes)
    for name in ("FREEZE_MANIFEST.json", "SHA256SUMS", "E5_questions.csv"):
        shutil.copy2(d / name, OUT / "provenance" / sub / name)

# ---- checksums of every released file ------------------------------------------------------------------------------
files = sorted(p for p in OUT.rglob("*") if p.is_file())
(OUT / "SHA256SUMS").write_text("".join(f"{sha(p)}  {p.relative_to(OUT).as_posix()}\n" for p in files), encoding="utf-8")

c = Counter((r["subset"], r["split"], r["stratum"]) for r in out)
print(VERSION, len(docs), "documents;", len(out), "questions;", dict(c))
print("changed from draft", Counter((r["subset"], r["answer_change_source"]) for r in out if r["answer_changed_from_draft"] == "true"),
      "| extraction_failed_original", len(ef_original), "gold_evidence_amended", len(amended), "both", len(ef_original & amended))
