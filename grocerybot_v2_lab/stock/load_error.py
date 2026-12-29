"""How well can the loading time be predicted? Three estimates at the same moment, in the ranked bot's own matches.

  ENGINE=<unpacked grocerybot.pyz> PYTHONHASHSEED=0 python3 load_error.py OUT.jsonl SEEDS TOWNS

Every time a truck's queue has grown, predict when all orders now in it are loaded (the engine's ready_at_tick):
  now   the ranked bot: goods left in the whole shop / 3 per tick
  eta1  robots that already have a task: their real distance; the other goods: 3 per tick
  walk  every robot from where it stands: finish the task, then fetch the next goods, up to 3 at a time
The estimates are only written down. The play is the ranked bot's.
"""
import json, os, sys, types
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "next_trip"))
import run as X
M = X.M

SRC = (Path(__file__).parent / "town_ai.py").read_text()
def sub(a, b):
    global SRC
    assert SRC.count(a) == 1, a
    SRC = SRC.replace(a, b)
sub("self.real_eta = False ", "self.real_eta = True ")
sub("if self.real_eta and t[\"id\"] in self.fin:", "if False:")           # fin is computed but never used
sub("        self.backlog = backlog\n", "        self.backlog = backlog\n        self.eta_now = eta\n")
sub("            self.fin = {}\n            for tid in order_t:", "            self.rest = [(tid, dict(remaining[tid])) for tid in order_t]\n            self.fin = {}\n            for tid in order_t:")


def load(i):
    m = types.ModuleType(f"shadow{i}")
    exec(compile(SRC, "shadow", "exec"), m.__dict__)
    return m


def walk(b, v):
    """truck -> tick when its goods are at the bay, following each robot; two steps per tick, one step per pick."""
    tick, shop = v["tick"], b.shop
    at = {x["id"]: (0.0, tuple(x["position"])) for x in v["bots"]}
    done = {}
    def legs(picks, tid):
        return tuple(tuple(cells) for i, _ in picks for lst in shop.by_type.values() for iid, cells in lst if iid == i) + (tuple(shop.bays[tid]),)
    for bid, task in b.tasks.items():
        s = b.to_go(legs(task["picks"], task["truck"])).get(at[bid][1], 40)
        done[task["truck"]] = max(done.get(task["truck"], 0), s)
        at[bid] = (s, tuple(shop.bays[task["truck"]][0]))
    for tid, rem in b.rest:
        goods = [x for x, n in rem.items() for _ in range(max(0, n))]
        while goods:
            best = None
            for bid, (t0, pos) in at.items():
                left, picks, end = goods[:], [], None
                for _ in range(min(3, len(left))):
                    c = None
                    for x in set(left):
                        for iid, cells in shop.by_type[x]:
                            s = b.to_go(legs(picks + [(iid, x)], tid)).get(pos, 999)
                            if c is None or (s, iid) < c[:2]:
                                c = (s, iid, x)
                    picks.append((c[1], c[2])); left.remove(c[2]); end = c[0]
                if best is None or (t0 + end) / len(picks) < best[0]:
                    best = ((t0 + end) / len(picks), bid, t0 + end, left)
            _, bid, end, goods = best
            at[bid] = (end, tuple(shop.bays[tid][0]))
            done[tid] = max(done.get(tid, 0), end)
    return {tid: tick + s / 2 for tid, s in done.items()}


def play(a):
    town, seed = a
    ids = [f"p{i}" for i in range(5 if town in M.SMALL else 9)]
    st = M.create_match(seed=seed, players=[{"id": p, "name": p} for p in ids], difficulty="medium", town=town)
    bots = {}
    for i, p in enumerate(ids):
        bots[p] = load(i).Policy(json.loads(json.dumps(M.match_start(st, p))))
        bots[p].budget = 1e9
    rows, queue, last = [], {}, {}
    while not st["finished"]:
        t, acts = st["tick"], {}
        for p in ids:
            b, v = bots[p], M.view(st, p)
            acts[p] = {"tick": t, "actions": (b.act(v) or {}).get("actions", [])}
            O, w = {o["id"]: o for o in v["orders"]}, None
            for tr in v["trucks"]:
                if tr["owner"] != p:
                    continue
                k, q = (p, tr["id"]), set(tr["queue"])
                new, queue[k] = q - queue.get(k, set()), q
                todo = [o for o in q if O[o].get("ready_at_tick") is None]
                if not new or not todo or tr["id"] not in b.fin:
                    continue
                w = w if w is not None else walk(b, v)
                home = b.arrive.get(tr["id"], t)
                items = lambda o: len(O[o]["items_required"]) - len(O[o]["items_delivered"])
                ahead = [x for x, _ in b.rest]
                n = {x["id"]: x for x in v["trucks"] if x["owner"] == p}
                before = sum(items(o) for x in ahead[:ahead.index(tr["id"])] for o in n[x]["queue"]) if tr["id"] in ahead else 0
                rows.append(dict(town=town, seed=seed, shop=p, tick=t, truck=tr["id"], docked=tr["status"] == "docked", orders=todo,
                                 now=max(b.eta_now[o] for o in todo) - t, eta1=max(home + 1, b.fin[tr["id"]]) + 2 - t,
                                 walk=max(home, w.get(tr["id"], t)) - t, home=home - t, mine=sum(map(items, todo)), before=before,
                                 free=sum(x["id"] not in b.tasks for x in v["bots"]), n=len(todo), last=True))
                if k in last: last[k]["last"] = False
                last[k] = rows[-1]
            for x in acts[p]["actions"]:
                if x.get("type") == "dispatch": last.pop((p, x["truck"]), None)
        st = M.step(st, acts)
        for r in rows:                        # remember when each order was loaded, also if the truck is gone later
            if "ready" not in r:
                z = [st["orders"][o].get("ready_at_tick") for o in r["orders"]]
                if all(x is not None for x in z):
                    r["ready"] = max(z) - r["tick"]
    return [r for r in rows if "ready" in r], {p: st["players"][p]["score"] for p in ids}, len(rows)


if __name__ == "__main__":
    from multiprocessing import Pool
    out, seeds, towns = sys.argv[1:4]
    TW = "bergen bodo grimstad molde oslo tromso trondheim".split() if towns == "all" else towns.split(",")
    with Pool(int(os.environ.get("JOBS", 4))) as pool, open(out, "a") as f:
        for rows, sc, n in pool.imap_unordered(play, [(t, int(s)) for s in seeds.split(",") for t in TW], chunksize=1):
            f.writelines(json.dumps(r) + "\n" for r in rows); f.flush()
            print(rows[0]["town"], rows[0]["seed"], f"{len(rows)}/{n}", list(sc.values()), flush=True)
