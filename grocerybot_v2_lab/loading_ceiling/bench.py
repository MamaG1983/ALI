"""Shop-floor bench: the same loading jobs from real matches, finished by different robot controls.

  bench.py snap OUT.pkl SEEDS TOWNS      collect snapshots from our seat (ranked bot, mixed lobby)
  bench.py run SNAP.pkl VARIANT ...      VARIANT = town_ai.py path, optionally @ghost and +attr=value
Each snapshot is played on with no new orders until every truck at or on its way to the dock is loaded.
"""
import json, os, pickle, statistics as S, sys, types
import ceiling as C
import engine.shop as ES
from pathlib import Path
RANKED = str(Path(__file__).resolve().parents[2] / "grocerybot_v2_town/town_ai.py")


def snap(a):
    seed, town = a
    out, seen = [], {}
    _l = C.load
    def load(name, i):
        m = _l(name, i)
        if i == 0:
            P = m.Policy
            class Q(P):
                def robots(s, st, trucks, orders, dispatched):
                    t = st["tick"]
                    key = tuple((x["id"], tuple(x["queue"])) for x in trucks if x["status"] == "docked" and x["queue"] and x["id"] not in dispatched)
                    left = any(len(orders[o]["items_delivered"]) < len(orders[o]["items_required"]) for _, q in key for o in q)
                    if left and key != seen.get("k") and t - seen.get("t", -9) >= 5:
                        seen.update(k=key, t=t)
                        O = {o: orders[o] for x in trucks for o in x["queue"]}
                        out.append(json.loads(json.dumps(dict(tick=t, bots=st["bots"], trucks=[{k: x[k] for k in ("id", "status", "queue")} for x in trucks if x["id"] not in dispatched],
                                   orders=O, tasks=[[b, v] for b, v in s.tasks.items()], dep=s.dep_est, arrive=s.arrive, seed=seed, town=town))))
                    return P.robots(s, st, trucks, orders, dispatched)
            m.Policy = Q
        return m
    C.M.load = load
    C.play(("base", "mixed", town, seed))
    C.M.load = _l
    return out


def make(v):
    """A bare policy: only what the robot code uses."""
    ghost = v.endswith("@ghost"); v = v.removesuffix("@ghost")
    path, *opt = v.split("+")
    src = Path(RANKED if path == "base" else path).read_text()
    if ghost:
        C._variant, keep = (lambda n: src), C._variant
        src = C.variant("x@ghost"); C._variant = keep
    m = types.ModuleType("b"); exec(compile(src, path, "exec"), m.__dict__)
    class R:
        def __init__(s, *a): pass
        def tree(s, *a, **k): return {}
    m.Roads = R
    ms = START
    P = m.Policy(ms)
    for o in opt:
        k, x = o.split("="); assert hasattr(P, k), k; setattr(P, k, type(getattr(P, k))(float(x)))
    return P, ghost


def finish(P, ghost, s):
    s = json.loads(json.dumps(s)); C.CTX["ghost"] = ghost
    P.tasks = {b: {"truck": t["truck"], "picks": [tuple(x) for x in t["picks"]]} for b, t in s["tasks"]}
    P.dep_est, t0 = dict(s["dep"]), s["tick"]
    player = {"id": "you", "bots": s["bots"], "trucks": s["trucks"]}
    state = {"shop": START["shop"], "rules": START["rules"], "orders": s["orders"], "tick": t0}
    goal = {t["id"]: s["arrive"].get(t["id"], 1e9) for t in s["trucks"]}
    done, rej = {}, []
    while state["tick"] < t0 + 60:
        t = state["tick"]
        for x in s["trucks"]:
            if x["status"] != "docked" and goal[x["id"]] <= t:
                x["status"] = "docked"
            if x["queue"] and goal[x["id"]] < 1e8 and x["id"] not in done and all(len(s["orders"][o]["items_delivered"]) == len(s["orders"][o]["items_required"]) for o in x["queue"]):
                done[x["id"]] = t - max(t0, goal[x["id"]])
        if len(done) == sum(bool(x["queue"]) and goal[x["id"]] < 1e8 for x in s["trucks"]):
            break
        P.arrive = {k: max(v, t) for k, v in s["arrive"].items()}
        acts = P.robots({"tick": t, "bots": json.loads(json.dumps(s["bots"]))}, s["trucks"], s["orders"], set())
        ES.shop_actions(state, player, list(enumerate(acts)), rej)
        state["tick"] += 1
    miss = sum(bool(x["queue"]) and goal[x["id"]] < 1e8 and x["id"] not in done for x in s["trucks"])
    return [done.get(x["id"], 60) for x in s["trucks"] if x["queue"] and goal[x["id"]] < 1e8], len(rej), miss


def run1(a):
    v, snaps = a
    import time
    P, g = make(v); t = time.time()
    r = [finish(P, g, s) for s in snaps]
    return v, r, time.time() - t


from engine.simulation import create_match, match_start
START = json.loads(json.dumps(match_start(create_match(seed=1, players=[{"id": "you", "name": "y"}], difficulty="medium", town="kongsberg"), "you")))

if __name__ == "__main__":
    from multiprocessing import Pool
    if sys.argv[1] == "snap":
        with Pool(4) as p:
            res = p.map(snap, [(int(s), t) for s in sys.argv[3].split(",") for t in sys.argv[4].split(",")], chunksize=1)
        A = [x for r in res for x in r]
        pickle.dump(A, open(sys.argv[2], "wb")); print(len(A), "snapshots")
    else:
        A = pickle.load(open(sys.argv[2], "rb")); names = sys.argv[3:]
        k = 100
        with Pool(4) as p:
            parts = p.map(run1, [(v, A[i:i + k]) for v in names for i in range(0, len(A), k)], chunksize=1)
        R = {}
        for v, r, t in parts:
            R.setdefault(v, [[], 0]); R[v][0] += r; R[v][1] += t
        b = [S.mean(x[0]) for x in R[names[0]][0]]
        for v in names:
            r, t = R[v]; m = [S.mean(x[0]) for x in r]; d = [y - x for x, y in zip(b, m)]
            print(f"{v[-60:]:60s} ticks/truck {S.mean(m):6.3f}  diff {S.mean(d):+.3f} ± {S.stdev(d) / len(d) ** .5:.3f}  rejected {sum(x[1] for x in r)} unfinished {sum(x[2] for x in r)}  {t:.0f}s")
