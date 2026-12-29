"""h4.py BOT.py [seeds=] [towns=] [opp=reference|PATH] [nopp=1] [drop=0.0] [env=JSON] [v=1]
Policy-style bots in-process. opp=PATH plays copies of that Policy bot as opponents.
drop=p: each of our replies is lost with probability p (deterministic); the server then plays our queued plan."""
import sys, os, json, time, statistics, importlib.util, hashlib
sys.path.insert(0, "/tmp/claude-0/s/169285317887/scratchpad/pyz")
from multiprocessing import Pool
from engine.simulation import create_match, match_start, observe, step
from engine.bots import ReferenceBot
TOWNS = "bergen bodo grimstad molde oslo tromso trondheim".split()
def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def lost(seed, town, tick, p):
    return p > 0 and int.from_bytes(hashlib.sha256(f"{seed}:{town}:{tick}".encode()).digest()[:4], "big") / 2**32 < p
def play(a):
    path, town, seed, opp, nopp, drop, env = a
    os.environ.update(env)
    me = load(path, "me")
    oids = [f"opp{i}" for i in range(1, nopp + 1)]
    st = create_match(seed=seed, players=[{"id": "you", "name": "You"}] + [{"id": o, "name": o} for o in oids], difficulty="medium", town=town)
    pol = me.Policy(json.loads(json.dumps(match_start(st, "you"))))
    if opp == "reference":
        opps = {o: ("ref", ReferenceBot(match_start(st, o))) for o in oids}
    else:
        om = load(opp, "oppmod")
        opps = {o: ("pol", om.Policy(json.loads(json.dumps(match_start(st, o))))) for o in oids}
    queue, slow, dropped, planned = [], 0, 0, 0
    while not st["finished"]:
        tick = st["tick"]
        if lost(seed, town, tick, drop):
            dropped += 1
            acts_me = queue.pop(0) if queue else []
            planned += bool(acts_me)
        else:
            obs = json.loads(json.dumps(observe(st, "you")))
            t = time.perf_counter(); r = pol.act(obs) or {}; slow = max(slow, time.perf_counter() - t)
            acts_me = r.get("actions", []); queue = list(r.get("plan", []))
        acts = {"you": {"tick": tick, "actions": acts_me}}
        for o, (kind, b) in opps.items():
            if kind == "ref": acts[o] = b.actions(observe(st, o))
            else: acts[o] = {"tick": tick, "actions": (b.act(json.loads(json.dumps(observe(st, o)))) or {}).get("actions", [])}
        st = step(st, acts)
    sc = {pid: p["score"] for pid, p in st["players"].items()}
    rank = 1 + sum(1 for pid, v in sc.items() if pid != "you" and v > sc["you"])
    return town, seed, sc["you"], st["players"]["you"]["delivered"], max(v for k, v in sc.items() if k != "you"), rank, slow, dropped, planned
if __name__ == "__main__":
    path = sys.argv[1]; kv = dict(x.split("=", 1) for x in sys.argv[2:])
    seeds = [int(s) for s in kv.get("seeds", "11").split(",")]
    towns = TOWNS if kv.get("towns", "all") == "all" else kv["towns"].split(",")
    env = json.loads(kv.get("env", "{}")); nopp = int(kv.get("nopp", "1")); drop = float(kv.get("drop", "0"))
    t0 = time.time()
    with Pool(int(kv.get("procs", 4))) as p:
        res = p.map(play, [(path, t, s, kv.get("opp", "reference"), nopp, drop, env) for t in towns for s in seeds])
    print(os.path.basename(path), json.dumps(env), f"opp={os.path.basename(kv.get('opp','reference'))}x{nopp} drop={drop}",
          "mean=%.0f min=%d best_opp=%.0f avg_rank=%.2f wins=%d/%d slow=%.2fs dropped=%d planned=%d %ds" % (
          statistics.mean(r[2] for r in res), min(r[2] for r in res), statistics.mean(r[4] for r in res),
          statistics.mean(r[5] for r in res), sum(r[5] == 1 for r in res), len(res), max(r[6] for r in res),
          sum(r[7] for r in res), sum(r[8] for r in res), time.time() - t0))
    if "v" in kv: print(" ".join(f"{r[0][:4]}{r[1]}={r[2]}(#{r[5]})" for r in res))
