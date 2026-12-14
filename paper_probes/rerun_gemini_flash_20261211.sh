#!/usr/bin/env bash
# Rerun every Gemini-generated experiment with gemini-3.5-flash (was gemini-3.5-flash-lite); graders as before.
# Two passes: the second retries whatever failed in the first (all three runners resume from their caches).
# MMLB is not rerun (needs the MMAE stack; Docker down, scratch models deleted).
set -u
cd "$(dirname "$0")/../../MultiModelAndExtract"
export GEMINI_API_KEYS="$(grep '^GEMINI_API_KEYS=' ../Contract_DL/.env | cut -d= -f2-)"
export GEMINI_API_KEY="${GEMINI_API_KEYS%%,*}" GEMINI_GEN_MODEL=gemini-3.5-flash PYTHONUNBUFFERED=1
for pass in 1 2; do
  echo "=== pass $pass E3"; python -X utf8 ../paper_journal/probes/e3_gemini_rerun.py
  echo "=== pass $pass E6"; python -X utf8 -c "from evaluation.runners.e6_generate_gemini import run_e6_generation as r; r('research_evaluation_20261030/runs/E6_gemini-3.5-flash', workers=2)"
  echo "=== pass $pass E5T2"; python -X utf8 -m evaluation.runners.e5t2_run gemini
done
echo "=== done"
