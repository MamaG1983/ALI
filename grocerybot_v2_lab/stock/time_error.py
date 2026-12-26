"""How wrong are the ranked bot's time estimates, and could it learn them during a match?

  ENGINE=<unpacked grocerybot.pyz> PYTHONHASHSEED=0 python3 time_error.py OUT.jsonl SEEDS TOWNS

Every seat is the ranked bot (9 seats, 5 in Grimstad and Molde). One row per shop: predicted and real ticks for
drive (departure -> each customer -> home), back (last customer -> dock, predicted when the truck turns home)
and load (last claim -> departure).
"""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "next_trip"))
import run as X
M = X.M


def play(a):
    town, seed = a
    ids = [f"p{i}" for i in range(5 if town in M.SMALL else 9)]
    st = M.create_match(seed=seed, players=[{"id": p, "name": p} for p in ids], difficulty="medium", town=town)
    bots = {}
    for i, p in enumerate(ids):
        bots[p] = M.load("base", i).Policy(json.loads(json.dumps(M.match_start(st, p))))
        bots[p].budget = 1e9
    out = {p: dict(drive=[], stop=[], back=[], load=[]) for p in ids}
    trip, back, load, was = {}, {}, {}, {}
    while not st["finished"]:
        t, acts = st["tick"], {}
        for p in ids:
            b, v = bots[p], M.view(st, p)
            acts[p] = {"tick": t, "actions": (b.act(v) or {}).get("actions", [])}
            orders, new = {o["id"]: o for o in v["orders"]}, {}
            for x in acts[p]["actions"]:
                if x.get("type") == "claim":
                    new[x["truck"]] = new.get(x["truck"], 0) + len(orders[x["order"]]["items_required"])
                if x.get("type") == "dispatch":
                    k = (p, x["truck"])
                    _, T, arr = b.simulate(x["stops"], t, orders)
                    trip[k] = (t, T, dict(zip(x["stops"], arr)))
                    if k in load:
                        out[p]["load"].append((load[k][0], load[k][1], t - load[k][0]))
                        del load[k]
            for tr, n in new.items():
                load[p, tr] = (t, max(b.dep_est.get(tr, t), t + 7 + (b.backlog + n) / b.pick_rate) - t)
            for tr in v["trucks"]:
                if tr["owner"] == p and tr.get("returning") and (p, tr["id"]) not in back:
                    back[p, tr["id"]] = (t, b.arrive[tr["id"]] - t)
        st = M.step(st, acts)
        for p, v in st["players"].items():
            for tr in v["trucks"]:
                k = (p, tr["id"])
                if tr["status"] == "docked" and was.get(k, "docked") != "docked":
                    if k in trip:
                        t0, T, arr = trip.pop(k)
                        out[p]["drive"].append((t0, T, st["tick"] - t0))
                        for o, x in arr.items():
                            if st["orders"][o].get("delivered_at"):
                                out[p]["stop"].append((t0, x - t0, st["orders"][o]["delivered_at"] / 20 - t0))
                    if k in back:
                        t0, T = back.pop(k)
                        out[p]["back"].append((t0, T, st["tick"] - t0))
                was[k] = tr["status"]
    return [dict(town=town, seed=seed, shop=p, score=st["players"][p]["score"], **out[p]) for p in ids]


if __name__ == "__main__":
    from multiprocessing import Pool
    out, seeds, towns = sys.argv[1:4]
    with Pool(int(os.environ.get("JOBS", 4))) as pool, open(out, "a") as f:
        for rows in pool.imap_unordered(play, [(t, int(s)) for s in seeds.split(",") for t in towns.split(",")], chunksize=1):
            f.writelines(json.dumps(r) + "\n" for r in rows); f.flush()
            print(rows[0]["town"], rows[0]["seed"], [r["score"] for r in rows], flush=True)
