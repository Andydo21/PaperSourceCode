"""E9: page for a human to check the 16 gold changes made by the AI audit (E9_audit_changes.csv).
Blind to who proposed what: each item shows the mention in its block and two readings in seeded random order,
"not a reference / no target" and "points to <block>" (text + page image); the reviewer picks one or writes another.
Run from MultiModelAndExtract: python -X utf8 ../paper_journal/probes/e9_human_review_page.py"""
import csv, json, random
from pathlib import Path
from PIL import Image

E9 = Path("research_evaluation_20261030/runs/E9")
OUT = E9 / "human_review_20261212"
OUT.mkdir(exist_ok=True)
changes = list(csv.DictReader((E9 / "audit/E9_audit_changes.csv").open(encoding="utf-8")))
work = {r["item_id"]: r for r in csv.DictReader((E9 / "audit/E9_audit_worksheet.csv").open(encoding="utf-8"))}
blocks = {}
for line in (E9 / "E9_live_blocks_and_spans.jsonl").open(encoding="utf-8"):
    d = json.loads(line)
    blocks[d["document_id"]] = {b["id"]: b for b in d["blocks"]}
assert len(changes) == 16, len(changes)


def image(doc, page):
    p = E9 / "audit2/pages" / f"{doc}_p{page:03d}.png"
    if not p.exists():
        return ""
    # Separate small files next to the page: a 5 MB page with inline images rendered blank under Live Server.
    name = f"img/{doc}_p{page:03d}.jpg"
    if not (OUT / name).exists():
        (OUT / "img").mkdir(exist_ok=True)
        im = Image.open(p).convert("RGB")
        im.thumbnail((900, 1200))
        im.save(OUT / name, "JPEG", quality=70)
    return name


rng = random.Random(20261212)
items, key = [], {}
for c in changes:
    w = work[c["item_id"]]
    doc = w["document_id"]
    src = blocks[doc][w["block_id"]]
    tgt = blocks[doc].get(c["correct_target"])
    assert tgt, c["item_id"]  # every change proposes a real target block
    start, end = int(w["start"]), int(w["end"])
    assert src["text"][start:end] == w["text"], c["item_id"]  # offsets match the live block
    options = [dict(code="none", text="Không phải tham chiếu nội bộ, hoặc không có đích trong tài liệu"),
               dict(code="target", text=tgt["text"][:400], page=tgt["page_number"], img=image(doc, tgt["page_number"]))]
    rng.shuffle(options)
    old = "none" if c["change"] == "added" or w["target_block_id"] == "no_target" else "other"
    assert old == "none", c["item_id"]  # all 16 changes go from none to a target
    key[c["item_id"]] = dict(ai_proposal="target", old_gold=old, target_block=c["correct_target"], ai_reason=c["reason"])
    items.append(dict(id=c["item_id"], doc=doc, page=src["page_number"], before=src["text"][max(0, start - 300):start],
                      mention=w["text"], after=src["text"][end:end + 300], img=image(doc, src["page_number"]),
                      options=options, range="-" in w["text"] or "–" in w["text"]))
