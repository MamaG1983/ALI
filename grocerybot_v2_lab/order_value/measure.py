"""Which orders are worth claiming? Full matches with the real engine, one seat = the variant.

  ENGINE=<unpacked grocerybot.pyz> PYTHONHASHSEED=0 python3 measure.py OUT.jsonl SEEDS TOWNS VARIANTS LOBBIES
  e.g.  measure.py out.jsonl 1001,1002 all base,mu5,lam9 mixed,9

Variants are the ranked bot (grocerybot_v2_town/town_ai.py) with other constants, joined by "+":
lamX = points per driving tick (ranked: 7), muX = extra cost in points per item, gainX = smallest gain for
one more order, now = leave as soon as the truck is loaded (claude/depart-now), msK = grow a batch from each of the K best first orders and keep the best batch.
Rivals never change with the variant. No wall-clock cutoffs, so results are repeatable.
"""
import gc, json, os, re, sys, types
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("ENGINE", ""))
from engine.bots import ReferenceBot
from engine.simulation import create_match, match_start, observe, step
RANKED = HERE.parents[1] / "grocerybot_v2_town" / "town_ai.py"
SRC = RANKED.read_text()
RIV = ["base", "base", "lam6", "ref", "lam8.5", "lam3+gain-40", "lam3+gain-40"]
SMALL = ("grimstad", "molde")       # five shop sites

A = '''            if best is None or v > best[0]:
                best = (v, s)
        return best'''
B = "        return pts - self.lam * T\n\n    def simulate_cached"
WAIT = '''            elif not waiting and tick - max(orders[o]["ready_at_tick"] for o in ready) >= 5:
                go = True   # fully loaded for 5 ticks: more orders are unlikely to come soon enough
'''
SEED = '''                seed_v, seed = best
                # Grow from the seed; accept the batch if its total is positive.
'''


def variant(name):
    src = SRC
    def rep(a, b):
        nonlocal src
        assert src.count(a) == 1, (name, a, src.count(a))
        src = src.replace(a, b)
    for part in name.split("+"):
        if part == "base":
            continue
        if part == "now":           # claude/depart-now: leave as soon as everything claimed is loaded
            rep(WAIT, "            elif not waiting:\n                go = True   # fully loaded: leave now (waiting 5 ticks for more orders cost points, 24.12)\n")
            continue
        kind, x = re.fullmatch(r"(lam|mu|gain|ms|trip)(-?[\d.]+)", part).groups()
        if kind == "lam":
            rep("self.lam = 7.0 ", f"self.lam = {float(x)} ")
        elif kind == "gain":
            rep("self.min_gain = 0.0", f"self.min_gain = {float(x)}")
        elif kind == "trip":
            rep("self.min_trip = -80.0 ", f"self.min_trip = {float(x)} ")
        elif kind == "mu":
            cost = f"{float(x)} * sum(len(orders[q]['items_required']) for q in %s)"
            rep(B, B.replace("self.lam * T", "self.lam * T - " + cost % "seq", 1))
            rep(A, A.replace("            if best", f"            v -= {cost % 's'}\n            if best", 1))
        elif kind == "ms":
            rep(SEED, f'''                seed_v, seed = best
                tops = sorted(((self.value([o["id"]], dep_with(len(o["items_required"])), orders), o["id"]) for o in pool), reverse=True)[:{int(x)}]
                top_v = None
                for sv, sid in tops:
                    s, e, c = [sid], len(orders[sid]["items_required"]), sv
                    while len(s) < min(5, p["slots"]):
                        b = None
                        for o in pool:
                            if o["id"] in s:
                                continue
                            v, s2 = self.insert_best(s, o["id"], dep_with(e + len(o["items_required"])), orders)
                            if b is None or v > b[0]:
                                b = (v, s2, len(o["items_required"]))
                        if b is None or b[0] - c <= self.min_gain:
                            break
                        c, s, e = b[0], b[1], e + b[2]
                    if top_v is None or c > top_v:
                        top_v, seed_v, seed = c, sv, sid
''')
    return src


def load(name, i):
    m = types.ModuleType(f"bot_{i}")
    exec(compile(variant(name), name, "exec"), m.__dict__)
    return m


_c = {}


