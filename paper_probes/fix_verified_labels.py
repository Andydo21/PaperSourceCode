"""Replace provenance labels that claim human verification for LLM-only grades / unverified gold (2026-11-28).

Originals are copied to runs/_label_fix_backup_20261128/ (same relative path) before editing; a log CSV lists
every file and count. Only the exact label strings below change.

  python -X utf8 paper_journal/probes/fix_verified_labels.py
"""
import csv
import shutil
from pathlib import Path

RUNS = Path(r'D:\Django_project\Contract_DL\MultiModelAndExtract\research_evaluation_20261030\runs')
BK = RUNS / '_label_fix_backup_20261128'
MAP = {  # longest first so substrings are not hit twice
    'blind_gemini_neon_verified_by_2_human_reviewers': 'blind_gemini_neon_llm_only_not_human_verified',
    'ai_drafted_source_audited_2human_verified': 'ai_drafted_source_audited_pre_human_review',
    'gemini_neon_audited_2human_verified': 'gemini_neon_audited_human_review_not_recorded',
}
EXT = {'.csv', '.jsonl', '.json', '.md'}


def main():
    log = []
    for p in sorted(RUNS.rglob('*')):
        if not p.is_file() or p.suffix not in EXT or BK in p.parents:
            continue
        t = p.read_text(encoding='utf-8-sig' if p.suffix == '.csv' else 'utf-8', errors='strict')
        counts = {k: t.count(k) for k in MAP}
        if not any(counts.values()):
            continue
        dst = BK / p.relative_to(RUNS)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copy2(p, dst)
        raw = p.read_bytes()
        for k, v in MAP.items():
            raw = raw.replace(k.encode(), v.encode())
        p.write_bytes(raw)
        log.append(dict(file=str(p.relative_to(RUNS)), **{k: counts[k] for k in MAP}))
    with (BK / 'label_fix_log.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, ['file', *MAP])
        w.writeheader()
        w.writerows(log)
    left = sum(p.read_bytes().count(k.encode()) for p in RUNS.rglob('*') if p.is_file() and p.suffix in EXT
               and BK not in p.parents for k in MAP)
    assert left == 0, left
    for r in log:
        print(r)


if __name__ == '__main__':
    main()
