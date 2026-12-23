"""Paired solo / mixed-league measurement with truck-time DIAG.

Copy used by the pick/load experiment branch. Runtime copies live under /tmp/gb/pick.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from collections import Counter
from multiprocessing import Pool

sys.path.insert(0, "/tmp/gb/pyz")
from engine.bots import ReferenceBot
from engine.simulation import create_match, match_start, observe, step

TOWNS = "bergen bodo grimstad molde oslo tromso trondheim".split()
SMALL = {"grimstad", "molde"}
TRUCK_KEYS = ("docked_empty", "docked_loading", "docked_ready", "out", "returning")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def league_for(town):
    if town in SMALL:
        return [("lam7", 7.0, 0.0), ("lam6", 6.0, 0.0), ("ref", None, None), ("agg", 3.0, -40.0)]
    return [
        ("lam7", 7.0, 0.0),
        ("lam7b", 7.0, 0.0),
        ("lam6", 6.0, 0.0),
        ("ref", None, None),
        ("lam55", 5.5, 0.0),
        ("agg", 3.0, -40.0),
        ("agg2", 3.0, -40.0),
    ]


def truck_pct(truck: Counter) -> dict:
    tot = sum(truck.values()) or 1
    return {k: round(100.0 * truck.get(k, 0) / tot, 1) for k in TRUCK_KEYS}


def play(job):
    label, path, mode, town, seed, opp_base = job
    mod = load(path, f"bot_{label}_{town}_{seed}_{mode}")
    if mode == "solo":
        ids = ["you"]
        rivals_spec = []
    else:
        rivals_spec = league_for(town)
        ids = ["you"] + [f"opp{i}" for i in range(1, len(rivals_spec) + 1)]

    st = create_match(
        seed=seed,
        players=[{"id": p, "name": p} for p in ids],
        difficulty="medium",
        town=town,
    )
    start = match_start(st, "you")
    me = mod.Policy(json.loads(json.dumps(start)))
    diag = None
    if hasattr(mod, "Diag"):
        try:
            diag = mod.Diag(start)
        except Exception:
            diag = None

    rivals = {}
    if rivals_spec:
        base_mod = load(opp_base, f"oppbase_{label}_{town}_{seed}")
        for pid, (kind, lam, gain) in zip(ids[1:], rivals_spec):
            s = match_start(st, pid)
            if kind == "ref":
                rivals[pid] = ("ref", ReferenceBot(s))
            else:
                pol = base_mod.Policy(json.loads(json.dumps(s)))
                pol.lam = lam
                pol.min_gain = gain
                rivals[pid] = ("pol", pol)

    truck = Counter()
    while not st["finished"]:
        obs = json.loads(json.dumps(observe(st, "you")))
        reply = me.act(obs) or {"tick": st["tick"], "actions": []}
        acts = {"you": reply}
        for pid, (kind, bot) in rivals.items():
            o = observe(st, pid)
            if kind == "ref":
                acts[pid] = bot.actions(o)
            else:
                acts[pid] = bot.act(json.loads(json.dumps(o))) or {
                    "tick": st["tick"],
                    "actions": [],
                }
        if diag is not None:
            try:
                diag.update(obs, reply)
            except Exception:
                diag = None
        else:
            orders = {o["id"]: o for o in obs["orders"]}
            for t in obs["trucks"]:
                if t["owner"] != obs["you"]:
                    continue
                if t["status"] == "docked":
                    q = [orders[o] for o in t["queue"] if o in orders]
                    if not q:
                        truck["docked_empty"] += 1
                    elif all(o.get("ready_at_tick") is not None for o in q):
                        truck["docked_ready"] += 1
                    else:
                        truck["docked_loading"] += 1
                else:
                    truck["returning" if t.get("returning") else "out"] += 1
        st = step(st, acts)

    if diag is not None:
        truck = diag.truck
        trips = list(diag.trips)
    else:
        trips = []

    scores = {pid: st["players"][pid]["score"] for pid in ids}
    delivered = st["players"]["you"]["delivered"]
    on_time = st["players"]["you"]["on_time"]
    mine = scores["you"]
    place = 1 + sum(1 for pid, sc in scores.items() if pid != "you" and sc > mine)
    return {
        "label": label,
        "mode": mode,
        "town": town,
        "seed": seed,
        "players": len(ids),
        "score": mine,
        "delivered": delivered,
        "on_time": on_time,
        "place": place,
        "top3": place <= 3,
        "truck": truck_pct(truck),
        "truck_raw": dict(truck),
        "trips": len(trips),
        "orders_per_trip": round(sum(trips) / len(trips), 2) if trips else None,
    }


def summarize(rows):
    n = len(rows) or 1
    truck_sum = Counter()
    for r in rows:
        for k, v in r["truck_raw"].items():
            truck_sum[k] += v
    return {
        "n": len(rows),
        "score_sum": sum(r["score"] for r in rows),
        "score_mean": round(sum(r["score"] for r in rows) / n, 1),
        "delivered_sum": sum(r["delivered"] for r in rows),
        "on_time_sum": sum(r["on_time"] for r in rows),
        "place_mean": round(sum(r["place"] for r in rows) / n, 2),
        "top3": sum(1 for r in rows if r["top3"]),
        "truck": truck_pct(truck_sum),
        "trips_sum": sum(r["trips"] for r in rows),
    }


def main():
    label = sys.argv[1]
    path = sys.argv[2]
    mode = sys.argv[3]  # solo | mixed
    seeds = [int(s) for s in sys.argv[4].split(",")]
    towns = TOWNS if len(sys.argv) < 6 or sys.argv[5] == "all" else sys.argv[5].split(",")
    opp_base = sys.argv[6] if len(sys.argv) > 6 else "/tmp/gb/pick/base.py"
    jobs = [(label, path, mode, town, seed, opp_base) for town in towns for seed in seeds]
    procs = int(os.environ.get("PROCS", "4"))
    t0 = time.time()
    rows = []
    with Pool(procs) as pool:
        for row in pool.imap_unordered(play, jobs):
            rows.append(row)
            print(json.dumps(row), flush=True)
    out = f"/tmp/gb/pick/{label}_{mode}.json"
    with open(out, "w") as f:
        json.dump({"rows": rows, "summary": summarize(rows)}, f)
    print("SUMMARY", json.dumps(summarize(rows)), flush=True)
    print("WROTE", out, "n", len(rows), "elapsed", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
