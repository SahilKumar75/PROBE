#!/bin/bash
# R2.2 live K sweep on TextWorld (probe_a_tw), paired seeds 0-39, budget 30. K=999 is the no-recovery baseline.
set -a; . ./.env; set +a
export PYTHONPATH=src PROBE_SPEND_CAP=${PROBE_SPEND_CAP:-42.5} PROBE_SPEND_CHECK_EVERY=10 \
  OPENROUTER_PROVIDER_SORT=price PROBE_USAGE_LOG=runlogs/usage_r22.jsonl TEXTWORLD_MAX_WORKERS=1
for K in 3 5 8 12 999; do
  PROBE_STUCK_STEPS=$K TEXTWORLD_SEEDS=$(seq -s, 0 39) TEXTWORLD_VARIANTS=probe_a_tw TEXTWORLD_BATCH_ID="r22live_k$K" \
    .venv-tw/bin/python scripts/run_textworld.py > "runlogs/r22live_k$K.log" 2>&1 &
done
wait
