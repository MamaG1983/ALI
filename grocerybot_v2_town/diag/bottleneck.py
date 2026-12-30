"""Share of robot and truck time per activity, for the whole match and for ticks 0-59.

  python3 bottleneck.py CAND.py TOWN SEED [n=8]

Robots: walk_item, pick, walk_bay, load, bay_wait (in a load cell without loading),
blocked_* (task but no move), idle_holding, idle_missing (no task while items for docked
trucks are neither carried, planned nor picked this tick) and idle_ok (nothing to do).
Trucks: road, dock_empty, dock_picking, dock_last_item, dock_loadtimer, dock_ready.
Reads the candidate's `tasks` attribute, so it fits town_ai.py-style bots.
"""
import json, os, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C

cand, town, seed = os.path.abspath(sys.argv[1]), sys.argv[2], int(sys.argv[3])
n = int(sys.argv[4]) if len(sys.argv) > 4 else 8
st, pols, _ = C.make_match(cand, town, seed, n)
P = pols["you"]
ms = C.match_start(st, "you")
itype = {it["id"]: it["type"] for it in ms["shop"]["items"]}
cells = {tuple(c) for b in ms["shop"]["bays"] for c in b["load_cells"]}
R = {"all": Counter(), "t60": Counter()}; T = {"all": Counter(), "t60": Counter()}
while not st["finished"]:
    ob = C.observe(st, "you"); tick = ob["tick"]
    acts = C.actions_for(st, pols)
    orders = {o["id"]: o for o in ob["orders"]}
    trucks = [t for t in ob["trucks"] if t["owner"] == "you"]
    need = Counter()
    for t in trucks:
        if t["status"] == "docked":
            for oid in t["queue"]:
                o = orders.get(oid)
                if o:
                    need += Counter(o["items_required"]) - Counter(o["items_delivered"])
    held = Counter(x for b in ob["bots"] for x in b["inventory"])
    planned = Counter(tp for t in P.tasks.values() for _, tp in t["picks"])
    planned.update(itype[a["item_id"]] for a in acts["you"]["actions"] if a.get("action") == "pick_up")
    missing = sum((need - held - planned).values())
    mine = {}
    for a in acts["you"]["actions"]:
        if "bot" in a:
            mine.setdefault(a["bot"], []).append(a["action"])
    for b in ob["bots"]:
        task, a, pos = P.tasks.get(b["id"]), mine.get(b["id"], []), tuple(b["position"])
        moved = any(x != "wait" for x in a)
        if "load" in a: c = "load"
        elif "pick_up" in a: c = "pick"
        elif task and task["picks"]: c = "walk_item" if moved else "blocked_item"
        elif task: c = "bay_wait" if pos in cells else ("walk_bay" if moved else "blocked_bay")
        elif b["inventory"]: c = "idle_holding"
        else: c = "idle_missing" if missing else "idle_ok"
        R["all"][c] += 1
        if tick < 60: R["t60"][c] += 1
    for t in trucks:
        if t["status"] != "docked":
            c = "road"
        else:
            q = [orders[o] for o in t["queue"] if o in orders]
            if not q: c = "dock_empty"
            elif all(o["ready_at_tick"] is not None and o["ready_at_tick"] <= tick for o in q): c = "dock_ready"
            elif all(o["ready_at_tick"] is not None for o in q): c = "dock_loadtimer"
            elif sum(len(o["items_required"]) - len(o["items_delivered"]) for o in q) <= 1: c = "dock_last_item"
            else: c = "dock_picking"
        T["all"][c] += 1
        if tick < 60: T["t60"][c] += 1
    st = C.step(st, acts)
pct = lambda c: {k: round(100 * v / sum(c.values()), 1) for k, v in sorted(c.items())}
print(json.dumps({"town": town, "seed": seed, "score": st["players"]["you"]["score"], "delivered": st["players"]["you"]["delivered"],
                  "robots": pct(R["all"]), "robots_t60": pct(R["t60"]), "trucks": pct(T["all"]), "trucks_t60": pct(T["t60"])}, indent=1))
