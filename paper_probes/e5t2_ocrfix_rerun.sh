# E5T2 OCR-fix rerun of the changed (question, mode) pairs on frozen_20261213 into *_ocrfix dirs.
# usage (from MultiModelAndExtract, GEMINI_API_KEY/GEMINI_API_KEYS exported): bash e5t2_ocrfix_rerun.sh gemini|qwen
K1=$GEMINI_API_KEY K2=$GEMINI_API_KEYS
set -a; . ./.env; set +a
# .env holds an expired key: keep the one passed in
[ -n "$K1" ] && export GEMINI_API_KEY=$K1 GEMINI_API_KEYS=$K2
export DB_HOST=127.0.0.1 DB_PORT=55443 NEO4J_URI=bolt://127.0.0.1:7698 E5T2_FROZEN=frozen_20261213 E5T2_OUT_SUFFIX=_ocrfix
# grader = protocol grader always (GRADER_MODEL otherwise follows GEMINI_GEN_MODEL: audit 2026-12-13)
export GEMINI_GRADER_MODEL=gemini-3.5-flash-lite
P=../paper_journal/probes
G="E5T2_007 E5T2_008 E5T2_009 E5T2_014 E5T2_028 E5T2_029 E5T2_030 E5T2_070 E5T2_071 E5T2_103"
RT="E5T2_004 E5T2_005 E5T2_006 E5T2_007 E5T2_008 E5T2_009 E5T2_010 E5T2_013 E5T2_014 E5T2_015 E5T2_016 E5T2_017 E5T2_018 E5T2_026 E5T2_027 E5T2_028 E5T2_029 E5T2_030 E5T2_033 E5T2_036 E5T2_037 E5T2_040 E5T2_045 E5T2_048 E5T2_063 E5T2_064 E5T2_066 E5T2_067 E5T2_068 E5T2_070 E5T2_071 E5T2_082 E5T2_090 E5T2_092 E5T2_096 E5T2_100 E5T2_101 E5T2_102 E5T2_103"
SEED="E5T2_007 E5T2_008 E5T2_009 E5T2_014 E5T2_016 E5T2_026 E5T2_027 E5T2_028 E5T2_029 E5T2_030 E5T2_036 E5T2_063 E5T2_064 E5T2_066 E5T2_067 E5T2_068 E5T2_070 E5T2_071 E5T2_092 E5T2_096 E5T2_102 E5T2_103"
csv(){ echo $* | tr ' ' ','; }
PAIRS=$( (for q in $G; do echo -n "$q:gold,"; done; for q in $RT; do echo -n "$q:retrieved,"; done) | sed 's/,$//')
fullpods(){ E5T2_MODE=gold E5T2_ONLY=$(csv $G) python -X utf8 $P/e5t2_fullpods_rerun.py $1; E5T2_MODE=retrieved E5T2_ONLY=$(csv $RT) python -X utf8 $P/e5t2_fullpods_rerun.py $1; }
if [ "$1" = gemini ]; then
  for M in gemini-3.5-flash-lite gemini-3.5-flash; do
    ( GEMINI_GEN_MODEL=$M E5T2_ONLY=$PAIRS python -X utf8 -m evaluation.runners.e5t2_run gemini
      E5T2_ONLY=$(csv $SEED) python -X utf8 $P/e5t2_seed_baselines.py $M
      fullpods $M ) &
  done; wait
else
  E5T2_ONLY=$PAIRS python -X utf8 -m evaluation.runners.e5t2_run qwen
  E5T2_ONLY=$(csv $RT) python -X utf8 -u $P/e5t2_qwen_corrected.py
  fullpods Qwen/Qwen2.5-VL-7B-Instruct-AWQ
fi
