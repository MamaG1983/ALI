"""MamaG Grocery Bot v21.

Stdout is JSON; logs go to stderr.

Design:
  * Static distance maps (BFS) cached per pickup cell and per truck.
  * Persistent task list per robot: planned picks are tied to a truck's order
    and survive between rounds, so plans do not thrash.
  * Global greedy assignment of open demand to free inventory slots by
    estimated time of arrival at the truck.
  * Movement by prioritized space-time A* over a reservation table that
    follows the engine's rule that robots move in ID order. A robot that gets
    boxed in is planned first on the next attempt.
  * In stores with 15 or more robots, robots serving the truck with the fewest
    items left go first in traffic, so the last item of an order is not held up.
"""

import heapq
import json
import sys
import time
import traceback
from collections import deque

CAP = 3
INF = 10 ** 6
MOVE_NAME = {(0, -1): "move_up", (0, 1): "move_down", (-1, 0): "move_left", (1, 0): "move_right"}

# Tunables (kept in one place so experiments can override them).
P = {
    "same_truck_bonus": 4.0,
    "mixed_truck_penalty": 6.0,
    "carried_bonus": 2.0,
    "oneway_pen": 2,
    "oneway_mode": 2,
    "oneway_min_bots": 15,
    "finish_bonus": 0.0,
    "urgent_sort": -1,
    "last_k": 2,
    "last_lead": 0,
    "active_bots": 99,
    "slack_w": 0.0,
    "aisle_spots": -1,
    "eta_scale": 1.2,
    "stall_rounds": 30,
    "evac_rounds": 14,
    "deliver_first_slack": 0,
    "stock_slots": 0,
    "stock_max": 2,
    "stock_w": 6,
    "stock_stop": 40,
    "park_mode": 1,
    "top_pen": 1,
    "mid_cell_pen": 2,
    "window": 20,
    "max_exp": 1500,
    "attempts": 3,
}

G = {}          # static per-game data
PICKS = {}      # bot id -> list of pick dicts
COMMIT = {}     # bot id -> carried items promised to a truck's order
DEST = {}       # bot id -> truck id the bot is currently delivering to
WAIT = {}       # bot id -> rounds since its last pick/load
LAST = {}
STALL = {}      # score/round bookkeeping for the gridlock breaker
STATS = {"errors": 0, "slowest": 0.0, "not_ok": 0}


def log(*args):
    print(*args, file=sys.stderr, flush=True)


def reset():
    G.clear()
    PICKS.clear()
    COMMIT.clear()
    STALL.clear()
    DEST.clear()
    WAIT.clear()


def bfs(sources, nbr, n):
    dist = [INF] * n
    q = deque()
    for s in sources:
        dist[s] = 0
        q.append(s)
    while q:
        c = q.popleft()
        d = dist[c] + 1
        for v in nbr[c]:
            if dist[v] > d:
                dist[v] = d
                q.append(v)
    return dist


