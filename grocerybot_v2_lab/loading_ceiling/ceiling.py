"""How much of the loading time can better robot control save? For analysis only.

  ENGINE=<unpacked grocerybot.pyz> PYTHONHASHSEED=0 python3 ceiling.py OUT.jsonl SEEDS TOWNS VARIANTS LOBBIES

VARIANT is any run.py variant, optionally with @ghost: our robots walk through each other (no queues, no detours).
Every row gets "load": for each time a docked truck's queue changes, how long until all of it was loaded, against
  near  = the nearest robot with room fetches each unit on its own, nobody in the way (no control can beat this)
  shelf = a robot already stands at the right shelf for every unit
All times are in ticks (2 robot steps per tick), counted to the tick the last goods are loaded.
"""
import json, os, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "next_trip"))
import run as W
M = W.M
import engine.shop as ES
_variant, _load, _step, _play, _act = M.variant, M.load, M.step, M.play, ES._act
CTX = {}


class Never(dict):
    def __contains__(self, k):
        return False


def variant(name):
    src = _variant(name.split("@")[0])
    if name.endswith("@ghost"):
        for a, b in (("legs, order, chosen, nxt, taken = {}, [], {}, {}, {}", "legs, order, chosen, nxt, taken = {}, [], {}, {}, Never()"),
                     ("at = {p: b for b, p in pos.items() if p != spawn}", "at = {}"),
                     ("elif c == p or (c != spawn and any(q == c for b, q in pos.items() if b != bid)):", "elif c == p:")):
            assert src.count(a) == 1, a
            src = src.replace(a, b)
        src = src.replace("class Policy:", "class Never(dict):\n    def __contains__(self, k):\n        return False\n\n\nclass Policy:", 1)
    return src


M.variant = variant


def act(state, player, bot, *a):
    if CTX.get("ghost") and player["id"] == "you":
        player = {**player, "bots": [bot]}
    return _act(state, player, bot, *a)


ES._act = act


def load(name, i):
    m = _load(name, i)
    if i == 0:
        P = m.Policy
        class Q(P):
            def __init__(s, ms):
                P.__init__(s, ms); CTX["shop"] = s.shop
        m.Policy = Q
    return m


M.load = load


def need(st, t):
    c = Counter()
    for q in t["queue"]:
        o = st["orders"][q]
        c += Counter(o["items_required"]) - Counter(o["items_delivered"])
    return c


def bounds(st, t, c):
    """Steps until the last unit is loaded, one robot per unit. The load itself counts as one step."""
    sh, bots = CTX["shop"], st["players"]["you"]["bots"]
    bay = sh.dist_from(sh.bays[t["id"]])
    near = shelf = 0
    held = Counter()
    for x, n in c.items():
        cells = {p for _, cs in sh.by_type[x] for p in cs}
        room = {}
        for b in bots:
            if len(b["inventory"]) < 3:
                p = tuple(b["position"]); room[b["id"]] = min(sh.dist_from((p,))[q] + bay[q] for q in cells) + 2
        carry = sorted(bay[tuple(b["position"])] + 1 for b in bots for y in b["inventory"] if y == x)
        ways = sorted(carry + sorted(room.values()))
        near = max(near, ways[min(n, len(ways)) - 1])
        shelf = max(shelf, min(bay[q] for q in cells) + 2)
    return (near + 1) // 2, (min(near, shelf) + 1) // 2


def step(st, a):
    n = _step(st, a)
    t1 = n["tick"]
    for t in n["players"]["you"]["trucks"]:
        k, open_ = t["id"], CTX["open"]
        if t["status"] != "docked":
            open_.pop(k, None); continue
        q = tuple(t["queue"]); c = need(n, t)
        cur = open_.get(k)
        if cur and not +c and q == cur["q"]:
            if not cur["done"]:
                cur["done"] = True
                CTX["rows"].append([cur["t"], cur["units"], t1 - cur["t"], cur["near"], cur["shelf"], cur["free"]])
        elif q and +c and (not cur or q != cur["q"]):
            near, shelf = bounds(n, t, c)
            free = sum(not b["inventory"] for b in n["players"]["you"]["bots"])
            open_[k] = dict(q=q, t=t1, units=sum(c.values()), near=near, shelf=shelf, free=free, done=False)
    return n


M.step = step


def play(a):
    CTX.update(ghost=a[0].endswith("@ghost"), open={}, rows=[])
    r = _play(a)
    r["load"] = CTX["rows"]
    d = [x[4] - x[2] for x in r["trips"] if x[0] == "you" and x[2] > 0]
    mine = r["orders"]["you"]
    return {k: r[k] for k in ("cand", "cfg", "town", "seed", "score", "rank", "load")} | dict(
        dock=sum(d) / len(d), trips=len(d), delivered=sum(o["status"] == "delivered" for o in mine), undelivered=sum(o["status"] != "delivered" for o in mine))


if __name__ == "__main__":
    from multiprocessing import Pool
    out, seeds, towns, names, cfg = sys.argv[1:6]
    TW = "bergen bodo grimstad molde oslo tromso trondheim".split() if towns == "all" else towns.split(",")
    done = {(r["cand"], r["cfg"], r["town"], r["seed"]) for r in map(json.loads, open(out))} if os.path.exists(out) else set()
    J = [(m, g, t, int(s)) for s in seeds.split(",") for t in TW for g in cfg.split(",") for m in names.split(",") if g in ("mixed", "5") or g.startswith("f:") or t not in M.SMALL]
    with Pool(int(os.environ.get("JOBS", 4)), maxtasksperchild=4) as p, open(out, "a") as f:
        for r in p.imap_unordered(play, [j for j in J if j not in done], chunksize=1):
            f.write(json.dumps(r) + "\n"); f.flush()
            print(r["cand"], r["cfg"], r["town"], r["seed"], r["score"], r["rank"], round(r["dock"], 1), flush=True)
