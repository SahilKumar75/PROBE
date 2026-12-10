"""R2.4: oracle planner for the offline ARC games (no LLM, $0).

Breadth-first search over action sequences on the real ARCEngine, replaying
each prefix from reset and hashing the downsampled grid to prune repeats. It
returns, per game and level, the shortest action chain that clears the level.
If the oracle clears a level the LLM agents never clear, the level is solvable
from the observation with the available actions, so the agents' failure is a
planning failure, not missing rules.
"""
import hashlib, json, sys, os
from collections import deque
import numpy as np
sys.path.insert(0, "src")
from arcengine import GameAction
from probe.arc_boss.env import make_env
from probe.arc_boss.interp import _to_grid, downsample

MAX_NODES = int(os.getenv("BFS_MAX_NODES", "4000"))
MAX_DEPTH = int(os.getenv("BFS_MAX_DEPTH", "60"))

def replay(game, prefix, seed=0):
    env = make_env(game, seed=seed); f = env.reset()
    for a in prefix:
        f = env.step(GameAction.from_id(a))
    return f

def key(f):
    return hashlib.md5(downsample(_to_grid(f.frame)).tobytes()).hexdigest()

def solve_level(game, base, start_score, seed=0):
    f0 = replay(game, base, seed)
    acts = [a for a in getattr(f0, "available_actions", [1, 2, 3, 4]) if a not in (0, 6)]
    seen = {key(f0)}; q = deque([[]]); nodes = 0
    while q and nodes < MAX_NODES:
        path = q.popleft()
        if len(path) >= MAX_DEPTH: continue
        for a in acts:
            f = replay(game, base + path + [a], seed); nodes += 1
            if int(getattr(f, "levels_completed", 0)) > start_score or "WIN" in str(getattr(f, "state", "")): return path + [a], nodes
            if "GAME_OVER" in str(getattr(f, "state", "")): continue
            k = key(f)
            if k not in seen: seen.add(k); q.append(path + [a])
    return None, nodes

out = {}
for game in (sys.argv[1:] or ["simple_maze", "merge", "complex_maze"]):
    base, levels = [], []
    for lvl in range(int(os.getenv("BFS_LEVELS", "3"))):
        path, nodes = solve_level(game, base, lvl)
        levels.append({"level": lvl + 1, "solved": path is not None, "chain_length": len(path) if path else None, "nodes": nodes})
        print(game, levels[-1], flush=True)
        if path is None: break
        base = base + path
        if "WIN" in str(getattr(replay(game, base), "state", "")):
            levels[-1]["game_won"] = True; break
    out[game] = levels
os.makedirs("outputs/revision", exist_ok=True)
json.dump(out, open("outputs/revision/r24_arc_bfs.json", "w"), indent=1)