def setup(state):
    w, h = state["grid"]["width"], state["grid"]["height"]
    n = w * h
    blocked = [False] * n
    for x, y in state["grid"]["walls"]:
        blocked[y * w + x] = True
    for it in state["items"]:
        x, y = it["position"]
        blocked[y * w + x] = True
    nbr = [[] for _ in range(n)]
    for y in range(h):
        for x in range(w):
            c = y * w + x
            if blocked[c]:
                continue
            for dx, dy in MOVE_NAME:
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and not blocked[ny * w + nx]:
                    nbr[c].append(ny * w + nx)
    full_rows = {y for y in range(1, h - 1) if all(not blocked[y * w + x] for x in range(1, w - 1))}
    shelves = {}     # item id -> (type, [spot cells])
    by_type = {}
    for it in state["items"]:
        x, y = it["position"]
        spots = []
        for dx, dy in MOVE_NAME:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not blocked[ny * w + nx]:
                spots.append(ny * w + nx)
        aisle = [sp for sp in spots if sp // w not in full_rows]
        if aisle and (P["aisle_spots"] == 1 or (P["aisle_spots"] < 0 and len(state["bots"]) >= 15)):
            spots = aisle
        if spots:
            shelves[it["id"]] = (it["type"], spots)
            by_type.setdefault(it["type"], []).append(it["id"])
    # (type, spot) -> item id, deduplicated so each spot is listed once per type
    type_spots = {}
    for typ, ids in by_type.items():
        seen = {}
        for sid in ids:
            for sp in shelves[sid][1]:
                seen.setdefault(sp, sid)
        type_spots[typ] = list(seen.items())
    type_time = {typ: bfs([sp for sp, _ in lst], nbr, n) for typ, lst in type_spots.items()}
    type_item = {typ: dict(lst) for typ, lst in type_spots.items()}
    truck_cells = {}
    truck_dist = {}
    for t in state["trucks"]:
        cells = [y * w + x for x, y in t["load_cells"]]
        truck_cells[t["id"]] = cells
        truck_dist[t["id"]] = bfs(cells, nbr, n)
    wrong = {}
    if P["oneway_pen"] > 0 and (P["oneway_min_bots"] <= len(state["bots"])):
        pen = P["oneway_pen"]
        frows = sorted(full_rows)
        for i, y in enumerate(frows if P["oneway_mode"] in (0, 2) else []):
            d = -1 if i % 2 == 0 else 1          # top row westward, next eastward, ...
            for x in range(1, w - 1):
                c, v = y * w + x, y * w + x - d
                if 0 <= x - d < w and not blocked[v]:
                    wrong[c * n + v] = pen       # moving against the row's direction
        probe = next(y for y in range(1, h - 1) if y not in full_rows)
        cols = [x for x in range(1, w - 1) if not blocked[probe * w + x]]
        groups = []
        for x in cols:
            if groups and groups[-1][-1] == x - 1:
                groups[-1].append(x)
            else:
                groups.append([x])
        single = 0
        coldir = {}
        for g in (groups if P["oneway_mode"] in (0, 1, 3) else []):
            if len(g) < 2 and P["oneway_mode"] == 3:
                continue
            if len(g) >= 2:
                coldir[g[0]] = -1                # left column up
                coldir[g[-1]] = 1                # right column down
            else:
                coldir[g[0]] = -1 if single % 2 == 0 else 1
                single += 1
        for x, d in coldir.items():
            for y in range(1, h - 1):
                c, v = y * w + x, (y - d) * w + x
                if 0 < y - d < h - 1 and not blocked[c] and not blocked[v]:
                    wrong[c * n + v] = pen
    G["wrong"] = wrong
    G["n"] = n
    cw = [1] * n
    top = min(c // w for cells in truck_cells.values() for c in cells) if truck_cells else 1
    for x in range(w):
        cw[top * w + x] = 1 + P["top_pen"]
    nav_truck = {}
    for tid, cells in truck_cells.items():
        mid = sorted(cells)[len(cells) // 2] if len(cells) == 3 else None
        nav_truck[tid] = dijkstra({c: (P["mid_cell_pen"] if c == mid else 0) for c in cells}, nbr, n, cw)
    spawn = {tuple(b["position"]) for b in state["bots"]} if state["round"] == 0 else set()
    spawn_cells = {y * w + x for x, y in spawn}
    rows = [y for y in range(1, h - 1) if all(not blocked[y * w + x] for x in range(1, w - 1))]
    prow = {0: rows[-1], 1: rows[1] if len(rows) > 3 else rows[-1], 2: rows[-2], 3: rows[0]}[P["park_mode"]]
    park_src = [prow * w + x for x in range(1, w - 1)]
    evac_src = [rows[-1] * w + x for x in range(1, w - 1)] + [rows[-2] * w + x for x in range(1, w - 1)]
    G.update(w=w, h=h, n=n, nbr=nbr, shelves=shelves, type_spots=type_spots,
             truck_cells=truck_cells, truck_dist=truck_dist, cell_dist={},
             load_cell_truck={c: tid for tid, cells in truck_cells.items() for c in cells},
             evac=dijkstra({c: 0 for c in evac_src}, nbr, n, cw), evac_set=set(evac_src),
             spawn=spawn_cells, cw=cw, type_time=type_time, type_item=type_item, type_nav={}, nav_cell={}, nav_truck=nav_truck,
             park=dijkstra({c: 0 for c in park_src}, nbr, n, cw), park_set=set(park_src), key=(w, h, len(state["bots"])))


def dijkstra(sources, nbr, n, cw):
    """Cost-to-go map: entering cell v costs cw[v]; sources is {cell: offset}."""
    dist = [INF] * n
    heap = []
    wrong = G.get("wrong")
    for c, off in sources.items():
        dist[c] = off
        heap.append((off, c))
    heapq.heapify(heap)
    while heap:
        d, c = heapq.heappop(heap)
        if d > dist[c]:
            continue
        base = d + cw[c]
        for u in nbr[c]:
            nd = base + wrong.get(u * n + c, 0) if wrong else base
            if dist[u] > nd:
                dist[u] = nd
                heapq.heappush(heap, (nd, u))
    return dist


def ndist(cell):
    d = G["nav_cell"].get(cell)
    if d is None:
        d = G["nav_cell"][cell] = dijkstra({cell: 0}, G["nbr"], G["n"], G["cw"])
    return d


def cdist(cell):
    d = G["cell_dist"].get(cell)
    if d is None:
        d = G["cell_dist"][cell] = bfs([cell], G["nbr"], G["n"])
    return d


def remaining(order):
    need = {}
    for it in order["items_required"]:
        need[it] = need.get(it, 0) + 1
    for it in order["items_delivered"]:
        need[it] = need.get(it, 0) - 1
    return {k: v for k, v in need.items() if v > 0}


def decide_actions(state):
    if not G or G.get("key") != (state["grid"]["width"], state["grid"]["height"], len(state["bots"])) or state["round"] == 0:
        reset()
        setup(state)
    w = G["w"]
    nbr = G["nbr"]
    truck_cells = G["truck_cells"]
    truck_dist = G["truck_dist"]
    type_spots = G["type_spots"]
    rounds_left = state["max_rounds"] - state["round"]

    bots = state["bots"]
    pos = {b["id"]: b["position"][1] * w + b["position"][0] for b in bots}
    inv = {b["id"]: b["inventory"] for b in bots}
    ids = [b["id"] for b in bots]

    # --- demand -----------------------------------------------------------
    trucks = {}
    for t in state["trucks"]:
        if t["order"] is None or t["state"] == "leaving" or t["order"].get("complete"):
            continue
        trucks[t["id"]] = t
    need = {tid: remaining(t["order"]) for tid, t in trucks.items()}
    real_need = {tid: dict(v) for tid, v in need.items()}
    rub = {tid: t["rounds_until_back"] for tid, t in trucks.items()}
    order_id = {tid: t["order"]["id"] for tid, t in trucks.items()}

    # --- keep still-valid commitments of carried items ---------------------
    free_items = {}                   # bot -> carried types not committed to an order
    for b in ids:
        avail = {}
        for it in inv[b]:
            avail[it] = avail.get(it, 0) + 1
        kept = []
        for e in COMMIT.get(b, []):
            tid, typ = e["truck"], e["type"]
            if avail.get(typ, 0) <= 0 or tid not in trucks or order_id[tid] != e["order"] or need[tid].get(typ, 0) <= 0:
                continue
            avail[typ] -= 1
            need[tid][typ] -= 1
            kept.append(e)
        COMMIT[b] = kept
        free_items[b] = avail

    # --- keep still-valid planned picks ------------------------------------
    old_spec = {}
    for b in ids:
        kept = []
        room = CAP - len(inv[b])
        for p in PICKS.get(b, []):
            tid = p["truck"]
            if tid is None:
                old_spec.setdefault(b, []).append(p)
                continue
            if len(kept) >= room or tid not in trucks or order_id[tid] != p["order"]:
                continue
            if need[tid].get(p["type"], 0) <= 0:
                continue
            need[tid][p["type"]] -= 1
            kept.append(p)
        PICKS[b] = kept

    # --- assign open demand: carried stock or a fresh pick, whichever is sooner
    outstanding = {tid: sum(v.values()) for tid, v in real_need.items()}
    left_open = dict(outstanding)
    units = {}
    for tid in trucks:
        for typ, cnt in need[tid].items():
            if cnt > 0:
                units[(tid, typ)] = cnt
    if units:
        tail = {}
        free = {}
        mine = {}
        for b in ids:
            c, tm = pos[b], 0
            for p in PICKS[b]:
                tm += cdist(p["spot"])[c] + 1
                c = p["spot"]
            tail[b] = (c, tm)
            free[b] = CAP - len(inv[b]) - len(PICKS[b]) if b < P["active_bots"] else 0
            mine[b] = {e["truck"] for e in COMMIT[b]} | {p["truck"] for p in PICKS[b]}
        cache = {}

        def option(b, tid, typ):
            c, tm = tail[b]
            td = truck_dist[tid]
            best = None
            if free_items[b].get(typ, 0) > 0:
                arrive = tm + td[c]
                if arrive < rounds_left:
                    best = (max(arrive * P["eta_scale"], rub[tid]) + P["slack_w"] * arrive - P["carried_bonus"], None, None)
            if free[b] > 0:
                bd = None
                dc = cdist(c)
                for spot, sid in type_spots[typ]:
                    d = dc[spot] + td[spot]
                    if bd is None or d < bd[0]:
                        bd = (d, spot, sid)
                if bd is not None and tm + bd[0] + 1 < rounds_left:
                    cost = max((tm + bd[0] + 1) * P["eta_scale"], rub[tid]) + P["slack_w"] * (tm + bd[0] + 1)
                    if best is None or cost < best[0]:
                        best = (cost, bd[1], bd[2])
            if best is None:
                return None
            cost = best[0] - P["finish_bonus"] * max(0, 3 - left_open[tid])
            if tid in mine[b]:
                cost -= P["same_truck_bonus"]
            elif mine[b]:
                cost += P["mixed_truck_penalty"]
            return (cost, best[1], best[2])

        while units:
            best = None
            for (tid, typ) in units:
                for b in ids:
                    k = (b, tid, typ)
                    o = cache.get(k, 0)
                    if o == 0:
                        o = cache[k] = option(b, tid, typ)
                    if o is not None and (best is None or o[0] < best[0]):
                        best = (o[0], b, tid, typ, o[1], o[2])
            if best is None:
                break
            _, b, tid, typ, spot, sid = best
            if units[(tid, typ)] == 1:
                del units[(tid, typ)]
            else:
                units[(tid, typ)] -= 1
            if spot is None:
                free_items[b][typ] -= 1
                COMMIT[b].append({"type": typ, "truck": tid, "order": order_id[tid]})
            else:
                PICKS[b].append({"type": typ, "truck": tid, "order": order_id[tid], "spot": spot, "item": sid})
                c, tm = tail[b]
                tail[b] = (spot, tm + cdist(spot)[c] + 1)
                free[b] -= 1
            mine[b].add(tid)
            for k in [k for k in cache if k[0] == b]:
                del cache[k]

    # --- speculative stock: idle slots fetch types the fleet is short of ----
    if P["stock_slots"] > 0 and rounds_left > P["stock_stop"]:
        stockc = {}
        for b in ids:
            for typ, cnt in free_items[b].items():
                if cnt > 0:
                    stockc[typ] = stockc.get(typ, 0) + cnt
        for b in ids:
            if PICKS[b] or COMMIT[b]:
                continue
            room = min(CAP, P["stock_slots"]) - len(inv[b])
            c = pos[b]
            have = set(inv[b])
            prev = list(old_spec.get(b, []))
            while room > 0:
                best = None
                if prev:
                    p = prev.pop(0)
                    if stockc.get(p["type"], 0) >= P["stock_max"] or p["type"] in have:
                        continue
                    best = (0, p["type"], p["spot"], p["item"])
                else:
                    dmap = cdist(c)
                    for typ, spots in type_spots.items():
                        sc = stockc.get(typ, 0)
                        if sc >= P["stock_max"] or typ in have:
                            continue
                        for spot, sid in spots:
                            cost = dmap[spot] + P["stock_w"] * sc
                            if best is None or cost < best[0]:
                                best = (cost, typ, spot, sid)
                if best is None:
                    break
                _, typ, spot, sid = best
                PICKS[b].append({"type": typ, "truck": None, "order": None, "spot": spot, "item": sid})
                stockc[typ] = stockc.get(typ, 0) + 1
                have.add(typ)
                c = spot
                room -= 1

    # --- gridlock breaker: no score for a while -> everyone clears out -------
    if state["score"] != STALL.get("score"):
        STALL["score"] = state["score"]
        STALL["since"] = state["round"]
    evac = False
    if len(ids) >= 3 and P["stall_rounds"] > 0:
        if state["round"] < STALL.get("until", -1):
            evac = True
            if state["round"] == STALL["until"] - 1:
                WAIT.clear()
        elif state["round"] - STALL.get("since", 0) >= P["stall_rounds"] * (1 if len(ids) >= 10 else 2):
            STALL["until"] = state["round"] + P["evac_rounds"]
            STALL["since"] = state["round"] + P["evac_rounds"]
            STALL["count"] = STALL.get("count", 0) + 1
            evac = True

    # --- per-bot goal ------------------------------------------------------
    actions = {}
    URG = {}
    urgent = P["urgent_sort"] == 1 or (P["urgent_sort"] < 0 and len(ids) >= 15)
    goal_map = {}
    tier = {}
    hold_for = {}
    goal_set = {}
    nav_truck = G["nav_truck"]
    cw = G["cw"]
    load_cell_truck = G["load_cell_truck"]
    type_time, type_item = G["type_time"], G["type_item"]
    for b in ids:
        c = pos[b]
        here = load_cell_truck.get(c)
        if here in trucks and rub[here] == 0 and any(real_need[here].get(it, 0) > 0 for it in inv[b]):
            actions[b] = {"bot": b, "action": "load"}
            for it in inv[b]:
                if real_need[here].get(it, 0) > 0:
                    real_need[here][it] -= 1
            continue
        if evac:
            goal_map[b] = G["evac"]
            goal_set[b] = G["evac_set"]
            tier[b] = 5
            hold_for[b] = 99
            WAIT[b] = 1000 - G["evac"][c]
            continue
        pick = min(PICKS[b], key=lambda q: type_time[q["type"]][c]) if PICKS[b] else None
        # A truck is ready for this bot once it holds everything it plans to bring there.
        pending = {p["truck"] for p in PICKS[b]}
        ready = {e["truck"] for e in COMMIT[b]} - pending
        dest = None
        if ready:
            dest = DEST.get(b)
            if dest not in ready:
                dest = min(ready, key=lambda t: (max(truck_dist[t][c], rub[t]), t))
        if pick is not None and dest is not None:
            dd = truck_dist[dest][c]
            if not (rub[dest] <= dd + 1 and dd <= type_time[pick["type"]][c] + P["deliver_first_slack"]):
                dest = None
        if dest is not None:
            DEST[b] = dest
            dd = truck_dist[dest][c]
            goal_map[b] = nav_truck[dest]
            goal_set[b] = truck_cells[dest]
            tier[b] = 3 if rub[dest] <= dd + 1 else 1
            hold_for[b] = max(1, rub[dest] - dd + 1)
            URG[b] = outstanding[dest]
            continue
        DEST.pop(b, None)
        if pick is not None:
            typ = pick["type"]
            if c in type_item[typ]:
                actions[b] = {"bot": b, "action": "pick_up", "item_id": type_item[typ][c]}
                PICKS[b].remove(pick)
                continue
            nav = G["type_nav"].get(typ)
            if nav is None:
                nav = G["type_nav"][typ] = dijkstra({sp: 0 for sp in type_item[typ]}, nbr, G["n"], cw)
            goal_map[b] = nav
            goal_set[b] = type_item[typ]
            tier[b] = 2 if pick["truck"] is not None else 1
            pt = pick["truck"]
            if urgent and pt is not None and pt in rub and rub[pt] <= P["last_lead"] and outstanding[pt] <= P["last_k"]:
                tier[b] = 3
                URG[b] = outstanding[pt]
            hold_for[b] = 1
            continue
        goal_map[b] = G["park"]
        goal_set[b] = G["park_set"]
        tier[b] = 0
        hold_for[b] = 99

    # --- movement ---------------------------------------------------------
    LAST["tier"] = tier
    for b in ids:
        WAIT[b] = 0 if b in actions else WAIT.get(b, 0) + 1
    movers = [b for b in ids if b not in actions]
    if urgent:
        movers.sort(key=lambda b: (-tier[b], URG.get(b, 99), -WAIT[b], b))
    else:
        movers.sort(key=lambda b: (-tier[b], -WAIT[b], b))
    moves = plan_moves(ids, pos, movers, list(actions), goal_map, goal_set, hold_for)
    for u in movers:
        start, c1 = pos[u], moves[u]
        if c1 == start:
            actions[u] = {"bot": u, "action": "wait"}
        else:
            actions[u] = {"bot": u, "action": MOVE_NAME[(c1 % w - start % w, c1 // w - start // w)]}
    return [actions[b] for b in ids]


def plan_moves(ids, pos, movers, fixed, goal_map, goal_set, hold_for):
    """Prioritized space-time A* over a reservation table.

    res[t][cell] = bot standing there at time t. The engine moves robots in ID
    order, so a robot may enter a cell another robot leaves in the same round
    only if that robot has a lower ID; ok() encodes this.

    When a path runs through the cell of a robot that has no plan yet, that
    robot is planned next and has to get out of the way. If it cannot, it is
    pinned in place for the whole window and the pusher plans again around it.
    """
    nbr, cw, spawn = G["nbr"], G["cw"], G["spawn"]
    wrong, n_cells = G.get("wrong"), G["n"]
    W = P["window"]
    max_exp = P["max_exp"]
    heappush, heappop = heapq.heappush, heapq.heappop
    res = [dict() for _ in range(W + 3)]
    for b in ids:
        if pos[b] not in spawn:
            res[0][pos[b]] = b
    for b in fixed:
        if pos[b] not in spawn:
            res[1][pos[b]] = b
    planned = set(fixed)
    held = {}        # bot -> [(t, cell)] reservations it owns
    moves = {}

    def ok(u, c, v, nt):
        if v in spawn:
            return True
        r = res[nt].get(v)
        if r is not None and r != u:
            return False
        r = res[nt + 1].get(v)
        if r is not None and r < u:
            return False
        if v != c:
            r = res[nt - 1].get(v)
            if r is not None and r > u:
                return False
        return True

    def astar(u):
        start = pos[u]
        hm = goal_map[u]
        gs = goal_set[u]
        hold = hold_for[u]
        came = {}
        closed = set()
        heap = [(hm[start], 0, start, 0)]
        best = (hm[start], 0, start)
        found = None
        n_exp = 0
        while heap:
            f, negt, c, g = heappop(heap)
            t = -negt
            key = c * 64 + t
            if key in closed:
                continue
            closed.add(key)
            n_exp += 1
            h = f - g
            if c in gs:
                good = True
                for tau in range(t + 1, min(t + hold, W) + 1):
                    if not ok(u, c, c, tau):
                        good = False
                        break
                if good:
                    found = (c, t)
                    break
            if t > best[1] or (t == best[1] and h < best[0]):
                best = (h, t, c)
            if t >= W:
                best = (h, t, c)
                break
            if n_exp > max_exp:
                break
            nt = t + 1
            for v in nbr[c]:
                k2 = v * 64 + nt
                if k2 in closed or not ok(u, c, v, nt):
                    continue
                g2 = g + cw[v] + (wrong.get(c * n_cells + v, 0) if wrong else 0)
                if g2 < came.get(k2, (INF,))[0]:
                    came[k2] = (g2, key)
                    heappush(heap, (g2 + hm[v], -nt, v, g2))
            k2 = c * 64 + nt
            if k2 not in closed and ok(u, c, c, nt):
                g2 = g + 1
                if g2 < came.get(k2, (INF,))[0]:
                    came[k2] = (g2, key)
                    heappush(heap, (g2 + hm[c], -nt, c, g2))
        gc, gt = found if found is not None else (best[2], best[1])
        path = [gc]
        key = gc * 64 + gt
        while key in came and key % 64 > 0:
            key = came[key][1]
            path.append(key // 64)
        path.reverse()
        if path[0] != start:
            path = [start]
        return path, (hold if found is not None else 1)

    def reserve(u, path, hold_n):
        mine = held[u] = []
        for t in range(1, len(path)):
            c = path[t]
            if c not in spawn:
                res[t][c] = u
                mine.append((t, c))
        last = path[-1]
        if last not in spawn:
            for tau in range(len(path), min(len(path) - 1 + hold_n, W + 1) + 1):
                if res[tau].get(last) is None:
                    res[tau][last] = u
                    mine.append((tau, last))

    def release(u):
        for t, c in held.pop(u, ()):
            if res[t].get(c) == u:
                del res[t][c]

    def pin(u):
        release(u)
        planned.add(u)
        moves[u] = pos[u]
        reserve(u, [pos[u]], W + 2)

    def plan(u):
        start = pos[u]
        for _ in range(P["attempts"]):
            path, hold_n = astar(u)
            if len(path) == 1 and start not in spawn and not ok(u, start, start, 1):
                break                                   # boxed in
            reserve(u, path, hold_n)
            planned.add(u)
            moves[u] = path[1] if len(path) > 1 else start
            blocker = None
            for t in range(1, len(path)):
                v = res[0].get(path[t])
                if v is not None and v != u and v not in planned:
                    if not plan(v):
                        blocker = v
                        break
            if blocker is None:
                return True
            release(u)
            planned.discard(u)
        pin(u)
        return False

    for u in movers:
        if u not in planned:
            plan(u)
    return moves


def decide(state):
    started = time.monotonic()
    if state.get("action_status", "ok") != "ok":
        STATS["not_ok"] += 1
    try:
        actions = decide_actions(state)
    except Exception:
        STATS["errors"] += 1
        log(traceback.format_exc())
        actions = [{"bot": b["id"], "action": "wait"} for b in state.get("bots", [])]
    STATS["slowest"] = max(STATS["slowest"], time.monotonic() - started)
    return actions


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            log("invalid JSON from CLI:", line[:200])
            continue
        kind = message.get("type")
        if kind == "hello":
            reset()
            print(json.dumps({"type": "ready", "protocol_version": 1}), flush=True)
        elif kind == "game_state":
            print(json.dumps({"round": message["round"], "actions": decide(message)}), flush=True)
        elif kind in ("game_over", "game_end"):
            log(f"end: {json.dumps(message)} | errors={STATS['errors']} not_ok={STATS['not_ok']} slowest={STATS['slowest']:.3f}s")
            break


if __name__ == "__main__":
    main()
