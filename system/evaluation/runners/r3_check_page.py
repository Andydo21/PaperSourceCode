"""R3: one-page check of the Gemini grades. Each distinct answer shows the question, reference answer, evidence excerpt,
the answer and the Gemini label with its rationale; the reviewer ticks only the grades that are wrong (and may write the
right label). The arm stays hidden. Ticks autosave in the browser; "Xuất CSV" downloads blind_id, gemini label, flag.

  python -X utf8 -m evaluation.runners.r3_check_page   -> runs/R3/human/R3_check_gemini.html (key: R3_blind_key.json)
"""
import csv
import json
from pathlib import Path

from .r3_g4_end_to_end import OUT


def main():
    out = OUT/'human'
    rows = list(csv.DictReader((out/'R3_annotator_sheet.csv').open(encoding='utf-8-sig')))
    key = json.loads((out/'R3_blind_key.json').read_text(encoding='utf-8'))['key']
    grades = json.loads((OUT/'R3_blind_grades.json').read_text(encoding='utf-8'))
    items = []
    for r in rows:
        g = grades.get(f"{r['question_id']}||{r['candidate_answer']}")
        assert g, r['blind_id']   # every distinct answer was graded
        assert key[r['blind_id']]['question_id'] == r['question_id']
        items.append(dict(id=r['blind_id'], q=r['question'], ref=r['reference_answer'], ev=r['source_evidence_excerpt'],
                          ans=r['candidate_answer'], cit=r['citations'], label=g['label'],
                          leaked=g.get('leaked_claims', 0), why=g.get('rationale', '')))
    data = json.dumps(items, ensure_ascii=False).replace('<', '\\u003c')
    (out/'R3_check_gemini.html').write_text(PAGE.replace('__DATA__', data), encoding='utf-8')
    print(out/'R3_check_gemini.html', len(items))


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kiểm tra nhãn Gemini · R3</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--fg:#1d2430;--mut:#5b6575;--line:#dde2ea;--ok:#1f7a4d;--bad:#b42318;--acc:#2f5bd3}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,Segoe UI,sans-serif}
header{position:sticky;top:0;background:var(--card);border-bottom:1px solid var(--line);padding:10px max(16px,3vw);display:flex;gap:12px;flex-wrap:wrap;align-items:center;z-index:2}
header b{font-size:16px}main{max-width:980px;margin:0 auto;padding:16px max(16px,3vw)}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:0 0 14px}
.card.flag{border-color:var(--bad);box-shadow:0 0 0 2px #b4231822}
.h{display:flex;justify-content:space-between;gap:8px;color:var(--mut);font-size:13px}
.k{color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.04em;margin-top:8px}
.ans{background:#eef3ff;border-radius:6px;padding:6px 8px}
details{margin-top:6px;color:var(--mut);font-size:13px}
.g{margin-top:10px;padding:8px 10px;border-radius:6px;background:#f2f4f7;display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.lab{font-weight:700;padding:1px 8px;border-radius:10px;color:#fff}
.correct{background:var(--ok)}.partial{background:#b7791f}.wrong{background:var(--bad)}.no_answer{background:#667085}
label.chk{margin-left:auto;font-weight:600;color:var(--bad);cursor:pointer;display:flex;gap:6px;align-items:center}
label.chk input{width:20px;height:20px}
.fix{margin-top:8px;display:flex;gap:8px;flex-wrap:wrap}.fix[hidden]{display:none}
select,input[type=text]{font:inherit;padding:4px 6px;border:1px solid var(--line);border-radius:6px}
input[type=text]{flex:1;min-width:200px}button{font:inherit;padding:6px 12px;border-radius:6px;border:1px solid var(--acc);background:var(--acc);color:#fff;cursor:pointer}
button.ghost{background:none;color:var(--acc)}
</style></head><body>
<header><b>Kiểm tra nhãn Gemini · R3</b><span id="prog"></span>
<label><input type="checkbox" id="onlyflag"> chỉ hiện câu đã tích</label>
<input id="who" type="text" placeholder="Tên người kiểm" style="flex:0 1 180px">
<button id="export">Xuất CSV</button></header>
<main><p style="color:var(--mut)">Mặc định coi nhãn Gemini là đúng. Chỉ tích <b>"Gemini chấm sai"</b> ở câu bạn không đồng ý, rồi chọn nhãn đúng (và ghi lý do nếu cần). Tiến độ tự lưu trong trình duyệt. Xong bấm <b>Xuất CSV</b>.</p>
<div id="list"></div></main>
<script>
const D=__DATA__, KEY='r3_check_gemini';
let S={who:'',f:{}};try{S=JSON.parse(localStorage.getItem(KEY))||S}catch(e){}
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}};
const $=id=>document.getElementById(id), list=$('list');
const el=(t,c,txt)=>{const e=document.createElement(t);if(c)e.className=c;if(txt!=null)e.textContent=txt;return e};
function prog(){const n=Object.values(S.f).filter(v=>v.flag).length;$('prog').textContent=`${D.length} câu · đã tích sai ${n}`}
D.forEach(d=>{const c=el('div','card');c.id=d.id;
 const h=el('div','h');h.append(el('span',null,d.id));c.append(h);
 c.append(el('div','k','Câu hỏi'),el('div',null,d.q),el('div','k','Đáp án mẫu'),el('div',null,d.ref),
  el('div','k','Câu trả lời của hệ thống'),el('div','ans',d.ans));
 const det=el('details');det.append(el('summary',null,'Xem evidence'+(d.cit?` (trích dẫn: ${d.cit})`:'')),el('div',null,d.ev));c.append(det);
 const g=el('div','g');g.append(el('span',null,'Gemini:'),el('span','lab '+d.label,d.label),el('span',null,`leak ${d.leaked}`));
 const ck=el('label','chk');const box=el('input');box.type='checkbox';ck.append(box,'Gemini chấm sai');g.append(ck);
 c.append(g,el('div',null,''));c.lastChild.style.cssText='color:var(--mut);font-size:13px;margin-top:4px';c.lastChild.textContent='Lý do Gemini: '+d.why;
 const fix=el('div','fix');const sel=el('select');['','correct','partial','wrong','no_answer'].forEach(v=>{const o=el('option',null,v||'— nhãn đúng —');o.value=v;sel.append(o)});
 const note=el('input');note.type='text';note.placeholder='Lý do (không bắt buộc)';fix.append(sel,note);c.append(fix);
 const st=S.f[d.id]||{};box.checked=!!st.flag;sel.value=st.label||'';note.value=st.note||'';fix.hidden=!box.checked;c.classList.toggle('flag',box.checked);
 const upd=()=>{S.f[d.id]={flag:box.checked,label:sel.value,note:note.value};fix.hidden=!box.checked;c.classList.toggle('flag',box.checked);save();prog();filter()};
 box.onchange=upd;sel.onchange=upd;note.oninput=upd;list.append(c)});
function filter(){const only=$('onlyflag').checked;D.forEach(d=>{$(d.id).hidden=only&&!(S.f[d.id]||{}).flag})}
$('onlyflag').onchange=filter;$('who').value=S.who||'';$('who').oninput=e=>{S.who=e.target.value;save()};
$('export').onclick=()=>{const q=v=>'"'+String(v??'').replace(/"/g,'""')+'"';
 const lines=[['blind_id','gemini_label','gemini_leaked','gemini_wrong','human_label','note','reviewer'].map(q).join(',')]
  .concat(D.map(d=>{const s=S.f[d.id]||{};return [d.id,d.label,d.leaked,s.flag?1:0,s.flag?s.label:d.label,s.note||'',S.who].map(q).join(',')}));
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['﻿'+lines.join('\r\n')],{type:'text/csv'}));
 a.download=`R3_check_gemini_${(S.who||'noname').replace(/\W+/g,'_')}.csv`;a.click()};
prog();
</script></body></html>"""

if __name__ == '__main__':
    main()
