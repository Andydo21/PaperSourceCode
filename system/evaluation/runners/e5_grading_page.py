"""Blind human grading of the E5 test answers against the human-reviewed gold (E5_questions.csv, 2026-11-28).

One item per unique (question_id, answer) -- the same key the Gemini grader used -- so config and evidence mode stay
hidden; no AI label is shown. Writes blank sheets, a manifest and one HTML page per annotator.

  python -m evaluation.runners.e5_grading_page
"""
import csv
import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E5 = ROOT / 'research_evaluation_20261030/runs/E5'
OUT = E5 / 'human_grading_20261128'
SEED = 20261128
COLS = ['blind_id', 'question_id', 'question', 'reference_answer', 'gold_tuple', 'candidate_answer',
        'label', 'leaked_claims', 'note']


def main():
    qcsv = E5 / 'E5_questions.csv'
    gold = {r['question_id']: r for r in csv.DictReader(qcsv.open(encoding='utf-8-sig'))}
    ev = {}
    for line in (E5 / 'E5_gold_evidence.jsonl').open(encoding='utf-8'):
        g = json.loads(line)
        ev[g['question_id']] = [dict(page=e.get('page'), breadcrumb=' > '.join(e.get('breadcrumb') or [])[:300],
                                     text=e.get('text') or '') for e in g['gold_evidence']]
    keys = {}
    for line in (E5 / 'E5_test_raw_qwen7b.jsonl').open(encoding='utf-8'):
        r = json.loads(line)
        keys.setdefault((r['question_id'], (r.get('final_answer') or '').strip()), None)
    keys = sorted(keys)
    random.Random(SEED).shuffle(keys)
    rows = []
    for n, (qid, ans) in enumerate(keys, 1):
        g = gold[qid]
        assert g['split'] == 'test' and g['adjudication_status'] == 'agreed', qid
        tup = '; '.join(f'{k}={g[k]}' for k in ('subject', 'attribute', 'value', 'unit', 'condition') if g[k])
        rows.append(dict(blind_id=f'G{n:03d}', question_id=qid, question=g['question'],
                         reference_answer=g['reference_answer'], gold_tuple=tup, candidate_answer=ans,
                         label='', leaked_claims='', note=''))
    OUT.mkdir(exist_ok=True)
    for slot in (1, 2):
        with (OUT / f'E5_test_grading_annotator_{slot}.csv').open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, COLS)
            w.writeheader()
            w.writerows(rows)
        data = json.dumps(dict(cols=COLS, rows=rows, ev={q: ev[q] for q in {r['question_id'] for r in rows}}),
                          ensure_ascii=False).replace('<', '\\u003c')
        (OUT / f'E5_grading_page_annotator_{slot}.html').write_text(
            PAGE.replace('__SLOT__', str(slot)).replace('__DATA__', data), encoding='utf-8')
    (OUT / 'MANIFEST.json').write_text(json.dumps(dict(
        seed=SEED, items=len(rows), questions=len({r['question_id'] for r in rows}),
        key='question_id||final_answer.strip() (same as E5_test_blind_grades.json)',
        gold_file='E5_questions.csv', gold_sha256=hashlib.sha256(qcsv.read_bytes()).hexdigest(),
        hidden=['config_id', 'evidence_mode', 'AI grade']), indent=2), encoding='utf-8')
    print(OUT, len(rows))


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chấm E5 · người __SLOT__</title>
<style>
:root{--bg:#f4f4f2;--fg:#1d1d1b;--card:#fff;--line:#ddd;--mute:#666;--ref:#fff6d6;--ans:#eef7ee;--ok:#0a7a2f;--bad:#a4161a}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#1b1c1a;--fg:#e8e8e4;--card:#262725;--line:#3a3b38;--mute:#a3a39d;--ref:#3a3420;--ans:#22331f;--ok:#6fd08c;--bad:#ff8a8a;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#1b1c1a;--fg:#e8e8e4;--card:#262725;--line:#3a3b38;--mute:#a3a39d;--ref:#3a3420;--ans:#22331f;--ok:#6fd08c;--bad:#ff8a8a;color-scheme:dark}
body{font-family:system-ui,Segoe UI,sans-serif;margin:0;background:var(--bg);color:var(--fg);font-size:15px}
header{position:sticky;top:0;background:var(--card);border-bottom:1px solid var(--line);padding:10px max(16px,env(safe-area-inset-left,0px));display:flex;gap:10px;align-items:center;flex-wrap:wrap;z-index:2}
main{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(300px,1fr);gap:16px;padding:16px max(16px,env(safe-area-inset-right,0px)) 16px max(16px,env(safe-area-inset-left,0px));max-width:1500px;margin:auto}
.box{background:var(--card);border:1px solid var(--line);padding:14px;min-width:0}
.src{max-height:calc(100vh - 110px);overflow:auto}
pre{white-space:pre-wrap;tab-size:28;font:13px/1.45 ui-monospace,Consolas,monospace;margin:4px 0 12px}
.q{font-size:17px;font-weight:600;margin:4px 0 10px}
.ref{background:var(--ref);padding:8px;border-radius:4px}
.ans{background:var(--ans);padding:8px;border-radius:4px;white-space:pre-wrap}
.meta,.help{color:var(--mute);font-size:13px}
fieldset{border:1px solid var(--line);margin:10px 0;padding:8px 10px}
legend{font-weight:600} label{margin-right:14px;display:inline-block;padding:3px 0}
input[type=number]{width:70px;font:inherit;padding:4px}
textarea,input[type=text]{width:100%;box-sizing:border-box;font:inherit;padding:6px}
button{font:inherit;padding:6px 12px;cursor:pointer}
.done{color:var(--ok)} .warn{color:var(--bad);font-size:14px} #bad button{padding:2px 6px;font-size:13px}
details{background:var(--card);border:1px solid var(--line);padding:8px 12px;max-width:1468px;margin:0 auto}
@media(max-width:900px){main{grid-template-columns:1fr}.src{max-height:none}}
</style></head><body>
<header><b>Chấm E5 test · người __SLOT__</b>
<input id="who" type="text" placeholder="Tên người chấm" style="width:180px">
<button id="prev">◀ Trước</button><span id="pos"></span><button id="next">Sau ▶</button>
<select id="jump"></select><span id="prog" class="meta"></span>
<button id="export">Xuất CSV</button><span id="bad" class="warn"></span></header>
<details><summary><b>Hướng dẫn</b> (chấm một mình, không xem phiếu người kia)</summary>
<p>So câu trả lời với <b>đáp án tham chiếu</b> (đã được duyệt). Bảng gốc bên trái để kiểm tra.</p>
<p><b>Correct</b> = đúng giá trị, đúng đối tượng/điều kiện · <b>Partial</b> = đúng một phần (thiếu giá trị, thiếu điều kiện) · <b>Wrong</b> = sai giá trị, hoặc lấy giá trị của model/trục/điều kiện khác · <b>No Answer</b> = từ chối / “not available” / rỗng.</p>
<p><b>leaked_claims</b> = số giá trị trong câu trả lời bị gán nhầm sang đối tượng / model / trục / điều kiện khác (lấy nhầm ô của bảng). No Answer → 0.<br>
Thiếu hoặc thừa đơn vị mà con số đúng thì không trừ. Cách viết khác nhưng cùng nghĩa (±0.02 mm = 0.02 mm repeatability) vẫn là Correct.</p></details>
<main><div class="box src"><div class="meta">Bảng/đoạn gốc chứa đáp án (gold evidence)</div><div id="srcs"></div></div>
<div class="box" id="form"><div class="meta" id="id"></div><div class="q" id="q"></div>
<div class="meta">Đáp án tham chiếu</div><div class="ref" id="ref"></div><div class="meta" id="tup" style="margin-top:4px"></div>
<div class="meta" style="margin-top:8px">Câu trả lời cần chấm</div><div class="ans" id="ans"></div>
<fieldset><legend>Nhãn</legend>
<label><input type="radio" name="label" value="correct">Correct</label><label><input type="radio" name="label" value="partial">Partial</label><label><input type="radio" name="label" value="wrong">Wrong</label><label><input type="radio" name="label" value="no_answer">No Answer</label></fieldset>
<fieldset><legend>leaked_claims (giá trị gán nhầm đối tượng/điều kiện)</legend><input type="number" min="0" name="leaked_claims"></fieldset>
<div>Ghi chú</div><textarea name="note" rows="3"></textarea>
<div id="status" class="meta" style="margin-top:8px"></div></div></main>
<section id="outbox" hidden style="max-width:1468px;margin:0 auto 24px;padding:0 16px">
<p class="help">Kết quả CSV. Bấm "Chép" rồi dán vào tin nhắn / file .csv gửi lại. Nút không chép được thì bôi đen ô dưới, Ctrl+C.</p>
<button id="copy" type="button">Chép</button> <span id="copied" class="meta"></span>
<textarea id="out" rows="8" readonly style="margin-top:6px"></textarea></section>
<script>
const DATA=__DATA__, D=DATA.rows, KEY='e5_grading___SLOT__', F=['label','leaked_claims','note'];
let S={who:'',ans:{}}; try{S=JSON.parse(localStorage.getItem(KEY))||S}catch(e){}
let i=0; const $=id=>document.getElementById(id), form=$('form');
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}};
const filled=r=>r&&r.label&&r.leaked_claims!==undefined&&r.leaked_claims!=='';
function issues(r){const e=[];if(!filled(r))return e;const n=+r.leaked_claims;
 if(!(n>=0&&Number.isInteger(n)))e.push('leaked_claims phải là số nguyên ≥ 0.');
 if(r.label==='no_answer'&&n!==0)e.push('No Answer: leaked_claims phải là 0.');
 if(r.label==='correct'&&n>0)e.push('Correct nhưng có giá trị gán nhầm: kiểm tra lại nhãn (Partial/Wrong).');
 if(r.label==='partial'&&!(r.note||'').trim())e.push('Partial: ghi ngắn vào Ghi chú thiếu ý gì.');
 return e}