def view(st, p):
    o = observe(st, p, copy=False)
    slow = o["traffic"].pop("slow_edges")
    k = (st["seed"], st["tick"])
    if _c.get("k") != k:
        _c["k"], _c["v"] = k, json.loads(json.dumps(slow))
    o = json.loads(json.dumps(o))
    o["traffic"]["slow_edges"] = _c["v"]
    return o


def rivals(cfg, town):
    if cfg == "mixed":
        return RIV if town not in SMALL else ["base", "lam6", "ref", "lam3+gain-40"]
    return ["base"] * (int(cfg) - 1)


def play(a):
    cand, cfg, town, seed = a
    seats = [("you", cand)] + [(f"r{i}", n) for i, n in enumerate(rivals(cfg, town))]
    st = create_match(seed=seed, players=[{"id": p, "name": p} for p, _ in seats], difficulty="medium", town=town)
    bots = {}
    for i, (p, n) in enumerate(seats):
        ms = match_start(st, p)
        if n == "ref":
            bots[p] = ReferenceBot(ms)
        else:
            bots[p] = load(n, i).Policy(json.loads(json.dumps(ms)))
            bots[p].budget = 1e9
    gc.collect(); gc.freeze(); gc.disable()
    dock, trips = {}, []            # truck -> tick it docked
    lost = dict.fromkeys(bots, 0)    # claims lost to a faster truck
    while not st["finished"]:
        t, acts = st["tick"], {}
        for p, n in seats:
            acts[p] = bots[p].actions(observe(st, p)) if n == "ref" else {"tick": t, "actions": (bots[p].act(view(st, p)) or {}).get("actions", [])}
        st = step(st, acts)
        for p in bots:
            lost[p] += sum(x['reason'].startswith('Contested') for x in st['rejected'].get(p, []))
        for p, v in st["players"].items():
            for tr in v["trucks"]:
                k = (p, tr["id"])
                if tr["status"] == "docked":
                    if k not in dock:
                        dock[k] = [st["tick"], None]
                    if tr["queue"] and dock[k][1] is None:
                        dock[k][1] = st["tick"]
                elif k in dock:
                    trips.append([p, tr["id"], dock[k][0], dock.pop(k)[1], st["tick"], list(tr["cargo"])])
    gc.enable()
    O = st["orders"]
    orders = {p: [] for p, _ in seats}
    for o in O.values():
        if o["by"] and o["status"] in ("delivered", "undelivered"):
            d = o["direct"][o["by"]]
            orders[o["by"]].append(dict(id=o["id"], reward=o["reward"], points=o["points"], bonus=o.get("rush_bonus", 0), late=round(o.get("late_seconds") or 0),
                                        items=len(o["items_required"]), secs=round(d[0]), near=round(o["direct_seconds"]), claimed=o.get("claimed_tick"),
                                        rel=o["released_tick"], got=o.get("delivered_at") and round(o["delivered_at"] / 20, 1), status=o["status"]))
    sc = {p: v["score"] for p, v in st["players"].items()}
    return dict(cand=cand, cfg=cfg, town=town, seed=seed, score=sc["you"], rank=1 + sum(v > sc["you"] for v in sc.values()), scores=sc, lost=lost,
                bots=dict(seats), orders=orders, trips=trips)


if __name__ == "__main__":
    from multiprocessing import Pool
    out, seeds, towns, names, cfg = sys.argv[1:6]
    TW = "bergen bodo grimstad molde oslo tromso trondheim".split() if towns == "all" else towns.split(",")
    done = {(r["cand"], r["cfg"], r["town"], r["seed"]) for r in map(json.loads, open(out))} if os.path.exists(out) else set()
    jobs = [(m, g, t, int(s)) for s in seeds.split(",") for t in TW for g in cfg.split(",") for m in names.split(",") if g != "9" or t not in SMALL]
    jobs = [j for j in jobs if j not in done]
    with Pool(int(os.environ.get("JOBS", 4))) as pool, open(out, "a") as f:
        for r in pool.imap_unordered(play, jobs, chunksize=1):
            f.write(json.dumps(r) + "\n"); f.flush()
            print(r["cand"], r["cfg"], r["town"], r["seed"], r["score"], r["rank"], flush=True)
