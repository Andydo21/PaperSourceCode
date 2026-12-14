"""Self-contained HTML review page for the 60 original E5 questions (one per annotator slot).

Per the advisor's E5 checklist: each reviewer checks the answer and, independently, subject / attribute / value /
unit / condition / source_region against the PDF page (gold region boxed in red), and which table structure the
answer really needs. No AI verdict is shown. Answers autosave in the browser; CSV export carries per-question
no timing (removed at the user's request 2026-11-28).

  python -m evaluation.runners.e5_review_page
"""
import csv
import json
from pathlib import Path

from evaluation.runners.e5t2_review_page import _page_jpeg  # same rendering + red boxes (0..1000 bboxes)
from evaluation.runners import e5t2_review_page as t2

ROOT = Path(__file__).resolve().parents[2]
E5 = ROOT / 'research_evaluation_20261030/runs/E5'
PKG = E5 / 'review_package_20261128'


def main():
    plan = {r['document_id']: r['file'] for r in csv.DictReader((E5 / 'E5_corpus_plan.csv').open(encoding='utf-8-sig'))}
    gold = {g['question_id']: g for g in map(json.loads, (E5 / 'E5_gold_evidence.jsonl').open(encoding='utf-8'))}
    t2.DOCS = E5 / 'documents'
    (PKG / 'review_pages').mkdir(parents=True, exist_ok=True)
    items = []
    for q in csv.DictReader((E5 / 'E5_questions.csv').open(encoding='utf-8-sig')):
        ev = gold[q['question_id']]['gold_evidence']
        page = ev[0]['page'] if ev else 1
        boxes = [x['region'] for x in ev if x.get('region') and x.get('page') == page]
        _page_jpeg(plan[q['document_id']], page, boxes).save(PKG / 'review_pages' / f'{q["question_id"]}.jpg', quality=72)
        items.append(dict(id=q['question_id'], file=plan[q['document_id']], page=page, stratum=q['split'],
                          q=q['question'], a=q['reference_answer'], unit='', img=f'review_pages/{q["question_id"]}.jpg',
                          t={k: q[k] for k in ('subject', 'attribute', 'value', 'unit', 'condition')}))
    assert len(items) == 60
    tpl = (Path(__file__).with_name('e5_review_artifact_template.html')).read_text(encoding='utf-8')
    web = [dict(id=x['id'], file=x['file'], page=x['page'], split=x['stratum'], q=x['q'], a=x['a'], t=x['t'], img=x['img']) for x in items]
    for slot in (1, 2):  # published as claude.ai artifacts; answers saved per reviewer in the artifact db
        out = PKG / f'E5_review_web_annotator_{slot}.html'
        out.write_text(tpl.replace('__SLOT__', str(slot)).replace('__DATA__', json.dumps(web, ensure_ascii=False).replace('<', '\u003c')), encoding='utf-8')
    for slot in (1, 2):
        out = PKG / f'E5_review_page_annotator_{slot}.html'
        out.write_text(PAGE.replace('__SLOT__', str(slot)).replace('__DATA__', json.dumps(items, ensure_ascii=False)), encoding='utf-8')
        print(out)


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Duyệt E5 (60 câu gốc) · người __SLOT__</title>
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
<header><b>Duyệt E5 (60 câu gốc) · người __SLOT__</b>
<input id="who" type="text" placeholder="Tên người duyệt" style="width:180px">
<button id="prev">◀ Trước</button><span id="pos"></span><button id="next">Sau ▶</button>
<select id="jump" style="width:auto"></select><span id="prog" class="meta"></span>
<button id="export">Xuất CSV</button></header>
<main><div class="img"><img id="img" alt="trang PDF"></div>
<div class="panel"><div class="meta" id="src"></div><div class="q" id="q"></div>
<div>Đáp án cần kiểm tra:</div><div class="a" id="a"></div>
<table class="meta" id="tuple" style="margin-top:8px"></table>
<fieldset><legend>1. Đáp án so với trang PDF</legend>
<div class="help">Correct = khớp đủ (giá trị, đơn vị, dấu ±, điều kiện) · Partial = đúng nhưng thiếu một phần/điều kiện · Wrong = sai giá trị hoặc sai đối tượng · No Answer = trang không có đáp án cho câu hỏi.</div>
<label><input type="radio" name="answer_correct" value="correct">Correct</label><label><input type="radio" name="answer_correct" value="partial">Partial</label><label><input type="radio" name="answer_correct" value="wrong">Wrong</label><label><input type="radio" name="answer_correct" value="no_answer">No Answer</label></fieldset>
<fieldset><legend>2. Các trường của đáp án (xem bảng bên dưới câu hỏi)</legend>
<div class="help">Đúng = khớp với trang PDF. Sai thì ghi giá trị đúng vào Ghi chú.</div>
<div>subject: <label><input type="radio" name="subject_ok" value="yes">Đúng</label><label><input type="radio" name="subject_ok" value="no">Sai</label></div>
<div>attribute: <label><input type="radio" name="attribute_ok" value="yes">Đúng</label><label><input type="radio" name="attribute_ok" value="no">Sai</label></div>
<div>value: <label><input type="radio" name="value_ok" value="yes">Đúng</label><label><input type="radio" name="value_ok" value="no">Sai</label></div>
<div>unit: <label><input type="radio" name="unit_ok" value="yes">Đúng</label><label><input type="radio" name="unit_ok" value="no">Sai</label></div>
<div>condition: <label><input type="radio" name="condition_ok" value="yes">Đúng</label><label><input type="radio" name="condition_ok" value="no">Sai</label></div></fieldset>
<fieldset><legend>3. Khung đỏ (source_region) có chứa đáp án không?</legend>
<label><input type="radio" name="region_ok" value="yes">Có</label><label><input type="radio" name="region_ok" value="no">Không</label></fieldset>
<fieldset><legend>4. Đáp án có thật sự cần cấu trúc bảng không?</legend>
<div class="help">Chọn tất cả cái cần: ô gộp (nhãn nhóm dòng), tiêu đề 2 tầng, chú thích. Không cần gì → chọn "Không cần".</div>
<label><input type="checkbox" name="needs_mc" value="yes">Ô gộp</label><label><input type="checkbox" name="needs_mlh" value="yes">Tiêu đề 2 tầng</label><label><input type="checkbox" name="needs_fn" value="yes">Chú thích</label><label><input type="checkbox" name="needs_none" value="yes">Không cần</label></fieldset>
<div>Đáp án đúng (nếu câu 1 khác Correct):</div><input type="text" name="corrected_answer">
<div style="margin-top:8px">Ghi chú (chỗ phân vân, lý do):</div><textarea name="note" rows="3"></textarea>
<div id="status" class="meta" style="margin-top:8px"></div></div></main>
<script>
const D=__DATA__, KEY='e5_review___SLOT__', F=['answer_correct','subject_ok','attribute_ok','value_ok','unit_ok','condition_ok','region_ok','needs_mc','needs_mlh','needs_fn','needs_none','corrected_answer','note'];
let S={who:'',ans:{}}; try{S=JSON.parse(localStorage.getItem(KEY))||S}catch(e){}
let i=0, shown=Date.now();
const $=id=>document.getElementById(id), form=document.querySelector('.panel');
function save(){try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}}
function complete(r){return r&&['answer_correct','subject_ok','attribute_ok','value_ok','unit_ok','condition_ok','region_ok'].every(k=>r[k])&&['needs_mc','needs_mlh','needs_fn','needs_none'].some(k=>r[k]==='yes')}
D.forEach((d,k)=>{const o=document.createElement('option');o.value=k;o.textContent=d.id;$('jump').appendChild(o)});
function render(){const d=D[i],r=S.ans[d.id]||{};$('img').removeAttribute('src');$('img').src=d.img+'?v=2';
 $('src').textContent=`${d.id} · ${d.file} · trang ${d.page} · split ${d.stratum}`;$('q').textContent=d.q;
 $('a').textContent=d.a+(d.unit?' ('+d.unit+')':'');$('tuple').innerHTML=['subject','attribute','value','unit','condition'].map(k=>`<tr><td><b>${k}</b></td><td>${(d.t[k]||'').replace(/</g,'&lt;')}</td></tr>`).join('');$('pos').textContent=`${i+1}/${D.length}`;$('jump').value=i;
 F.forEach(k=>{form.querySelectorAll(`[name=${k}]`).forEach(el=>{if(el.type==='radio')el.checked=r[k]===el.value;else if(el.type==='checkbox')el.checked=r[k]==='yes';else el.value=r[k]||''})});
 const n=D.filter(x=>complete(S.ans[x.id])).length;$('prog').textContent=`đã xong ${n}/${D.length}`;
 $('status').innerHTML=complete(r)?'<span class="done">✓ đã điền đủ</span>':'';shown=Date.now();window.scrollTo(0,0)}