const complete=r=>filled(r)&&!issues(r).length;
D.forEach((d,k)=>{const o=document.createElement('option');o.value=k;o.textContent=d.blind_id;$('jump').appendChild(o)});
function progress(){const n=D.filter(d=>complete(S.ans[d.blind_id])).length;$('prog').textContent=`đã xong ${n}/${D.length}`;
 const bad=D.map((d,k)=>[d,k]).filter(([d])=>issues(S.ans[d.blind_id]).length), b=$('bad');b.textContent='';
 if(bad.length){b.append(`Cần sửa ${bad.length} câu: `);bad.forEach(([d,k])=>{const a=document.createElement('button');a.type='button';a.textContent=d.blind_id;a.onclick=()=>{i=k;render()};b.append(a,' ')})}
 const r=S.ans[D[i].blind_id], st=$('status');st.textContent='';
 if(complete(r)){const s=document.createElement('span');s.className='done';s.textContent='✓ đã điền đủ';st.appendChild(s)}
 issues(r).forEach(m=>{const p=document.createElement('div');p.className='warn';p.textContent='⚠ '+m;st.appendChild(p)})}
function render(){const d=D[i],r=S.ans[d.blind_id]||{};
 $('id').textContent=`${d.blind_id} · ${d.question_id}`;$('q').textContent=d.question;
 $('ref').textContent=d.reference_answer;$('tup').textContent=d.gold_tuple;$('ans').textContent=d.candidate_answer||'(rỗng)';
 const box=$('srcs');box.textContent='';(DATA.ev[d.question_id]||[]).forEach(e=>{const h=document.createElement('div');h.className='meta';
  h.textContent=`trang ${e.page} · ${e.breadcrumb}`;const p=document.createElement('pre');p.textContent=e.text;box.append(h,p)});
 form.querySelectorAll('input,textarea').forEach(el=>{if(el.type==='radio')el.checked=r[el.name]===el.value;else el.value=r[el.name]??''});
 $('pos').textContent=`${i+1}/${D.length}`;$('jump').value=i;progress();window.scrollTo(0,0)}
