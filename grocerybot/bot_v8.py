"""MamaG Grocery Bot v8.

Stdout is JSON; logs go to stderr.

Design:
  * Static distance maps (BFS) cached per pickup cell and per truck.
  * Persistent task list per robot: planned picks are tied to a truck's order
    and survive between rounds, so plans do not thrash.
  * Global greedy assignment of open demand to free inventory slots by
    estimated time of arrival at the truck.
  * Movement by PIBT (priority inheritance with backtracking): one step per
    round, higher-priority robots push lower-priority ones out of the way, so
    single-lane aisles cannot deadlock.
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
    "sticky_dest_bonus": 4.0,
    "away_penalty": 0.0,
    "park": 1,
    "stock_slots": 0,
    "stock_max": 2,
    "stock_w": 6,
    "stock_stop": 40,
    "park_mode": 1,
    "top_pen": 1,
    "mid_cell_pen": 2,
    "window": 20,
    "max_exp": 1500,
    "wait_cost": 0,
    "attempts": 3,
    "boost_rounds": 3,
}

G = {}          # static per-game data
PICKS = {}      # bot id -> list of pick dicts
DEST = {}       # bot id -> truck id the bot is currently delivering to
WAIT = {}       # bot id -> rounds since its last pick/load
BOOST = {}      # bot id -> rounds of top planning priority after being boxed in
LAST = {}
STATS = {"errors": 0, "slowest": 0.0, "not_ok": 0}


def log(*args):
    print(*args, file=sys.stderr, flush=True)


def reset():
    G.clear()
    PICKS.clear()
    DEST.clear()
    WAIT.clear()
    BOOST.clear()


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
    shelves = {}     # item id -> (type, [spot cells])
    by_type = {}
    for it in state["items"]:
        x, y = it["position"]
        spots = []
        for dx, dy in MOVE_NAME:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not blocked[ny * w + nx]:
                spots.append(ny * w + nx)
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
    truck_cells = {}
    truck_dist = {}
    for t in state["trucks"]:
        cells = [y * w + x for x, y in t["load_cells"]]
        truck_cells[t["id"]] = cells
        truck_dist[t["id"]] = bfs(cells, nbr, n)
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
    G.update(w=w, h=h, n=n, nbr=nbr, shelves=shelves, type_spots=type_spots,
             truck_cells=truck_cells, truck_dist=truck_dist, cell_dist={},
             spawn=spawn_cells, cw=cw, nav_cell={}, nav_truck=nav_truck,
             park=dijkstra({c: 0 for c in park_src}, nbr, n, cw), park_set=set(park_src), key=(w, h, len(state["bots"])))


def dijkstra(sources, nbr, n, cw):
    """Cost-to-go map: entering cell v costs cw[v]; sources is {cell: offset}."""
    dist = [INF] * n
    heap = []
    for c, off in sources.items():
        dist[c] = off
        heap.append((off, c))
    heapq.heapify(heap)
    while heap:
        d, c = heapq.heappop(heap)
        if d > dist[c]:
            continue
        nd = d + cw[c]
        for u in nbr[c]:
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

    # --- carried items -> trucks -------------------------------------------
    cands = []
    for b in ids:
        for idx, item in enumerate(inv[b]):
            for tid in trucks:
                if need[tid].get(item, 0) > 0:
                    eta = max(truck_dist[tid][pos[b]], rub[tid])
                    if DEST.get(b) == tid:
                        eta -= P["sticky_dest_bonus"]
                    cands.append((eta, b, idx, tid, item))
    cands.sort()
    carry = {b: [] for b in ids}      # bot -> list of truck ids it carries items for
    used = set()
    for eta, b, idx, tid, item in cands:
        if (b, idx) in used or need[tid].get(item, 0) <= 0:
            continue
        used.add((b, idx))
        need[tid][item] -= 1
        carry[b].append(tid)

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

    # --- assign open demand to free slots ----------------------------------
    units = [(tid, typ) for tid in trucks for typ, cnt in need[tid].items() for _ in range(cnt)]
    if units:
        tail = {}
        for b in ids:
            c, tm = pos[b], 0
            for p in PICKS[b]:
                tm += cdist(p["spot"])[c] + 1
                c = p["spot"]
            tail[b] = (c, tm)
        free = {b: CAP - len(inv[b]) - len(PICKS[b]) for b in ids}
        while units:
            best = None
            seen_units = set()
            for ui, (tid, typ) in enumerate(units):
                if (tid, typ) in seen_units:
                    continue
                seen_units.add((tid, typ))
                td = truck_dist[tid]
                for b in ids:
                    if free[b] <= 0:
                        continue
                    c, tm = tail[b]
                    bd = None
                    for spot, sid in type_spots[typ]:
                        d = cdist(spot)[c] + td[spot]
                        if bd is None or d < bd[0]:
                            bd = (d, spot, sid)
                    if bd is None:
                        continue
                    arrive = tm + bd[0] + 1
                    if arrive >= rounds_left:
                        continue
                    cost = max(arrive, rub[tid])
                    if rub[tid] > 0:
                        cost += P["away_penalty"]
                    mine = set(carry[b]) | {p["truck"] for p in PICKS[b]}
                    if tid in mine:
                        cost -= P["same_truck_bonus"]
                    elif mine:
                        cost += P["mixed_truck_penalty"]
                    if best is None or cost < best[0]:
                        best = (cost, ui, b, bd[1], bd[2])
            if best is None:
                break
            _, ui, b, spot, sid = best
            tid, typ = units.pop(ui)
            PICKS[b].append({"type": typ, "truck": tid, "order": order_id[tid], "spot": spot, "item": sid})
            c, tm = tail[b]
            tail[b] = (spot, tm + cdist(spot)[c] + 1)
            free[b] -= 1

    # --- speculative stock: idle slots fetch types the fleet is short of ----
    if P["stock_slots"] > 0 and rounds_left > P["stock_stop"]:
        stockc = {}
        for b in ids:
            n_committed = len(carry[b])
            # carried items not matched to any open demand count as stock
            if len(inv[b]) > n_committed:
                left = list(inv[b])
                for idx, item in enumerate(inv[b]):
                    if (b, idx) in used:
                        left.remove(item)
                for item in left:
                    stockc[item] = stockc.get(item, 0) + 1
        cand_bots = [b for b in ids if not PICKS[b] and not carry[b]]
        for b in cand_bots:
            room = min(CAP - len(inv[b]), P["stock_slots"] - len(inv[b]))
            c = pos[b]
            mine = set(inv[b])
            prev = [p for p in old_spec.get(b, [])]
            while room > 0:
                best = None
                if prev:
                    p = prev.pop(0)
                    if stockc.get(p["type"], 0) < P["stock_max"] and p["type"] not in mine:
                        best = (0, p["type"], p["spot"], p["item"])
                    else:
                        continue
                else:
                    for typ, spots in type_spots.items():
                        sc = stockc.get(typ, 0)
                        if sc >= P["stock_max"] or typ in mine:
                            continue
                        dmap = cdist(c)
                        for spot, sid in spots:
                            cost = dmap[spot] + P["stock_w"] * sc
                            if best is None or cost < best[0]:
                                best = (cost, typ, spot, sid)
                if best is None:
                    break
                _, typ, spot, sid = best
                PICKS[b].append({"type": typ, "truck": None, "order": None, "spot": spot, "item": sid})
                stockc[typ] = stockc.get(typ, 0) + 1
                mine.add(typ)
                c = spot
                room -= 1

    # --- per-bot goal ------------------------------------------------------
    actions = {}
    goal_map = {}
    tier = {}
    hold_for = {}
    goal_set = {}
    nav_truck = G["nav_truck"]
    cw = G["cw"]
    load_cell_truck = {}
    for tid, cells in truck_cells.items():
        for c in cells:
            load_cell_truck[c] = tid
    for b in ids:
        c = pos[b]
        here = load_cell_truck.get(c)
        if here in trucks and rub[here] == 0 and any(real_need[here].get(it, 0) > 0 for it in inv[b]):
            actions[b] = {"bot": b, "action": "load"}
            for it in inv[b]:
                if real_need[here].get(it, 0) > 0:
                    real_need[here][it] -= 1
            continue
        if PICKS[b]:
            p = min(PICKS[b], key=lambda q: cdist(q["spot"])[c])
            if p["spot"] == c:
                actions[b] = {"bot": b, "action": "pick_up", "item_id": p["item"]}
                PICKS[b].remove(p)
                continue
            goal_map[b] = ndist(p["spot"])
            goal_set[b] = (p["spot"],)
            tier[b] = 2 if p["truck"] is not None else 1
            hold_for[b] = 1
            continue
        if carry[b]:
            cur = DEST.get(b)
            if cur not in carry[b]:
                cur = min(set(carry[b]), key=lambda t: max(truck_dist[t][c], rub[t]))
                DEST[b] = cur
            goal_map[b] = nav_truck[cur]
            goal_set[b] = truck_cells[cur]
            tier[b] = 3 if rub[cur] <= truck_dist[cur][c] + 1 else 1
            hold_for[b] = max(1, rub[cur] - truck_dist[cur][c] + 1)
            continue
        DEST.pop(b, None)
        goal_map[b] = G["park"]
        goal_set[b] = G["park_set"]
        tier[b] = 0
        hold_for[b] = 99

    # --- movement: prioritized space-time A* with reservations -------------
    LAST["tier"] = tier
    LAST["goal_map"] = goal_map
    spawn = G["spawn"]
    W = P["window"]
    for b in ids:
        WAIT[b] = 0 if b in actions else WAIT.get(b, 0) + 1
        if BOOST.get(b, 0) > 0:
            BOOST[b] -= 1
    movers = [b for b in ids if b not in actions]
    fixed = list(actions)
    heappush, heappop = heapq.heappush, heapq.heappop
    res = None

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

    for attempt in range(P["attempts"]):
      movers.sort(key=lambda b: (-(BOOST.get(b, 0) > 0), -tier[b], -WAIT[b], b))
      res = [dict() for _ in range(W + 3)]
      for b in ids:
          if pos[b] not in spawn:
              res[0][pos[b]] = b
      for b in fixed:
          if pos[b] not in spawn:
              res[1][pos[b]] = b
      boxed = []
      moves = {}
      for u in movers:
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
              if n_exp > P["max_exp"]:
                  break
              nt = t + 1
              for v in nbr[c]:
                  k2 = v * 64 + nt
                  if k2 in closed or not ok(u, c, v, nt):
                      continue
                  g2 = g + cw[v]
                  if g2 < came.get(k2, (INF,))[0]:
                      came[k2] = (g2, key)
                      heappush(heap, (g2 + hm[v], -nt, v, g2))
              k2 = c * 64 + nt
              if k2 not in closed and ok(u, c, c, nt):
                  g2 = g + 1
                  if g2 < came.get(k2, (INF,))[0]:
                      came[k2] = (g2, key)
                      heappush(heap, (g2 + hm[c], -nt, c, g2))
          if found is None:
              gc, gt = best[2], best[1]
              hold_n = 0
          else:
              gc, gt = found
              hold_n = hold
          path = [gc]
          key = gc * 64 + gt
          while key in came and key % 64 > 0:
              key = came[key][1]
              path.append(key // 64)
          path.reverse()
          if path[0] != start:
              path = [start]
          for t, c in enumerate(path):
              if t and c not in spawn:
                  res[t][c] = u
          last = path[-1]
          if last not in spawn:
              for tau in range(len(path), min(len(path) - 1 + max(hold_n, 1), W + 1) + 1):
                  if res[tau].get(last) is None:
                      res[tau][last] = u
          moves[u] = path[1] if len(path) > 1 else start
          if len(path) == 1 and found is None and start not in spawn and not ok(u, start, start, 1) and BOOST.get(u, 0) <= 0:
              boxed.append(u)
      if not boxed or attempt == P["attempts"] - 1:
          break
      for u in boxed:
          BOOST[u] = P["boost_rounds"]
    for u in movers:
        start, c1 = pos[u], moves[u]
        if c1 == start:
            actions[u] = {"bot": u, "action": "wait"}
        else:
            actions[u] = {"bot": u, "action": MOVE_NAME[(c1 % w - start % w, c1 // w - start // w)]}
    return [actions[b] for b in ids]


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
