#!/bin/bash
# R2.4 oracle-rules arm on ARC: 3 games x 3 seeds, budget 80. MODEL_TAG picks backbone.
set -a; . ./.env; set +a
export PYTHONPATH=src PROBE_SPEND_CAP=${PROBE_SPEND_CAP:-42.5} PROBE_SPEND_CHECK_EVERY=10 \
  OPENROUTER_PROVIDER_SORT=price OPENROUTER_MAX_TOKENS=300 PROBE_USAGE_LOG=runlogs/usage_r24_${MODEL_TAG:-llama}.jsonl
for G in simple_maze merge complex_maze; do
  ARC_ORACLE_GAME=$G ARC_GAMES=$G ARC_SEEDS=0,1,2 ARC_VARIANTS=oracle_arc ARC_BUDGET=80 \
    ARC_BATCH_ID="r24oracle_${MODEL_TAG:-llama}_$G" \
    .venv-arc/bin/python scripts/run_arc.py > "runlogs/r24oracle_${MODEL_TAG:-llama}_$G.log" 2>&1 &
done
wait
