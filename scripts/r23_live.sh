#!/bin/bash
# R2.3 live check: real Llama 3.3 70B, bench_induction hardest, 15 seeds, 5 cells.
set -a; . ./.env; set +a
export PYTHONPATH=src PROBE_SPEND_CAP=${PROBE_SPEND_CAP:-42.5} PROBE_SPEND_CHECK_EVERY=10 \
  OPENROUTER_MAX_TOKENS=256 OPENROUTER_PROVIDER_SORT=price PROBE_USAGE_LOG=runlogs/usage_r23.jsonl
for cell in "0 0" "0.25 0" "0.25 1" "0.5 0" "0.5 1"; do
  set -- $cell
  PROBE_MISCONFIRM_RATE=$1 PROBE_NO_DEMOTION=$2 BENCH_LEVEL=hardest BENCH_SEEDS=$(seq -s, 0 14) \
    BENCH_VARIANTS=probe BENCH_BATCH_ID="r23live_r$1_nd$2" \
    python3 scripts/run_bench_induction.py > "runlogs/r23live_r$1_nd$2.log" 2>&1 &
done
wait
