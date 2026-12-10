#!/usr/bin/env bash
set -a
. .env 2>/dev/null
set +a
mkdir -p runlogs

export OPENROUTER_MODELS="${OPENROUTER_MODELS:-meta-llama/llama-3.3-70b-instruct}"
export OPENROUTER_MAX_TOKENS="${OPENROUTER_MAX_TOKENS:-512}"
WHICH="${1:-all}"
N="${SWEEP_N:-50}"
LAST=$((N - 1))
CHUNK="${SWEEP_CHUNK:-25}"

chunks() {
  local start=0
  while [ "$start" -le "$LAST" ]; do
    local end=$((start + CHUNK - 1))
    [ "$end" -gt "$LAST" ] && end="$LAST"
    seq -s, "$start" "$end"
    start=$((end + 1))
  done
}

if [ "$WHICH" = "k" ] || [ "$WHICH" = "all" ]; then
  for K in ${SWEEP_K:-3 5 8 12}; do
    for SEEDS in $(chunks); do
      PROBE_STUCK_STEPS="$K" TEXTWORLD_SEEDS="$SEEDS" TEXTWORLD_VARIANTS=probe_a_tw \
        TEXTWORLD_BUDGET=30 TEXTWORLD_QUEST=4 TEXTWORLD_ROOMS=4 TEXTWORLD_OBJECTS=6 \
        TEXTWORLD_BATCH_ID="ksweep_k${K}_${SEEDS%%,*}" \
        nohup python3 scripts/run_textworld.py > "runlogs/ksweep_k${K}_${SEEDS%%,*}.log" 2>&1 &
    done
  done
fi

if [ "$WHICH" = "cooldown" ] || [ "$WHICH" = "all" ]; then
  for C in ${SWEEP_C:-1 2 3 5 10}; do
    for SEEDS in $(chunks); do
      PROBE_COOLDOWN="$C" MINIHACK_ENV="${MINIHACK_ENV:-MiniHack-River-Narrow-v0}" \
        MINIHACK_SEEDS="$SEEDS" MINIHACK_VARIANTS=probe_a_mh MINIHACK_BUDGET=120 \
        MINIHACK_BATCH_ID="cool_c${C}_${SEEDS%%,*}" \
        nohup python3 scripts/run_minihack.py > "runlogs/cool_c${C}_${SEEDS%%,*}.log" 2>&1 &
    done
  done
fi

if [ "$WHICH" = "misconfirm" ] || [ "$WHICH" = "all" ]; then
  for RATE in ${SWEEP_RATE:-0 0.25 0.5}; do
    for DEMOTE in 0 1; do
      [ "$RATE" = "0" ] && [ "$DEMOTE" = "1" ] && continue
      PROBE_MISCONFIRM_RATE="$RATE" PROBE_NO_DEMOTION="$DEMOTE" \
        BENCH_LEVEL=hardest BENCH_SEEDS="$(seq -s, 0 14)" BENCH_VARIANTS=probe \
        BENCH_BATCH_ID="misconf_r${RATE}_nd${DEMOTE}" \
        nohup python3 scripts/run_bench_induction.py > "runlogs/misconf_r${RATE}_nd${DEMOTE}.log" 2>&1 &
    done
  done
fi

wait
