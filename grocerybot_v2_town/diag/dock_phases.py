"""Where a truck's time at the shop goes, per stay at the dock.

  python3 dock_phases.py CAND.py TOWN SEED [n=9]

For each stay (arrival -> departure) of the candidate's trucks: orders queued at arrival,
ticks until the last order is claimed, ticks from the last claim until every queued order
is fully picked, and ticks from then until departure. Stays that start before tick 60 are
reported apart.
"""
import os, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C

cand, town, seed = os.path.abspath(sys.argv[1]), sys.argv[2], int(sys.argv[3])
n = int(sys.argv[4]) if len(sys.argv) > 4 else 9
st, pols, _ = C.make_match(cand, town, seed, n)
prev, cur, rows = {}, {}, []
while not st["finished"]:
    ob = C.observe(st, "you"); tick = ob["tick"]
    acts = C.actions_for(st, pols)
    orders = {o["id"]: o for o in ob["orders"]}
    for t in ob["trucks"]:
        if t["owner"] != "you":
            continue
        tid, s1 = t["id"], t["status"]; s0 = prev.get(tid)
        if s1 == "docked" and s0 not in (None, "docked"):
            cur[tid] = {"arr": tick, "q0": len(t["queue"]), "last": tick, "seen": set(t["queue"]), "ready": None}
        if s1 == "docked" and tid in cur:
            e = cur[tid]
            new = set(t["queue"]) - e["seen"]
            if new:
                e["last"], e["ready"] = tick, None
                e["seen"] |= new
            q = [orders[o] for o in t["queue"] if o in orders]
            if q and e["ready"] is None and all(o["ready_at_tick"] is not None for o in q):
                e["ready"] = tick
        if s0 == "docked" and s1 != "docked" and tid in cur:
            e = cur.pop(tid); e["dep"] = tick; e["n"] = len(e["seen"]); rows.append(e)
        prev[tid] = s1
    st = C.step(st, acts)


def summ(rs, tag):
    if not rs:
        return
    f = lambda k: round(statistics.mean(k(r) for r in rs), 1)
    print(f"{tag}: stays {len(rs)}  dwell {f(lambda r: r['dep'] - r['arr'])}  queued at arrival {f(lambda r: r['q0'])}"
          f"  orders {f(lambda r: r['n'])}  arrival->last claim {f(lambda r: r['last'] - r['arr'])}"
          f"  last claim->all picked {f(lambda r: (r['ready'] or r['dep']) - r['last'])}"
          f"  all picked->departure {f(lambda r: r['dep'] - (r['ready'] or r['dep']))}")


summ([r for r in rows if r["arr"] < 60], f"{town} {seed} start (arrival < t60)")
summ([r for r in rows if r["arr"] >= 60], f"{town} {seed} rest")
print("score", st["players"]["you"]["score"], "delivered", st["players"]["you"]["delivered"])
