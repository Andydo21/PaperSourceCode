"""E5-T2 drafting (see research_evaluation_20261030/runs/E5T2/PROTOCOL.md).

Gemini reads the rendered PDF page image only (no Surya OCR, grid or pods) and drafts questions whose answer depends
on a merged row label (MC), a parent column header (MLH) or a footnote (FN). Drafts are NOT gold: two humans review
them against the PDF before anything is frozen or run.

  python -m evaluation.runners.e5t2_draft draft  [--pages-per-doc 12]   # resumable, stops on the per-day quota
  python -m evaluation.runners.e5t2_draft sheets                        # blank review workbooks for 2 annotators
"""
import base64, csv, json, os, random, re, sys, time
from pathlib import Path

import pymupdf
import requests

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / 'research_evaluation_20261030/runs/E5/documents_extra'
OUT = ROOT / 'research_evaluation_20261030/runs/E5T2'
RAW = OUT / 'E5T2_drafts_raw.jsonl'
URL = 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions'
MODEL = 'gemini-3.5-flash-lite'
SEED = 20261128
STRATA = ('MC', 'MLH', 'FN')

PROMPT = """You are building a test set for reading technical datasheet tables. Look ONLY at this page image.

Write questions whose correct answer can be read from a table on this page AND depends on table structure:
- MC: the answer cell lies under a row-group label that spans several rows (merged cell). The question must name that
  row-group label; without it the row is ambiguous (e.g. the same sub-row name appears under several groups).
- MLH: the answer column is identified only by a parent header together with a child header (multi-level header),
  e.g. "Max. speed" > "Axis 2". The question must name both levels.
- FN: the answer, or a condition attached to it, is given in a footnote referenced by a mark (*, 1), a, note) in the
  table. The question must ask for something that is only correct if the footnote is read.

Rules: each question names the exact product/model so it has ONE answer; copy the answer value and unit exactly as
printed; never invent values; skip a stratum if this page has no true example of it; at most 2 questions per stratum.
If the page has no table with such structure, return an empty list.

Return JSON: {"items": [{"stratum": "MC|MLH|FN", "question": "...", "answer": "...", "unit": "...",
"condition": "... or empty", "structure_needed": "the row-group label / parent header / footnote text the answer
depends on", "why_flat_fails": "what goes wrong if only the answer row/cell is read", "table_title": "..."}]}"""


FN_RAW = OUT / 'E5T2_drafts_fn_raw.jsonl'
FN_PROMPT = """You are building a test set for reading technical datasheet tables. Look ONLY at this page image.

Find table values that carry a footnote mark (*, *1, 1), (1), a, Note 2) etc.) where the footnote CHANGES or QUALIFIES
the value: a different value under some condition, a measurement condition, a limit, an exception, or the model it
applies to. Write questions whose correct answer is only complete if the footnote is read together with the cell.

Good: "What is the maximum linear speed of the CRX-10iA/L, and what is it in high speed mode?" (cell 1000 mm/s, footnote
*1: 2000 mm/s in high speed mode). Bad: "What does footnote 2 say?" or any question answerable from the cell alone.

Rules: name the exact product/model; copy values and units exactly as printed; never invent; at most 3 questions; if
no footnote qualifies a table value on this page, return an empty list.

Return JSON: {"items": [{"stratum": "FN", "question": "...", "answer": "cell value + what the footnote adds",
"unit": "...", "condition": "the footnote text that applies", "structure_needed": "footnote mark and the cell it is
attached to", "why_flat_fails": "what goes wrong if the footnote is not linked to the cell", "table_title": "..."}]}"""
FN_MARK = re.compile(r'^\s*(\*\s*\d|\*\s|\d\)|\(\d\)|note\s*\d|[a-e]\))', re.I | re.M)


def footnote_pages():
    """Table pages whose text has footnote-style lines (PyMuPDF only, independent of our pipeline)."""
    plan = []
    for pdf in sorted(DOCS.glob('*.pdf')):
        with pymupdf.open(pdf) as doc:
            plan += [(pdf.name, i + 1) for i, p in enumerate(doc) if p.find_tables().tables and FN_MARK.search(p.get_text())]
    return plan