form.addEventListener('input',e=>{const t=e.target;if(!t.name)return;const r=S.ans[D[i].blind_id]||(S.ans[D[i].blind_id]={});
 r[t.name]=t.value;if(t.name==='label'&&t.value==='no_answer')r.leaked_claims='0';
 if(t.name==='label')render();save();progress()});
$('who').value=S.who||'';$('who').oninput=e=>{S.who=e.target.value;save()};
$('prev').onclick=()=>{if(i>0){i--;render()}};$('next').onclick=()=>{if(i<D.length-1){i++;render()}};$('jump').onchange=e=>{i=+e.target.value;render()};
document.addEventListener('keydown',e=>{if(['TEXTAREA','INPUT','SELECT'].includes(e.target.tagName)&&e.target.type!=='radio')return;if(e.key==='ArrowRight')$('next').click();if(e.key==='ArrowLeft')$('prev').click()});
$('export').onclick=()=>{const nb=D.filter(d=>issues(S.ans[d.blind_id]).length).length, ne=D.filter(d=>!filled(S.ans[d.blind_id])).length;
 $('copied').textContent=nb?`Còn ${nb} câu cần sửa (danh sách đỏ ở thanh trên).`:(ne?`Còn ${ne} câu chưa chấm.`:'');
 const cols=[...DATA.cols,'reviewer'], q=v=>'"'+String(v??'').replace(/"/g,'""')+'"';
 const lines=[cols.map(q).join(',')].concat(D.map(d=>{const r=S.ans[d.blind_id]||{};return cols.map(c=>c==='reviewer'?S.who:(F.includes(c)?r[c]:d[c])).map(q).join(',')}));
 const text=lines.join(String.fromCharCode(13,10));$('out').value=text;$('outbox').hidden=false;$('outbox').scrollIntoView()};
$('copy').onclick=()=>{navigator.clipboard.writeText($('out').value).then(()=>{$('copied').textContent='Đã chép'})
 .catch(()=>{$('out').select();$('copied').textContent='Không chép tự động được, bấm Ctrl+C'})};
render();
</script></body></html>"""

if __name__ == '__main__':
    main()
