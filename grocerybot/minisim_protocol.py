"""Offline smoke simulator, NOT the official Grocery Bot engine.

Models a one-round leaving state, future order only after leaving, and
bottom-right collision-exempt spawn; maps and timing remain synthetic.
Usage: python3 minisim_protocol.py BOTMODULE STORE SEEDS [--none-rub]
"""
import importlib
import random
import sys
import time

STORES = {  # w, h, bots, trucks, products, (min,max) items, (away min,max), rounds
    "easy": (12, 10, 1, 2, 4, (3, 4), (6, 10), 300),
    "medium": (16, 12, 3, 3, 8, (3, 5), (7, 13), 300),
    "hard": (22, 14, 5, 3, 12, (3, 5), (7, 13), 300),
    "expert": (28, 18, 10, 4, 16, (4, 6), (12, 20), 300),
    "nightmare": (30, 18, 20, 6, 21, (4, 7), (15, 25), 500),
}
DIRS = {"move_up": (0, -1), "move_down": (0, 1), "move_left": (-1, 0), "move_right": (1, 0)}


def build(store, rng):
    w, h, nb, nt, npr, *_ = STORES[store]
    walls = set()
    for x in range(w):
        walls.add((x, 0))
        walls.add((x, h - 1))
    for y in range(h):
        walls.add((0, y))
        walls.add((w - 1, y))
    # shelf columns in pairs with aisles between, rows 2..h-5
    shelves = []
    x = 2
    while x < w - 2:
        for y in range(2, h - 4):
            if y == (h - 4) // 2 + 1:
                continue  # cross aisle
            shelves.append((x, y))
        x += 3
    products = [f"p{i}" for i in range(npr)]
    items = []
    for i, pos in enumerate(shelves):
        items.append({"id": f"s{i}", "type": products[(i * npr) // len(shelves)], "position": list(pos)})
    # bays on bottom wall
    trucks = []
    span = (w - 2) // nt
    for t in range(nt):
        cx = 1 + span * t + span // 2
        cells = [[cx - 1, h - 2], [cx, h - 2], [cx + 1, h - 2]]
        trucks.append({"id": t, "load_cells": cells})
    spawn = (w - 2, h - 2)  # walkable bottom-right spawn; collision exempt there
    return walls, items, trucks, products, spawn


def new_order(store, rng, products):
    lo, hi = STORES[store][5]
    return {"items_required": [rng.choice(products) for _ in range(rng.randint(lo, hi))], "items_delivered": []}


def run(botmod, store, seed, none_rub=False):
    rng = random.Random(seed)
    w, h, nb, nt, npr, _, away, rounds = STORES[store]
    walls, items, tdefs, products, spawn = build(store, rng)
    shelf = {tuple(i["position"]): i for i in items}
    item_by_id = {i["id"]: i for i in items}
    trucks = [dict(t, state="docked", order=new_order(store, rng, products), rounds_until_back=None if none_rub else 0) for t in tdefs]
    bots = [{"id": i, "position": list(spawn), "inventory": []} for i in range(nb)]
    score = 0
    just_closed = set()
    for k in ("STATIC_CACHE", "LAST_POS", "LAST_ACT", "STUCK_COUNT",
              "PREV_TARGET", "PREV_COMMIT", "TABU",
              "PREV2_POS", "BOUNCE_COUNT", "FORCE_DELIVERY"):
        getattr(botmod, k, {}).clear()
    botmod.STATS.update({"errors": 0, "not_ok": 0, "slowest": 0.0})
    slow = 0.0
    for rnd in range(rounds):
        just_closed.clear()
        state = {"type": "game_state", "round": rnd, "max_rounds": rounds,
                 "grid": {"width": w, "height": h, "walls": [list(c) for c in walls]},
                 "items": items, "trucks": trucks, "bots": bots, "score": score}
        import copy
        t0 = time.monotonic()
        acts = botmod.safe_actions(copy.deepcopy(state))
        slow = max(slow, time.monotonic() - t0)
        amap = {a["bot"]: a for a in acts}
        for b in bots:  # resolve in id order
            a = amap.get(b["id"], {"action": "wait"})
            act = a["action"]
            x, y = b["position"]
            if act in DIRS:
                dx, dy = DIRS[act]
                nx, ny = x + dx, y + dy
                occ = any(o is not b and tuple(o["position"]) == (nx, ny) for o in bots) and (nx, ny) != spawn
                if (nx, ny) not in walls and (nx, ny) not in shelf and not occ and 0 <= nx < w and 0 <= ny < h:
                    b["position"] = [nx, ny]
            elif act == "pick_up":
                it = item_by_id.get(a.get("item_id"))
                if it and len(b["inventory"]) < 3 and abs(it["position"][0] - x) + abs(it["position"][1] - y) == 1:
                    b["inventory"].append(it["type"])
            elif act == "load":
                for t in trucks:
                    if t["state"] == "docked" and [x, y] in t["load_cells"]:
                        o = t["order"]
                        need = list(o["items_required"])
                        for d in o["items_delivered"]:
                            need.remove(d)
                        for it in list(b["inventory"]):
                            if it in need:
                                need.remove(it)
                                b["inventory"].remove(it)
                                o["items_delivered"].append(it)
                                score += 1
                        if not need:
                            score += 5
                            t["state"] = "leaving"
                            # The public protocol keeps the just-filled order
                            # visible for the leaving state, not the new order.
                            just_closed.add(t["id"])
                            t["rounds_until_back"] = rng.randint(*away) + 2
        for t in trucks:
            if t["id"] in just_closed:
                continue
            if t["state"] == "leaving":
                t["state"] = "away"
                t["order"] = new_order(store, rng, products)
            if t["state"] != "docked":
                t["rounds_until_back"] -= 1
                if t["rounds_until_back"] <= 0:
                    t["state"] = "docked"
                    t["rounds_until_back"] = None if none_rub else 0
                elif t["rounds_until_back"] == 1:
                    t["state"] = "arriving"
                else:
                    t["state"] = "away"
    return score, slow, botmod.STATS["errors"]


if __name__ == "__main__":
    mod = importlib.import_module(sys.argv[1])
    store = sys.argv[2]
    seeds = int(sys.argv[3])
    none_rub = "--none-rub" in sys.argv
    res = [run(mod, store, s, none_rub) for s in range(seeds)]
    print(f"{sys.argv[1]} {store}: scores={[r[0] for r in res]} mean={sum(r[0] for r in res)/len(res):.1f} "
          f"slowest={max(r[1] for r in res):.3f}s errors={res[-1][2]}")