def _env():
    for line in (ROOT / '.env').read_text(encoding='utf-8').splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            k, v = line.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def table_pages(pages_per_doc):
    """Pages with a PyMuPDF-detected table (independent of our pipeline), sampled with a fixed seed per document."""
    plan = []
    for pdf in sorted(DOCS.glob('*.pdf')):
        doc = pymupdf.open(pdf)
        pages = [i + 1 for i, p in enumerate(doc) if p.find_tables().tables] or list(range(1, doc.page_count + 1))
        rng = random.Random(f'{SEED}:{pdf.name}')
        plan += [(pdf.name, p) for p in sorted(rng.sample(pages, min(pages_per_doc, len(pages))))]
    return plan


def _page_png(name, page):
    with pymupdf.open(DOCS / name) as doc:
        return doc[page - 1].get_pixmap(dpi=150).tobytes('png')


def draft(pages_per_doc=12, rpm=14.0, raw=RAW, prompt=PROMPT, plan=None):
    _env()
    key = os.environ['GEMINI_API_KEY']
    OUT.mkdir(parents=True, exist_ok=True)
    done = {(r['file'], r['page']) for r in map(json.loads, raw.open(encoding='utf-8'))} if raw.exists() else set()
    plan = [x for x in (plan or table_pages(pages_per_doc)) if x not in done]
    print(f'{len(done)} pages done, {len(plan)} to draft', flush=True)
    last = 0.0
    for name, page in plan:
        img = base64.b64encode(_page_png(name, page)).decode()
        body = dict(model=MODEL, temperature=0.0, max_tokens=4096, response_format={'type': 'json_object'},
                    messages=[{'role': 'user', 'content': [{'type': 'text', 'text': prompt},
                              {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{img}'}}]}])
        while True:
            time.sleep(max(0.0, 60.0 / rpm - (time.monotonic() - last)))
            last = time.monotonic()
            t = time.perf_counter()
            resp = requests.post(URL, headers={'Authorization': f'Bearer {key}'}, json=body, timeout=180)
            if resp.status_code == 429:
                if 'PerDay' in resp.text:
                    raise SystemExit('Gemini daily quota exhausted; rerun after the reset (finished pages are kept)')
                time.sleep(60)
                continue
            break
        rec = dict(file=name, page=page, model=MODEL, status=resp.status_code, ms=round((time.perf_counter() - t) * 1000))
        if resp.ok:
            data = resp.json()
            rec['usage'] = data.get('usage')
            try:
                parsed = json.loads(data['choices'][0]['message']['content'] or '{}')
                rec['items'] = (parsed.get('items') if isinstance(parsed, dict) else parsed) or []  # model sometimes returns the bare list
            except json.JSONDecodeError as e:
                rec.update(items=[], parse_error=str(e), raw=data['choices'][0]['message']['content'][:2000])
        else:
            rec.update(items=[], error=resp.text[:500])
        if resp.ok:  # errors are not recorded as done, so a rerun retries them
            with raw.open('a', encoding='utf-8') as f:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        print(name, page, resp.status_code, len(rec['items']), [i.get('stratum') for i in rec['items']], flush=True)
    write_drafts(raw)


def write_drafts(raw=RAW):
    fn = raw == FN_RAW
    rows = []
    for r in map(json.loads, raw.open(encoding='utf-8')):
        for it in r['items']:
            if it.get('stratum') in STRATA and it.get('question') and it.get('answer'):
                rows.append(dict(file=r['file'], page=r['page'], **{k: it.get(k, '') for k in (
                    'stratum', 'table_title', 'question', 'answer', 'unit', 'condition', 'structure_needed', 'why_flat_fails')}))
    for i, r in enumerate(rows, 1):
        r['draft_id'] = f'{"T2F" if fn else "T2D"}_{i:03d}'
    cols = ['draft_id', 'file', 'page', 'stratum', 'table_title', 'question', 'answer', 'unit', 'condition',
            'structure_needed', 'why_flat_fails']
    with (OUT / ('E5T2_drafts_fn.csv' if fn else 'E5T2_drafts.csv')).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows([{c: r[c] for c in cols} for r in rows])
    from collections import Counter
    print('drafts:', len(rows), Counter(r['stratum'] for r in rows), flush=True)
    return rows


WIDTHS = dict(draft_id=10, file=18, page=6, stratum=9, table_title=24, question=48, answer=28, unit=8, condition=28,
              structure_needed=30, why_flat_fails=42, answer_correct=11, depends_on_structure=11, unambiguous=11,
              stratum_correct=11, corrected_answer=22, corrected_stratum=14, note=30)


def _layout(ws, header_row=1):
    """Readable sheet: fixed widths, wrapped text, top-aligned, wrapped header."""
    from openpyxl.styles import Alignment
    for cell in ws[header_row]:
        if cell.value in WIDTHS:
            ws.column_dimensions[cell.column_letter].width = WIDTHS[cell.value]
        cell.alignment = Alignment(wrap_text=True, vertical='center')
    ws.row_dimensions[header_row].height = 32
    for row in ws.iter_rows(min_row=header_row + 1):
        ws.row_dimensions[row[0].row].height = 30  # two lines; the full text is in the formula bar
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical='top')


def sheets():
    """One blank workbook per reviewer. The drafted answer is shown because it is what is being verified; no AI grade
    or other reviewer's answer is included."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    rows = list(csv.DictReader((OUT / 'E5T2_drafts.csv').open(encoding='utf-8-sig')))
    if (OUT / 'E5T2_drafts_fn.csv').exists():  # footnote-targeted round (T2F_###)
        rows += list(csv.DictReader((OUT / 'E5T2_drafts_fn.csv').open(encoding='utf-8-sig')))
    pre = OUT / 'E5T2_ai_prescreen.csv'
    if pre.exists():  # drop AI-rejected drafts only; the AI verdict itself is never shown to reviewers
        rejected = {r['draft_id'] for r in csv.DictReader(pre.open(encoding='utf-8-sig')) if r['ai_prescreen'] == 'reject'}
        rows = [r for r in rows if r['draft_id'] not in rejected]
    edits = OUT / 'E5T2_claude_edits.csv'
    if edits.exists():  # show the edited wording; the original draft stays in E5T2_drafts.csv
        ed = {e['draft_id']: e for e in csv.DictReader(edits.open(encoding='utf-8-sig'))}
        for r in rows:
            e = ed.get(r['draft_id'])
            if e:
                r.update(question=e['question_final'], answer=e['answer_final'], unit=e['unit_final'], stratum=e['stratum_final'])
    inputs =('answer_correct', 'depends_on_structure', 'unambiguous', 'stratum_correct', 'corrected_answer',
              'corrected_stratum', 'note')
    for k in (1, 2):
        wb = Workbook(); ws = wb.active; ws.title = 'E5T2_review'
        lead = ['draft_id', 'file', 'page', 'stratum', 'question', 'answer', 'unit']  # input columns next to what they judge
        cols = lead + list(inputs) + [c for c in rows[0] if c not in lead]
        ws.append(cols)
        for c in ws[1]: c.font = Font(bold=True)
        for r in rows: ws.append([r.get(c, '') for c in cols])
        for i, c in enumerate(cols, 1):
            if c in inputs:
                ws.cell(1, i).fill = PatternFill('solid', fgColor='FFF2CC')
                choices = '"yes,no"' if c in inputs[:4] else '"MC,MLH,FN"' if c == 'corrected_stratum' else None
                if choices:
                    dv = DataValidation(type='list', formula1=choices, allow_blank=True); ws.add_data_validation(dv)
                    dv.add(f'{ws.cell(2, i).coordinate}:{ws.cell(len(rows) + 1, i).coordinate}')
        ws.freeze_panes = 'D2'
        _layout(ws)
        wb.save(OUT / f'E5T2_review_annotator_{k}.xlsx')
    print('sheets written for', len(rows), 'drafts')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'draft'
    if cmd == 'draft':
        draft(int(sys.argv[sys.argv.index('--pages-per-doc') + 1]) if '--pages-per-doc' in sys.argv else 12)
    elif cmd == 'draft-fn':  # footnote-targeted round (PROTOCOL deviation log, 2026-11-28)
        draft(raw=FN_RAW, prompt=FN_PROMPT, plan=footnote_pages())
    elif cmd == 'sheets':
        sheets()
    elif cmd == 'collect':
        write_drafts()
