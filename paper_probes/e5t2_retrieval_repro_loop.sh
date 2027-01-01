# usage: bash e5t2_retrieval_repro_loop.sh <out.jsonl> <log>  (from MultiModelAndExtract); restarts after a crash
. ../paper_journal/probes/e5t2_env.sh
for i in $(seq 20); do
  $PY -X utf8 ../paper_journal/probes/e5t2_retrieval_repro.py "$1" >> "$2" 2>&1 && break
  echo "restart $i" >> "$2"
done
