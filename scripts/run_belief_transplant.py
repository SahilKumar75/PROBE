"""Belief transplantation experiment.

For each seed, Model A runs a full ProbeAgent episode on a hidden-rule cue-to-key
task and ends with a converged belief (its `confirmed` dict). That exact belief
is then frozen and handed to Model B under three conditions on a FRESH episode
with the IDENTICAL hidden rule (same seed => same rule and same cue sequence,
see InductionEnv):

  baseline_b   - Model B, no belief info at all (BaselineAgent)
  probe_b      - Model B running its own full ProbeAgent from scratch (own belief)
  transplant_b - Model B, single call per step, no revision, but given Model A's
                 frozen belief as context (TransplantAgent)

Question: does transplant_b beat baseline_b? If yes, the belief artifact itself
carries usable knowledge independent of which model produced it. If transplant_b
also approaches probe_b, the belief substitutes for in-episode discovery almost
entirely.

Usage:
    python scripts/run_belief_transplant.py --level medium --seeds 0,1,2,3,4 \
        --model-a meta-llama/llama-3.3-70b-instruct \
        --model-b qwen/qwen-2.5-72b-instruct
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import uuid
from pathlib import Path

from probe.benchmarks.agents import BaselineAgent, ProbeAgent
from probe.benchmarks.transplant_agents import TransplantAgent
from probe.bench_induction.env import InductionEnv
from probe.stage0.openrouter_client import OpenRouterClient


def _ci95(values: list[float]) -> list[float]:
    n = len(values)
    if n < 2:
        return [statistics.mean(values) if values else 0.0, 0.0]
    mean = statistics.mean(values)
    half = 1.96 * statistics.stdev(values) / math.sqrt(n)
    return [mean, half]


def _gap_ci(a: list[float], b: list[float]) -> list[float]:
    diff = statistics.mean(b) - statistics.mean(a)
    se = math.sqrt(statistics.variance(a) / len(a) + statistics.variance(b) / len(b))
    return [diff, diff - 1.96 * se, diff + 1.96 * se]


def _run_episode(agent, level: str, seed: int) -> list[dict]:
    env = InductionEnv(level=level, seed=seed)
    obs = env.reset()
    history: list[dict] = []
    rows: list[dict] = []
    for step in range(env.horizon):
        key, note = agent.act(obs, history)
        next_obs, reward, done, info = env.step(key)
        rows.append(
            {
                "step": step,
                "cue": info["cue"],
                "cue_text": info["cue_text"],
                "chosen_key": key,
                "correct_key": info["correct_key"],
                "reward": reward,
                "note": note,
            }
        )
        history.append({"cue": info["cue"], "cue_text": info["cue_text"], "key": key, "reward": reward})
        obs = next_obs
        if done:
            break
    return rows


def _asymptotic(rows: list[dict]) -> float:
    half = len(rows) // 2
    tail = rows[half:]
    return statistics.mean(r["reward"] for r in tail) if tail else 0.0


def run_transplant(
    output_dir: Path,
    trace_dir: Path,
    seeds: list[int],
    level: str = "medium",
    model_a: str = "meta-llama/llama-3.3-70b-instruct",
    model_b: str = "qwen/qwen-2.5-72b-instruct",
) -> dict:
    run_id = uuid.uuid4().hex[:8]
    client_a = OpenRouterClient(models=[model_a])
    client_b = OpenRouterClient(models=[model_b])

    per_seed_rows: dict[str, list[dict]] = {"baseline_b": [], "probe_b": [], "transplant_b": []}
    asymptotic: dict[str, list[float]] = {"baseline_b": [], "probe_b": [], "transplant_b": []}
    frozen_beliefs: dict[int, dict] = {}

    for seed in seeds:
        probe_a = ProbeAgent(client=client_a)
        rows_a = _run_episode(probe_a, level, seed)
        frozen_belief = dict(probe_a.confirmed)
        frozen_beliefs[seed] = frozen_belief

        baseline_b = BaselineAgent(client=client_b)
        rows_base = _run_episode(baseline_b, level, seed)

        probe_b = ProbeAgent(client=client_b)
        rows_probe = _run_episode(probe_b, level, seed)

        transplant_b = TransplantAgent(frozen_belief=frozen_belief, client=client_b, source_label=f"model {model_a}")
        rows_trans = _run_episode(transplant_b, level, seed)

        asymptotic["baseline_b"].append(_asymptotic(rows_base))
        asymptotic["probe_b"].append(_asymptotic(rows_probe))
        asymptotic["transplant_b"].append(_asymptotic(rows_trans))

        for name, rows in (("baseline_b", rows_base), ("probe_b", rows_probe), ("transplant_b", rows_trans)):
            for row in rows:
                per_seed_rows[name].append({"seed": seed, **row})

        # trace per condition
        for name, rows in per_seed_rows.items():
            pass  # written once below after loop, cumulative

    trace_dir.mkdir(parents=True, exist_ok=True)
    fieldnames = ["seed", "step", "cue", "cue_text", "chosen_key", "correct_key", "reward", "note"]
    for name, rows in per_seed_rows.items():
        trace_path = trace_dir / f"transplant_{name}_{level}_{run_id}.csv"
        with trace_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    gap_transplant_minus_baseline = _gap_ci(asymptotic["baseline_b"], asymptotic["transplant_b"])
    gap_probe_minus_transplant = _gap_ci(asymptotic["transplant_b"], asymptotic["probe_b"])

    result = {
        "run_id": run_id,
        "level": level,
        "model_a": model_a,
        "model_b": model_b,
        "seeds": seeds,
        "asymptotic_accuracy": {k: _ci95(v) for k, v in asymptotic.items()},
        "gap_transplant_minus_baseline": gap_transplant_minus_baseline,
        "gap_probe_minus_transplant": gap_probe_minus_transplant,
        "frozen_beliefs": {str(s): b for s, b in frozen_beliefs.items()},
        "interpretation": (
            "gap_transplant_minus_baseline excludes zero and is positive => "
            "the frozen belief artifact carries usable knowledge across models "
            "with no scaffold on the receiving side. "
            "gap_probe_minus_transplant near zero => transplant nearly substitutes "
            "for in-episode discovery."
        ),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = output_dir / f"transplant_summary_{level}_{run_id}.json"
    with summary_path.open("w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
    return {"summary_file": str(summary_path), **result}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--level", default="medium", choices=["easy", "medium", "hard", "hardest"])
    parser.add_argument("--seeds", default="0,1,2,3,4")
    parser.add_argument("--model-a", default="meta-llama/llama-3.3-70b-instruct")
    parser.add_argument("--model-b", default="qwen/qwen-2.5-72b-instruct")
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--trace-dir", default="traces")
    args = parser.parse_args()

    seeds = [int(s) for s in args.seeds.split(",") if s.strip() != ""]
    result = run_transplant(
        output_dir=Path(args.output_dir),
        trace_dir=Path(args.trace_dir),
        seeds=seeds,
        level=args.level,
        model_a=args.model_a,
        model_b=args.model_b,
    )
    print(json.dumps({k: v for k, v in result.items() if k != "frozen_beliefs"}, indent=2))


if __name__ == "__main__":
    main()
