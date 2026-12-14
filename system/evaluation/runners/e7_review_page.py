"""Self-contained HTML grading page for the E7 human sample (one file per annotator, no AI labels, arm hidden).

Answers autosave in the browser (localStorage); "Xuất CSV" downloads a sheet with the same columns as
E7_annotator_<n>.csv so `e7_human_eval adjudicate|score` reads it directly.

  python -m evaluation.runners.e7_review_page [run_dir]   (default runs/E7/sample60)
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / 'research_evaluation_20261030/runs/E7/sample60'


def main(run_dir=DEFAULT):
    run_dir = Path(run_dir)
    for slot in (1, 2):
        rows = list(csv.DictReader((run_dir / f'E7_annotator_{slot}.csv').open(encoding='utf-8-sig')))
        assert rows and all(not r['label'] for r in rows), 'sheet must be blank'
        data = json.dumps(dict(cols=list(rows[0]), rows=rows), ensure_ascii=False).replace('<', '\\u003c')
        out = run_dir / f'E7_review_page_annotator_{slot}.html'
        out.write_text(PAGE.replace('__SLOT__', str(slot)).replace('__DATA__', data), encoding='utf-8')
        print(out, len(rows))


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chấm E7 · người __SLOT__</title>
<style>
body{font-family:system-ui,Segoe UI,sans-serif;margin:0;background:#f4f4f2;color:#1d1d1b;font-size:15px}
header{position:sticky;top:0;background:#fff;border-bottom:1px solid #ddd;padding:10px 16px;display:flex;gap:10px;align-items:center;flex-wrap:wrap;z-index:2}
main{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(320px,1fr);gap:16px;padding:16px;max-width:1500px;margin:auto}
.box{background:#fff;border:1px solid #ddd;padding:14px;min-width:0}
.src{max-height:calc(100vh - 110px);overflow:auto}
.src li{margin:4px 0;padding:3px 6px;border-radius:3px}
.src li.cited{background:#e7f1ff}
.src li b{font-family:ui-monospace,Consolas,monospace}
.q{font-size:17px;font-weight:600;margin:4px 0 10px}
.ref{background:#fff6d6;padding:8px;border-radius:4px}
.ans{background:#eef7ee;padding:8px;border-radius:4px;white-space:pre-wrap}
.meta,.help{color:#666;font-size:13px}
fieldset{border:1px solid #e3e3e3;margin:10px 0;padding:8px 10px}
legend{font-weight:600}
label{margin-right:14px}
.num{display:grid;grid-template-columns:1fr 80px;gap:6px 10px;align-items:center}
input[type=number]{width:70px;font:inherit;padding:4px}
textarea,input[type=text]{width:100%;box-sizing:border-box;font:inherit;padding:6px}
button{font:inherit;padding:6px 12px;cursor:pointer}
.done{color:#0a7a2f}
.warn{color:#a4161a;font-size:14px}
#bad button{padding:2px 6px;font-size:13px}
details{background:#fff;border:1px solid #ddd;margin:0 16px;padding:8px 12px;max-width:1468px;margin-inline:auto}
@media(max-width:900px){main{grid-template-columns:1fr}.src{max-height:none}}
</style></head><body>
<header><b>Chấm E7 · người __SLOT__</b>
<input id="who" type="text" placeholder="Tên người chấm" style="width:180px">
<button id="prev">◀ Trước</button><span id="pos"></span><button id="next">Sau ▶</button>
<select id="jump"></select><span id="prog" class="meta"></span>
<button id="export">Xuất CSV</button><span id="bad" class="warn"></span></header>
<details><summary><b>Hướng dẫn</b> (chấm một mình, không xem phiếu người kia)</summary>
<p><b>Nhãn:</b> Correct = đủ và đúng so với đáp án tham chiếu · Partial = đúng nhưng thiếu ý/điều kiện · Wrong = sai giá trị hoặc sai đối tượng · No Answer = hệ thống từ chối / không trả lời.</p>
<p><b>Đếm ý:</b> mỗi thông tin riêng (một giá trị, một model, một điều kiện) là một ý.<br>
<b>leaked_claims</b>: số ý trong câu trả lời không có trong bất kỳ nguồn nào bên trái.<br>
<b>missing_info_items</b>: số ý của đáp án tham chiếu mà câu trả lời bỏ sót.<br>
<b>cited_claims_total</b>: số ý trong câu trả lời khi có trích dẫn (danh sách citations không rỗng); không có trích dẫn → 0.<br>
<b>unsupported_citations</b>: trong số đó, số ý mà không nguồn nào <i>được trích dẫn</i> (tô xanh bên trái) chứa nó.<br>
No Answer → cả 4 ô số điền 0. Đơn vị đo có trong câu trả lời mà đáp án tham chiếu thiếu thì không trừ điểm.</p></details>
<main><div class="box src"><div class="meta">Nguồn đưa cho hệ thống (tô xanh = được câu trả lời trích dẫn)</div><ol id="srcs" style="padding-left:0;list-style:none"></ol></div>
<div class="box" id="form"><div class="meta" id="id"></div><div class="q" id="q"></div>
<div class="meta">Đáp án tham chiếu</div><div class="ref" id="ref"></div>
<div class="meta" style="margin-top:8px">Câu trả lời cần chấm</div><div class="ans" id="ans"></div>
<div class="meta" id="cit" style="margin-top:4px"></div>
<fieldset><legend>Nhãn</legend>
<label><input type="radio" name="label" value="correct">Correct</label><label><input type="radio" name="label" value="partial">Partial</label><label><input type="radio" name="label" value="wrong">Wrong</label><label><input type="radio" name="label" value="no_answer">No Answer</label></fieldset>
<fieldset><legend>Số ý</legend><div class="num">
<span>leaked_claims (ý không có trong nguồn)</span><input type="number" min="0" name="leaked_claims">
<span>missing_info_items (ý của đáp án bị bỏ sót)</span><input type="number" min="0" name="missing_info_items">
<span>cited_claims_total (ý có trích dẫn)</span><input type="number" min="0" name="cited_claims_total">
<span>unsupported_citations (ý trích dẫn sai nguồn)</span><input type="number" min="0" name="unsupported_citations"></div></fieldset>
<div>Ghi chú</div><textarea name="note" rows="3"></textarea>
<div id="status" class="meta" style="margin-top:8px"></div></div></main>
<section id="outbox" hidden style="max-width:1468px;margin:0 auto 24px;padding:0 16px">
<p class="help">Kết quả CSV. Bấm "Chép" rồi dán vào tin nhắn / file .csv gửi lại (trên link claude.ai không tải file được). Nút không chép được thì bôi đen ô dưới, Ctrl+C.</p>
<button id="copy" type="button">Chép</button> <span id="copied" class="meta"></span>
<textarea id="out" rows="8" readonly style="margin-top:6px"></textarea></section>
<script>
const DATA=__DATA__, D=DATA.rows, KEY='e7_review___SLOT__';
const F=['label','leaked_claims','missing_info_items','cited_claims_total','unsupported_citations','note'];
let S={who:'',ans:{}}; try{S=JSON.parse(localStorage.getItem(KEY))||S}catch(e){}
let i=0; const $=id=>document.getElementById(id), form=$('form');
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}};
const NUMS=['leaked_claims','missing_info_items','cited_claims_total','unsupported_citations'];
const filled=r=>r&&r.label&&NUMS.every(k=>r[k]!==undefined&&r[k]!=='');
function issues(r){const e=[];if(!filled(r))return e;const n=k=>+r[k];
 if(n('unsupported_citations')>n('cited_claims_total'))e.push('Ý trích dẫn sai nguồn không được lớn hơn số ý có trích dẫn (đếm theo ý, không theo số nguồn S#).');
 if(r.label==='no_answer'&&NUMS.some(k=>n(k)!==0))e.push('No Answer: 4 ô số phải là 0. Nếu hệ thống có trả lời một phần thì chọn Partial/Wrong.');
 if(r.label==='partial'&&n('missing_info_items')===0&&!(r.note||'').trim())e.push('Partial nhưng bỏ sót 0 ý: ghi số ý bị thiếu, hoặc ghi lý do Partial vào Ghi chú.');
 if(r.label==='correct'&&n('missing_info_items')>0)e.push('Correct nhưng có ý bị bỏ sót: kiểm tra lại nhãn.');
 return e}
const complete=r=>filled(r)&&!issues(r).length;
D.forEach((d,k)=>{const o=document.createElement('option');o.value=k;o.textContent=d.blind_id;$('jump').appendChild(o)});
function progress(){const n=D.filter(d=>complete(S.ans[d.blind_id])).length;$('prog').textContent=`đã xong ${n}/${D.length}`;
 const bad=D.map((d,k)=>[d,k]).filter(([d])=>issues(S.ans[d.blind_id]).length), b=$('bad');b.textContent='';
 const todo=D.map((d,k)=>[d,k]).filter(([d])=>!filled(S.ans[d.blind_id]));
 const btns=(lst,msg)=>{if(!lst.length)return;b.append(msg);lst.forEach(([d,k])=>{const a=document.createElement('button');a.type='button';a.textContent=d.blind_id;a.onclick=()=>{i=k;render()};b.append(a,' ')})};
 btns(todo,`Chưa chấm xong ${todo.length} câu (thiếu nhãn hoặc ô số): `);btns(bad,`Cần sửa ${bad.length} câu: `);
 const r=S.ans[D[i].blind_id], st=$('status');st.textContent='';
 if(complete(r)){st.innerHTML='<span class="done">✓ đã điền đủ</span>'}
 issues(r).forEach(m=>{const p=document.createElement('div');p.className='warn';p.textContent='⚠ '+m;st.appendChild(p)})}
function render(){const d=D[i],r=S.ans[d.blind_id]||{};
 $('id').textContent=`${d.blind_id} · ${d.question_id} · ${d.stratum||''}`;$('q').textContent=d.question;
 $('ref').textContent=d.reference_answer;$('ans').textContent=d.candidate_answer;$('cit').textContent='citations: '+(d.citations||'(không có)');
 const cited=new Set((d.citations||'').split(/[,\s]+/).filter(Boolean)), ol=$('srcs');ol.textContent='';
 (d.source_evidence_excerpt||'').split(' || ').forEach(s=>{const li=document.createElement('li'),m=s.match(/^\[(S\d+)\]\s*/);
  if(m){const b=document.createElement('b');b.textContent=m[1]+' ';li.appendChild(b);if(cited.has(m[1]))li.className='cited';s=s.slice(m[0].length)}
  li.appendChild(document.createTextNode(s));ol.appendChild(li)});
 form.querySelectorAll('input,textarea').forEach(el=>{if(el.type==='radio')el.checked=r[el.name]===el.value;else el.value=r[el.name]??''});
 $('pos').textContent=`${i+1}/${D.length}`;$('jump').value=i;progress();window.scrollTo(0,0)}
form.addEventListener('input',e=>{const t=e.target;if(!t.name)return;const r=S.ans[D[i].blind_id]||(S.ans[D[i].blind_id]={});
 r[t.name]=t.value;if(t.name==='label'&&t.value==='no_answer')['leaked_claims','missing_info_items','cited_claims_total','unsupported_citations'].forEach(k=>{r[k]='0'});
 if(t.name==='label')render();save();progress()});
$('who').value=S.who||'';$('who').oninput=e=>{S.who=e.target.value;save()};
$('prev').onclick=()=>{if(i>0){i--;render()}};$('next').onclick=()=>{if(i<D.length-1){i++;render()}};$('jump').onchange=e=>{i=+e.target.value;render()};
document.addEventListener('keydown',e=>{if(['TEXTAREA','INPUT','SELECT'].includes(e.target.tagName))return;if(e.key==='ArrowRight')$('next').click();if(e.key==='ArrowLeft')$('prev').click()});
$('export').onclick=()=>{const nb=D.filter(d=>!complete(S.ans[d.blind_id])).length;
 if(nb){$('copied').textContent=`Còn ${nb} câu chưa xong hoặc cần sửa (danh sách đỏ ở thanh trên) — làm xong rồi xuất lại.`}else{$('copied').textContent=''}
 const cols=DATA.cols.includes('reviewer')?DATA.cols:[...DATA.cols,'reviewer'];
 const q=v=>'"'+String(v??'').replace(/"/g,'""')+'"';
 const lines=[cols.map(q).join(',')].concat(D.map(d=>{const r=S.ans[d.blind_id]||{};return cols.map(c=>c==='reviewer'?S.who:(F.includes(c)?r[c]:d[c])).map(q).join(',')}));
 const text=lines.join('\r\n');$('out').value=text;$('outbox').hidden=false;$('outbox').scrollIntoView();
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['﻿'+text],{type:'text/csv'}));
 a.download=`E7_annotator___SLOT___${(S.who||'noname').replace(/\W+/g,'_')}.csv`;a.click()};
$('copy').onclick=()=>{navigator.clipboard.writeText($('out').value).then(()=>{$('copied').textContent='Đã chép'})
 .catch(()=>{$('out').select();$('copied').textContent='Không chép tự động được, bấm Ctrl+C'})};
render();
</script></body></html>"""

if __name__ == '__main__':
    main(*sys.argv[1:])
