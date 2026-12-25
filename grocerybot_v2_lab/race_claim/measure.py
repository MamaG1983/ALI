"""Paired mixed-league matches: ranked bot vs race-aware claim candidate.

  ENGINE=/tmp/gbengine PYTHONHASHSEED=0 python3 measure.py OUT.jsonl SEEDS TOWNS BOTS
  e.g.  measure.py pilot.jsonl 3101,3102 all base,race

base = grocerybot_v2_town/town_ai.py
race = town_ai.py in this folder
Liga: 8 seter (5 i Grimstad/Molde): base x2, lam6 x2, Reference, aggressiv x2.
"""
import json, os, sys, types, gc
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("ENGINE", "/tmp/gbengine"))
from engine.simulation import create_match, match_start, observe, step
from engine.bots import ReferenceBot

RANKED = HERE.parents[1] / "grocerybot_v2_town" / "town_ai.py"
CAND = HERE / "town_ai.py"
EDITS = {
    "lam6": [("self.lam = 7.0", "self.lam = 6.0")],
    "aggr": [("self.lam = 7.0", "self.lam = 3.0"), ("self.min_gain = 0.0", "self.min_gain = -40.0")],
}
RIV = ["base", "base", "lam6", "ref", "lam6", "aggr", "aggr"]
SMALL = ("grimstad", "molde")
TOWNS = "bergen bodo grimstad molde oslo tromso trondheim".split()


def load(name, i):
    if name == "race":
        src = CAND.read_text()
    else:
        src = RANKED.read_text()
        for a, b in EDITS.get(name, []):
            assert a in src, (name, a)
            src = src.replace(a, b)
    m = types.ModuleType(f"{name}_{i}")
    exec(compile(src, name, "exec"), m.__dict__)
    return m


def seats_for(town, cand):
    riv = ["base", "lam6", "ref", "aggr"] if town in SMALL else RIV
    return [("you", cand)] + [(f"r{i}", n) for i, n in enumerate(riv)]


def play(job):
    cand, town, seed = job
    seats = seats_for(town, cand)
    st = create_match(seed=seed, players=[{"id": p, "name": p} for p, _ in seats], difficulty="medium", town=town)
    bots = {}
    for i, (p, n) in enumerate(seats):
        ms = match_start(st, p)
        bots[p] = ReferenceBot(ms) if n == "ref" else load(n, i).Policy(json.loads(json.dumps(ms)))
        if n != "ref" and hasattr(bots[p], "budget"):
            bots[p].budget = 1e9
    gc.collect()
    claims = won = lost = contested = 0
    claim_returning = 0
    while not st["finished"]:
        t = st["tick"]
        acts = {}
        our_claims = []
        our_trucks = {tr["id"]: tr for tr in st["players"]["you"]["trucks"]}
        rival_claimed = set()
        for p, n in seats:
            if n == "ref":
                acts[p] = bots[p].actions(observe(st, p))
            else:
                acts[p] = {"tick": t, "actions": (bots[p].act(json.loads(json.dumps(observe(st, p)))) or {}).get("actions", [])}
            batch = acts[p]["actions"] if isinstance(acts[p], dict) else acts[p]
            if p == "you":
                our_claims = [a for a in batch if a.get("type") == "claim"]
            else:
                for a in batch:
                    if a.get("type") == "claim":
                        rival_claimed.add(a.get("order"))
        pending = []
        for a in our_claims:
            claims += 1
            tr = our_trucks.get(a.get("truck"))
            if tr and tr.get("returning"):
                claim_returning += 1
            pending.append(a.get("order"))
            if a.get("order") in rival_claimed:
                contested += 1
        before = {oid: o["status"] for oid, o in st["orders"].items()}
        st = step(st, acts)
        lost += sum(1 for r in st["rejected"].get("you", []) if str(r.get("reason", "")).startswith("Contested"))
        for oid in pending:
            o = st["orders"].get(oid)
            if o and o.get("by") == "you":
                won += 1
    delivered = [o for o in st["orders"].values() if o.get("by") == "you" and o["status"] == "delivered"]
    trips = {}
    for o in delivered:
        trips.setdefault((o.get("truck"), o.get("dispatched_tick")), []).append(o)
    sc = {p: v["score"] for p, v in st["players"].items()}
    rank = 1 + sum(v > sc["you"] for p, v in sc.items() if p != "you")
    return dict(
        cand=cand, town=town, seed=seed, score=sc["you"], rank=rank, top3=rank <= 3,
        scores=sc, delivered=len(delivered), trips=len(trips),
        orders_per_trip=(len(delivered) / len(trips) if trips else 0.0),
        claims=claims, claims_won=won, contested=contested, contested_lost=lost,
        claim_returning=claim_returning, n_players=len(seats),
        late=sum(o.get("late_seconds", 0) > 0 for o in delivered),
        undelivered=sum(1 for o in st["orders"].values() if o.get("by") == "you" and o["status"] != "delivered"),
    )


if __name__ == "__main__":
    from multiprocessing import Pool
    out, seeds, towns, modes = sys.argv[1:5]
    TW = TOWNS if towns == "all" else towns.split(",")
    jobs = [(m, t, int(s)) for s in seeds.split(",") for t in TW for m in modes.split(",")]
    done = set()
    if os.path.exists(out):
        done = {(r["cand"], r["town"], r["seed"]) for r in map(json.loads, open(out))}
    jobs = [j for j in jobs if j not in done]
    with Pool(int(os.environ.get("PROCS", "4"))) as pool, open(out, "a") as f:
        for r in pool.imap_unordered(play, jobs, chunksize=1):
            f.write(json.dumps(r) + "\n")
            f.flush()
            print(r["cand"], r["town"], r["seed"], r["score"], r["rank"], r["delivered"], r["contested_lost"], flush=True)
