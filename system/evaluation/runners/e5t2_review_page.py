"""Self-contained HTML page for the E5-T2 human review (one per annotator slot).

Each question shows the original PDF page with the mapped table region boxed in red, the question and the drafted
answer, and the four yes/no checks in plain Vietnamese. No AI verdict is shown. Answers autosave in the browser and
export to CSV with a timestamp per question (provenance of the human pass).

  python -m evaluation.runners.e5t2_review_page
"""
import base64
import csv
import html
import io
import json
from pathlib import Path

import openpyxl
import pymupdf
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
T2 = ROOT / 'research_evaluation_20261030/runs/E5T2'
DOCS = ROOT / 'research_evaluation_20261030/runs/E5/documents_extra'
PKG = T2 / 'review_package_20261128'


def _page_jpeg(file, page, boxes):
    with pymupdf.open(DOCS / file) as doc:
        pix = doc[page - 1].get_pixmap(dpi=110)
    img = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    draw = ImageDraw.Draw(img)
    for b in boxes:  # pipeline bboxes are page-normalized to 0..1000
        x0, y0, x1, y1 = (b[0] * img.width / 1000, b[1] * img.height / 1000, b[2] * img.width / 1000, b[3] * img.height / 1000)
        draw.rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], outline=(220, 0, 0), width=4)
    return img