rng.shuffle(items)
data = json.dumps(items, ensure_ascii=False).replace("<", "\\u003c")
page = """<!doctype html><html><head><meta charset=utf-8><title>E9 duyệt 16 tham chiếu</title>
<style>body{font:14px system-ui;max-width:1000px;margin:auto;padding:16px}.c{border:1px solid #ccc;border-radius:8px;padding:12px;margin:14px 0}
.k{color:#555;font-weight:600}mark{background:#ffe066}.o{border:1px dashed #aaa;border-radius:6px;padding:8px;margin:6px 0}
img{max-width:100%;border:1px solid #ddd;margin-top:6px}details{margin:6px 0}.done{border-color:#2a7}textarea{width:100%;height:120px}</style></head><body>
<h1>E9: duyệt 16 tham chiếu trong gold</h1>
<p>Mỗi mục là một cụm từ (tô vàng) trong bài báo. Chọn cách đọc đúng: nó <b>không</b> phải tham chiếu tới một phần tử trong
tài liệu, hay nó trỏ tới khối văn bản được đưa ra. Thứ tự hai lựa chọn là ngẫu nhiên; trang không cho biết lựa chọn nào là của gold
cũ hay của AI. Với tham chiếu dạng khoảng ("Figures 2-4"), quy ước hiện tại là trỏ tới phần tử <b>đầu tiên</b>; nếu bạn không đồng ý với
quy ước đó, chọn "khác" và ghi lý do. Mở ảnh trang để kiểm tra.</p>
<p>Người duyệt: <input id=who placeholder="Tên"> <button onclick=exp()>Export CSV</button> <span id=cnt></span></p>
<div id=L></div><p>Nếu nút Export không tải được file, copy nội dung dưới đây gửi lại:</p><textarea id=out readonly></textarea>
<script>const D=__DATA__,K='e9review16';let S={};try{S=JSON.parse(localStorage[K]||'{}')}catch(e){}
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
L.innerHTML=D.map((d,n)=>`<div class=c id=c${n}><div class=k>${n+1}. ${esc(d.doc)} — trang ${d.page}${d.range?' — tham chiếu dạng khoảng':''}</div>
<p>…${esc(d.before)}<mark>${esc(d.mention)}</mark>${esc(d.after)}…</p>
${d.img?`<details><summary>Ảnh trang ${d.page} (chỗ có cụm từ)</summary><img src="${d.img}"></details>`:''}
${d.options.map((o,i)=>`<div class=o><label><input type=radio name=r${n} value=${o.code}> <b>${i?'B':'A'}.</b> ${o.code==='none'?esc(o.text):'Trỏ tới khối (trang '+o.page+'): '+esc(o.text)}</label>
${o.img?`<details><summary>Ảnh trang ${o.page} (khối đích)</summary><img src="${o.img}"></details>`:''}</div>`).join('')}
<div class=o><label><input type=radio name=r${n} value=other> <b>Khác</b> (ghi rõ bên dưới)</label></div>
<p>Ghi chú: <input style="width:80%" id=t${n}></p></div>`).join('');
function rows(){const q=v=>'"'+String(v??'').replace(/"/g,'""')+'"';return [['item_id','choice','note','reviewer'].map(q).join(',')].concat(D.map(d=>[d.id,(S[d.id]||{}).choice,(S[d.id]||{}).note,who.value].map(q).join(',')))}
function save(){try{localStorage[K]=JSON.stringify(S)}catch(e){};cnt.textContent=Object.values(S).filter(x=>x.choice).length+'/'+D.length+' đã chọn';out.value=rows().join('\\n')}
function mark(n){document.getElementById('c'+n).classList.toggle('done',!!(S[D[n].id]||{}).choice)}
D.forEach((d,n)=>{const s=S[d.id]||{};document.querySelectorAll(`[name=r${n}]`).forEach(r=>{r.checked=r.value===s.choice;r.onchange=()=>{S[d.id]={...S[d.id],choice:r.value};mark(n);save()}});
const t=document.getElementById('t'+n);t.value=s.note||'';t.oninput=()=>{S[d.id]={...S[d.id],note:t.value};save()};mark(n)});
who.oninput=save;
function exp(){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\\ufeff'+rows().join('\\n')],{type:'text/csv'}));a.download='E9_review16_'+(who.value||'reviewer').replace(/\\W+/g,'_')+'.csv';a.click()}
save()</script></body></html>"""
(OUT / "E9_review16_page.html").write_text(page.replace("__DATA__", data), encoding="utf-8")
(OUT / "key.json").write_text(json.dumps(dict(seed=20261212, items=key), ensure_ascii=False, indent=1), encoding="utf-8")
print(OUT / "E9_review16_page.html", len(items), sum(1 for i in items if i["img"]))