form.addEventListener('input',e=>{const d=D[i];const r=S.ans[d.id]||(S.ans[d.id]={});r[e.target.name]=e.target.type==='checkbox'?(e.target.checked?'yes':''):e.target.value;
 save();
 const n=D.filter(x=>complete(S.ans[x.id])).length;$('prog').textContent=`đã xong ${n}/${D.length}`;$('status').innerHTML=complete(r)?'<span class="done">✓ đã điền đủ</span>':''});
$('who').value=S.who||'';$('who').oninput=e=>{S.who=e.target.value;save()};
$('prev').onclick=()=>{if(i>0){i--;render()}};$('next').onclick=()=>{if(i<D.length-1){i++;render()}};$('jump').onchange=e=>{i=+e.target.value;render()};
document.addEventListener('keydown',e=>{if(e.target.tagName==='TEXTAREA'||e.target.type==='text')return;if(e.key==='ArrowRight')$('next').click();if(e.key==='ArrowLeft')$('prev').click()});
$('export').onclick=()=>{const cols=['draft_id',...F,'reviewer'];
 const q=v=>'"'+String(v??'').replace(/"/g,'""')+'"';
 const lines=[cols.join(',')].concat(D.map(d=>{const r=S.ans[d.id]||{};return [d.id,...F.map(k=>r[k]),S.who].map(q).join(',')}));
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['﻿'+lines.join('\n')],{type:'text/csv'}));
 a.download=`E5_review_annotator___SLOT___${(S.who||'noname').replace(/\W+/g,'_')}.csv`;a.click()};
render();
</script></body></html>"""

if __name__ == '__main__':
    main()