def main():
    rows = list(openpyxl.load_workbook(PKG / 'E5T2_review_annotator_1.xlsx', read_only=True).active.iter_rows(values_only=True))
    h = rows[0]
    drafts = [dict(zip(h, r)) for r in rows[1:] if r[0]]
    qid_by_draft = {m['draft_id']: m['question_id'] for m in csv.DictReader((T2 / 'E5T2_gold_mapping.csv').open(encoding='utf-8-sig'))}
    boxes = {g['question_id']: [i['region'] for i in g['gold_evidence'] if i.get('region')]
             for g in map(json.loads, (T2 / 'E5T2_gold_evidence.jsonl').open(encoding='utf-8'))}
    items = []
    (PKG / 'review_pages').mkdir(exist_ok=True)  # images beside the page keep the HTML small (live-reload servers choke on 19 MB)
    for d in drafts:
        b = boxes.get(qid_by_draft.get(d['draft_id']), [])
        _page_jpeg(d['file'], int(d['page']), b).save(PKG / 'review_pages' / f'{d["draft_id"]}.jpg', quality=72)
        items.append(dict(id=d['draft_id'], file=d['file'], page=int(d['page']), stratum=d['stratum'] or '',
                          q=d['question'] or '', a=d['answer'] or '', unit=d['unit'] or '',
                          hint=d.get('structure_needed') or '', img=f'review_pages/{d["draft_id"]}.jpg'))
    assert len(items) == 103
    for slot in (1, 2):
        out = PKG / f'E5T2_review_page_annotator_{slot}.html'
        out.write_text(PAGE.replace('__SLOT__', str(slot)).replace('__DATA__', json.dumps(items, ensure_ascii=False)), encoding='utf-8')
        print(out, round(out.stat().st_size / 1e6, 1), 'MB')


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Duyệt E5-T2 · người __SLOT__</title>
<style>
body{font-family:system-ui,Segoe UI,sans-serif;margin:0;background:#f4f4f2;color:#1d1d1b}
header{position:sticky;top:0;background:#fff;border-bottom:1px solid #ddd;padding:10px 16px;display:flex;gap:12px;align-items:center;flex-wrap:wrap;z-index:2}
main{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(320px,1fr);gap:16px;padding:16px;max-width:1500px;margin:auto}
.img{background:#fff;border:1px solid #ddd;overflow:auto;max-height:calc(100vh - 90px)}
.img img{width:100%;display:block}
.panel{background:#fff;border:1px solid #ddd;padding:16px;align-self:start}
.q{font-size:17px;font-weight:600;margin:6px 0 10px}
.a{font-size:16px;background:#fff6d6;padding:8px;border-radius:4px}
.meta{color:#666;font-size:13px}
fieldset{border:1px solid #e3e3e3;margin:10px 0;padding:8px 10px}
legend{font-weight:600;font-size:14px}
.help{font-size:13px;color:#555;margin:2px 0 6px}
label{margin-right:14px;font-size:15px}
textarea,input[type=text],select{width:100%;box-sizing:border-box;font:inherit;padding:6px}
button{font:inherit;padding:6px 12px;cursor:pointer}
.done{color:#0a7a2f}
@media(max-width:900px){main{grid-template-columns:1fr}.img{max-height:none}}
</style></head><body>
<header><b>Duyệt E5-T2 · người __SLOT__</b>
<input id="who" type="text" placeholder="Tên người duyệt" style="width:180px">
<button id="prev">◀ Trước</button><span id="pos"></span><button id="next">Sau ▶</button>
<select id="jump" style="width:auto"></select><span id="prog" class="meta"></span>
<button id="export">Xuất CSV</button></header>
<main><div class="img"><img id="img" alt="trang PDF"></div>
<div class="panel"><div class="meta" id="src"></div><div class="q" id="q"></div>
<div>Đáp án cần kiểm tra:</div><div class="a" id="a"></div>
<div class="meta" style="margin-top:6px">Gợi ý chỗ cần nhìn: <span id="hint"></span></div>
<fieldset><legend>1. Đáp án có đúng như in trên trang không?</legend>
<div class="help">Tìm giá trị trong khung đỏ (hoặc trên trang). So từng ký tự, đơn vị, dấu ±. Không cần hiểu kỹ thuật.</div>
<label><input type="radio" name="answer_correct" value="yes">Đúng</label><label><input type="radio" name="answer_correct" value="no">Sai</label></fieldset>
<fieldset><legend>2. Có phải nhìn cấu trúc bảng mới trả lời đúng không?</legend>
<div class="help">Thử che tiêu đề cha / nhãn nhóm dòng bên trái / chú thích. Nếu chỉ nhìn mỗi dòng chứa đáp án mà dễ lấy nhầm giá trị khác → <b>Có</b>. Nếu đọc thẳng một dòng là đủ → <b>Không</b>.</div>
<label><input type="radio" name="depends_on_structure" value="yes">Có</label><label><input type="radio" name="depends_on_structure" value="no">Không</label></fieldset>
<fieldset><legend>3. Câu hỏi chỉ có đúng 1 đáp án?</legend>
<div class="help">Nếu trên trang có 2 ô đều khớp câu hỏi → Không.</div>
<label><input type="radio" name="unambiguous" value="yes">Có</label><label><input type="radio" name="unambiguous" value="no">Không</label></fieldset>
<fieldset><legend>4. Nhóm ghi bên trên có đúng không?</legend>
<div class="help">MC = cần nhãn nhóm dòng gộp ở bên trái · MLH = cần tiêu đề 2 tầng (cha + con) · FN = cần chú thích (*1, 1), Note…)</div>
<label><input type="radio" name="stratum_correct" value="yes">Đúng</label><label><input type="radio" name="stratum_correct" value="no">Sai</label>
<div style="margin-top:6px">Nếu sai, nhóm đúng là: <select name="corrected_stratum"><option value=""></option><option>MC</option><option>MLH</option><option>FN</option><option>heading_scope</option><option>none</option></select></div></fieldset>
<div>Đáp án đúng (nếu câu 1 = Sai):</div><input type="text" name="corrected_answer">
<div style="margin-top:8px">Ghi chú (chỗ phân vân, lý do):</div><textarea name="note" rows="3"></textarea>
<div id="status" class="meta" style="margin-top:8px"></div></div></main>
<script>
const D=__DATA__, KEY='e5t2_review___SLOT__', F=['answer_correct','depends_on_structure','unambiguous','stratum_correct','corrected_stratum','corrected_answer','note'];
let S={who:'',ans:{}}; try{S=JSON.parse(localStorage.getItem(KEY))||S}catch(e){}
let i=0, shown=Date.now();
const $=id=>document.getElementById(id), form=document.querySelector('.panel');
function save(){try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}}
function complete(r){return r&&['answer_correct','depends_on_structure','unambiguous','stratum_correct'].every(k=>r[k])}
D.forEach((d,k)=>{const o=document.createElement('option');o.value=k;o.textContent=d.id;$('jump').appendChild(o)});
function render(){const d=D[i],r=S.ans[d.id]||{};$('img').removeAttribute('src');$('img').src=d.img+'?v=2';
 $('src').textContent=`${d.id} · ${d.file} · trang ${d.page} · nhóm ${d.stratum}`;$('q').textContent=d.q;
 $('a').textContent=d.a+(d.unit?' ('+d.unit+')':'');$('hint').textContent=d.hint;$('pos').textContent=`${i+1}/${D.length}`;$('jump').value=i;
 F.forEach(k=>{form.querySelectorAll(`[name=${k}]`).forEach(el=>{if(el.type==='radio')el.checked=r[k]===el.value;else el.value=r[k]||''})});
 const n=D.filter(x=>complete(S.ans[x.id])).length;$('prog').textContent=`đã xong ${n}/${D.length}`;
 $('status').innerHTML=complete(r)?'<span class="done">✓ đã điền đủ</span>':'';shown=Date.now();window.scrollTo(0,0)}
form.addEventListener('input',e=>{const d=D[i];const r=S.ans[d.id]||(S.ans[d.id]={});r[e.target.name]=e.target.value;
 r.seconds=(r.seconds||0)+Math.round((Date.now()-shown)/1000);shown=Date.now();r.saved_at=new Date().toISOString();save();
 const n=D.filter(x=>complete(S.ans[x.id])).length;$('prog').textContent=`đã xong ${n}/${D.length}`;$('status').innerHTML=complete(r)?'<span class="done">✓ đã điền đủ</span>':''});
$('who').value=S.who||'';$('who').oninput=e=>{S.who=e.target.value;save()};
$('prev').onclick=()=>{if(i>0){i--;render()}};$('next').onclick=()=>{if(i<D.length-1){i++;render()}};$('jump').onchange=e=>{i=+e.target.value;render()};
document.addEventListener('keydown',e=>{if(e.target.tagName==='TEXTAREA'||e.target.type==='text')return;if(e.key==='ArrowRight')$('next').click();if(e.key==='ArrowLeft')$('prev').click()});
$('export').onclick=()=>{const cols=['draft_id',...F,'seconds','saved_at','reviewer'];
 const q=v=>'"'+String(v??'').replace(/"/g,'""')+'"';
 const lines=[cols.join(',')].concat(D.map(d=>{const r=S.ans[d.id]||{};return [d.id,...F.map(k=>r[k]),r.seconds,r.saved_at,S.who].map(q).join(',')}));
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['﻿'+lines.join('\n')],{type:'text/csv'}));
 a.download=`E5T2_review_annotator___SLOT___${(S.who||'noname').replace(/\W+/g,'_')}.csv`;a.click()};
render();
</script></body></html>"""

if __name__ == '__main__':
    main()
