"""E7: page for An + reviewer2 to adjudicate jointly the 31 labels that were settled by Claude (AI_adjudicated_not_human_confirmed).
Shows question, reference, answer, citations and both annotators' own labels/notes; hides arm, source run and the AI proposal.
Run from MultiModelAndExtract: python -X utf8 ../paper_journal/probes/e7_joint_adjudication_page.py"""
import csv, json, random, html
from pathlib import Path

F = Path("research_evaluation_20261030/runs/E7/final232")
OUT = F.parent / "joint31_20261211"
OUT.mkdir(exist_ok=True)
rd = lambda n: {r["blind_id"]: r for r in csv.DictReader(open(F / n, encoding="utf-8-sig"))}
res, adj = rd("E7_resolved_labels.csv"), rd("E7_adjudication_232.csv")
an, kh = rd("E7_annotator_1_An_232.csv"), rd("E7_annotator_2_reviewer2_232.csv")
ids = sorted(i for i, r in res.items() if r["label_source"].startswith("AI"))
assert len(ids) == 31, len(ids)
random.Random(20261211).shuffle(ids)
items = [{"id": i, "q": an[i]["question"], "ref": an[i]["reference_answer"], "ans": an[i]["candidate_answer"],
          "cit": an[i]["citations"], "a1": adj[i]["annotator_1_label"], "a2": adj[i]["annotator_2_label"],
          "n1": an[i]["note"], "n2": kh[i]["note"]} for i in ids]
for it in items:
    assert it["a1"] != it["a2"], it["id"]  # these are the disputed rows
data = json.dumps(items, ensure_ascii=False).replace("<", "\\u003c")
page = """<!doctype html><meta charset=utf-8><title>E7 chốt chung 31 câu</title>
<style>body{font:14px system-ui;max-width:960px;margin:auto;padding:16px}.c{border:1px solid #ccc;border-radius:8px;padding:12px;margin:12px 0}
.k{color:#555;font-weight:600}pre{white-space:pre-wrap;background:#f6f6f6;padding:8px;border-radius:6px}.done{border-color:#2a7}</style>
<h1>E7: An + reviewer2 chốt chung 31 câu</h1>
<p>Hai người đã chấm khác nhau ở các câu này. Đọc lại, thảo luận, chọn <b>một nhãn chung</b>. Không hiện nhánh (F/B/G) và không hiện đề xuất của AI.</p>
<p>Người chốt: <input id=who value="An+reviewer2"> <button onclick=exp()>Export CSV</button> <span id=cnt></span></p><div id=L></div>
<script>const D=__DATA__,LAB=['correct','partial','wrong','no_answer'],K='e7joint31';let S={};try{S=JSON.parse(localStorage[K]||'{}')}catch(e){}
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function save(){try{localStorage[K]=JSON.stringify(S)}catch(e){};cnt.textContent=Object.values(S).filter(x=>x.label).length+'/'+D.length+' đã chốt'}
L.innerHTML=D.map((d,n)=>`<div class=c id=c${n}><div class=k>${n+1}. ${esc(d.id)}</div><p><span class=k>Câu hỏi:</span> ${esc(d.q)}</p>
<p><span class=k>Đáp án tham chiếu:</span> ${esc(d.ref)}</p><span class=k>Câu trả lời:</span><pre>${esc(d.ans)}</pre><p><span class=k>Trích dẫn:</span> ${esc(d.cit)}</p>
<p><span class=k>An:</span> ${esc(d.a1)} ${d.n1?'— '+esc(d.n1):''}<br><span class=k>reviewer2:</span> ${esc(d.a2)} ${d.n2?'— '+esc(d.n2):''}</p>
<p>Nhãn chung: ${LAB.map(l=>`<label><input type=radio name=r${n} value=${l}> ${l}</label>`).join(' ')}</p>
<p>Lý do: <input style="width:80%" id=t${n}></p></div>`).join('');
D.forEach((d,n)=>{const s=S[d.id]||{};document.querySelectorAll(`[name=r${n}]`).forEach(r=>{r.checked=r.value===s.label;r.onchange=()=>{S[d.id]={...S[d.id],label:r.value};mark(n);save()}});
const t=document.getElementById('t'+n);t.value=s.note||'';t.oninput=()=>{S[d.id]={...S[d.id],note:t.value};save()};mark(n)});
function mark(n){document.getElementById('c'+n).classList.toggle('done',!!(S[D[n].id]||{}).label)}
function exp(){const q=v=>'"'+String(v??'').replace(/"/g,'""')+'"';const rows=[['blind_id','joint_label','note','reviewer'].map(q).join(',')].concat(D.map(d=>[d.id,(S[d.id]||{}).label,(S[d.id]||{}).note,who.value].map(q).join(',')));
const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\\ufeff'+rows.join('\\n')],{type:'text/csv'}));a.download='E7_joint31_'+who.value.replace(/\\W+/g,'_')+'.csv';a.click()}
save()</script>"""
(OUT / "E7_joint31_page.html").write_text(page.replace("__DATA__", data), encoding="utf-8")
(OUT / "key.json").write_text(json.dumps({"seed": 20261211, "ids": ids, "ai_proposal": {i: adj[i]["final_label"] for i in ids},
                                           "source_run": {i: res[i]["source_run"] for i in ids}, "arm": {i: res[i]["arm"] for i in ids}},
                                          ensure_ascii=False, indent=1), encoding="utf-8")
print(OUT / "E7_joint31_page.html", len(items))
