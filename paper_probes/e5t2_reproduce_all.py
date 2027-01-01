"""Recreate every E5T2 table of this package from the raw runs in reproduce/E5T2 and compare with the shipped files.

  python -I reproduce/reproduce_all.py          (Python 3.10+, openpyxl; no network, no model calls)

Steps, in a temporary copy of reproduce/E5T2 (E5T2_DIR):
  1 final_results_20261212/build_final_results.py  accuracy, paired tests, agreement, subgroups (H and L)
  2 final_results_20261212/export_audit.py         per-answer labels, evidence ids, disagreements, freeze changes, checksums
  3 scripts/e5t2_ocrfix_auto_only.py               protocol-grader summary (rows L of the manuscript)
  4 scripts/e5t2_fill_workbook.py                  technical workbook from the template
Then every regenerated CSV/JSON must equal the shipped one byte for byte, and every workbook cell must equal the shipped
workbook except the analysis-date column of 06_Audit_and_Metadata.
"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
work = Path(tempfile.mkdtemp(prefix='e5t2_repro_'))
shutil.copytree(HERE / 'E5T2', work / 'E5T2')
F = work / 'E5T2' / 'final_results_20261212'
env = {**os.environ, 'E5T2_DIR': str(work / 'E5T2')}
run = lambda *a: subprocess.run([sys.executable, '-I', *map(str, a)], env=env, check=True, stdout=subprocess.DEVNULL)
run(F / 'build_final_results.py')
run(F / 'export_audit.py')
run(HERE / 'scripts' / 'e5t2_ocrfix_auto_only.py')
(work / 'wb').mkdir()
run(HERE / 'scripts' / 'e5t2_fill_workbook.py', HERE / 'E5T2_Final_Results_Technical_Template.xlsx', work / 'wb' / 'workbook.xlsx')

bad, n = [], 0
pairs = [(p, PKG / 'final_results' / p.name) for p in F.iterdir() if p.suffix in ('.csv', '.json')]
pairs += [(p, PKG / 'audit' / p.relative_to(F / 'audit')) for p in (F / 'audit').rglob('*') if p.is_file()]
pairs += [(p, PKG / 'predictions' / p.name) for p in (work / 'wb' / 'predictions').iterdir()]
for new, old in pairs:
    n += 1
    if not old.exists() or new.read_bytes() != old.read_bytes():
        bad.append(str(old.relative_to(PKG)))
import openpyxl
a = openpyxl.load_workbook(work / 'wb' / 'workbook.xlsx'); b = openpyxl.load_workbook(PKG / 'E5T2_Final_Results_Technical_filled.xlsx')
for ws in a:
    for row in ws.iter_rows():
        for c in row:
            if ws.title == '06_Audit_and_Metadata' and c.column == 10:
                continue  # analysis date
            n += 1
            if c.value != b[ws.title][c.coordinate].value:
                bad.append(f'{ws.title}!{c.coordinate}')
shutil.rmtree(work, ignore_errors=True)
print(f'compared {n} files/cells:', 'ALL IDENTICAL' if not bad else f'{len(bad)} differ: {bad[:20]}')
sys.exit(1 if bad else 0)
