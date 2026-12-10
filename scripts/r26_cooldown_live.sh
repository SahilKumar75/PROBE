#!/bin/bash
# R2.6 live cooldown sweep: MiniHack River-Narrow, probe_a_mh, c in {1,3,10}, paired seeds 0-29, budget 120.
set -a; . ./.env; set +a
export PYTHONPATH=src PROBE_SPEND_CAP=${PROBE_SPEND_CAP:-42.5} PROBE_SPEND_CHECK_EVERY=10 \
  OPENROUTER_PROVIDER_SORT=price PROBE_USAGE_LOG=runlogs/usage_r26.jsonl
for C in 1 3 10; do
  for S in 0 10 20; do
    PROBE_COOLDOWN=$C MINIHACK_ENV=MiniHack-River-Narrow-v0 MINIHACK_SEEDS=$(seq -s, $S $((S+9))) \
      MINIHACK_VARIANTS=probe_a_mh MINIHACK_BUDGET=120 MINIHACK_BATCH_ID="r26live_c${C}_s$S" \
      .venv-mh/bin/python scripts/run_minihack.py > "runlogs/r26live_c${C}_s$S.log" 2>&1 &
  done
done
wait
