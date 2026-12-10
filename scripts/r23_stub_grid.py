import json, random, sys, os, statistics as st
sys.path.insert(0, "/Users/sahilkumarsingh/Desktop/PROBE/probe/src")
from probe.bench_induction.env import InductionEnv
KEYS = []
class Stub:
    def __init__(s, seed): s.r = random.Random(seed)
    def generate_text(s, system_instruction, user_prompt):
        return json.dumps({"key": s.r.choice(KEYS), "belief": "x"})
def run(rate, demote, seed):
    os.environ["PROBE_MISCONFIRM_RATE"] = str(rate); os.environ["PROBE_MISCONFIRM_SEED"] = str(seed)
    os.environ["PROBE_NO_DEMOTION"] = "0" if demote else "1"
    from probe.benchmarks.agents import ProbeAgent
    env = InductionEnv(level="hardest", seed=seed); obs = env.reset(); KEYS[:] = list(obs["keys"])
    a = ProbeAgent(client=Stub(seed)); h, rs = [], []
    for t in range(env.horizon):
        k, _ = a.act(obs, h); o2, r, d, _ = env.step(k)
        h.append({"cue": obs["cue"], "cue_text": obs.get("cue_text", ""), "key": k, "reward": r}); rs.append(r); obs = o2
        if d: break
    tail = rs[-len(rs)//3:]; return sum(tail)/len(tail), a.injected
out = []
for rate in (0, 0.25, 0.5):
    for demote in (True, False):
        accs = []; inj = 0
        for seed in range(15):
            acc, i = run(rate, demote, seed); accs.append(acc); inj += i
        m = st.mean(accs); ci = 1.96*st.stdev(accs)/len(accs)**.5
        out.append(dict(rate=rate, demotion=demote, mean=round(m,3), ci95=round(ci,3), injected=inj))
        print(out[-1])
json.dump(out, open("outputs/revision/r23_stub_grid.json", "w"), indent=1)
