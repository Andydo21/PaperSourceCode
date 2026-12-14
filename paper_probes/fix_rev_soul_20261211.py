r"""Fix soul errors from the 2026-12-11 revision: \verb inside \rev, and 'vs.\ ' (control space) inside \rev.

python -X utf8 paper_journal/probes/fix_rev_soul_20261211.py
"""
from pathlib import Path

BS = chr(92)
p = Path(__file__).resolve().parents[1] / 'latex' / 'main.tex'
s = p.read_text(encoding='utf-8')
head = BS + 'emph{Gold disputes.} ' + BS + 'rev{'
tail = 'does not depend on the disputed gold.}'
if head in s:
    a = s.index(head)
    b = s.index(tail, a) + len(tail)
    block = BS + 'begin{revtext}\n' + BS + 'emph{Gold disputes.} ' + s[a + len(head):b - 1] + '\n' + BS + 'end{revtext}'
    s = s[:a] + block + s[b:]
# 'vs.\ ' -> 'vs.~' inside \rev{...} groups only
out, i = [], 0
while True:
    j = s.find(BS + 'rev{', i)
    if j < 0:
        out.append(s[i:])
        break
    out.append(s[i:j])
    k, d = j + 5, 1
    while d:
        if s[k - 1] != BS:
            d += {'{': 1, '}': -1}.get(s[k], 0)
        k += 1
    out.append(s[j:k].replace('vs.' + BS + ' ', 'vs.~'))
    i = k
p.write_text(''.join(out), encoding='utf-8')
print('ok')
