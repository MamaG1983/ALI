"""MamaG Grocery Bot v4.2 candidate.
Stdout is JSON; logs go to stderr.

v4.0: multi-bot coordination rewrite.
  - Static, cached distance maps (one per truck bay and one per item type) instead
    of a per-bot BFS that treated every other bot as a wall.
  - Global greedy task assignment: carried items are committed to trucks first,
    then remaining demand is handed out to free inventory slots by estimated
    delivery time. Last round's choices are sticky, so plans do not thrash.
  - Lane discipline: walking through another truck's bay area costs extra, so
    bots use the corridor and only drop down at their own bay.
  - One-step collision resolution with head-on yielding, a short tabu after
    giving way, bay-clearing priority and a random jam-breaker. Idle bots park
    away from the bays.
v3.1: rounds_until_back is read None-safe (null for a docked truck crashed v3).
"""

import heapq
import json
import sys
import time
import traceback
from collections import deque

INVENTORY_CAPACITY = 3
MOVES = {(0, -1): "move_up", (0, 1): "move_down", (-1, 0): "move_left", (1, 0): "move_right"}

STATS = {"not_ok": 0, "errors": 0, "slowest": 0.0}
STATIC_CACHE: dict = {}
LAST_POS: dict[int, tuple[int, int]] = {}
LAST_ACT: dict[int, str] = {}
STUCK_COUNT: dict[int, int] = {}
PREV_TARGET: dict[int, tuple] = {}  # bot -> (truck_id, item_type) it was heading for last round
PREV_COMMIT: dict[int, dict] = {}   # bot -> {item_type: truck_id} it was delivering to last round
RIGHT_OF_WAY: dict[int, int] = {}   # bot -> round it was given right of way after a long wait
TABU: dict[int, tuple[tuple[int, int], int]] = {}


def log(*args) -> None:
    print(*args, file=sys.stderr, flush=True)


def needed_items(order: dict) -> dict[str, int]:
    needed: dict[str, int] = {}
    for item in order["items_required"]:
        needed[item] = needed.get(item, 0) + 1
    for item in order["items_delivered"]:
        needed[item] = needed.get(item, 0) - 1
    return {k: v for k, v in needed.items() if v > 0}


def neighbours(cell, width, height):
    x, y = cell
    return [
        (x + dx, y + dy)
        for dx, dy in MOVES
        if 0 <= x + dx < width and 0 <= y + dy < height
    ]


def bfs_all(starts, blocked, width, height):
    dist = {}
    came_from = {}
    queue = deque()
    for s in starts:
        if s not in blocked:
            dist[s] = 0
            came_from[s] = None
            queue.append(s)
    while queue:
        cell = queue.popleft()
        d = dist[cell]
        x, y = cell
        for dx, dy in MOVES:
            nxt = (x + dx, y + dy)
            if nxt in dist or nxt in blocked:
                continue
            if not (0 <= nxt[0] < width and 0 <= nxt[1] < height):
                continue
            dist[nxt] = d + 1
            came_from[nxt] = cell
            queue.append(nxt)
    return dist, came_from


class DistanceMap(dict):
    """Reverse distances plus the entry tolls needed to follow their routes."""

    def __init__(self, extra, oneway=None):
        super().__init__()
        self.extra = extra
        self.oneway = oneway or {}


def wrong_way(oneway, src, dst):
    """True if stepping src -> dst goes against a one-way aisle."""
    dy = dst[1] - src[1]
    return dy != 0 and (oneway.get(src, dy) != dy or oneway.get(dst, dy) != dy)


def route_cost(dmap, cell, src=None):
    """Cost of entering cell (from src, if given), then continuing to the goal."""
    cost = dmap.get(cell, INF) + getattr(dmap, "extra", {}).get(cell, 0) + 1
    if src is not None and wrong_way(getattr(dmap, "oneway", {}), src, cell):
        cost += ONEWAY_COST
    return cost


def find_one_way_aisles(blocked, load_cells, width, height):
    """Direction (dy) for every cell of a vertical aisle that is one cell wide.

    Two bots cannot pass in such an aisle, so each gets a fixed direction: up
    (towards the bays) when it ends at a loading cell, down otherwise.
    """
    load_columns = {x for x, _ in load_cells}
    load_rows = [y for _, y in load_cells]
    towards_bays = -1 if not load_rows or min(load_rows) < height / 2 else 1
    oneway = {}
    for x in range(width):
        y = 0
        while y < height:
            if (x, y) in blocked or (x - 1, y) not in blocked or (x + 1, y) not in blocked:
                y += 1
                continue
            start = y
            while y < height and (x, y) not in blocked and (x - 1, y) in blocked and (x + 1, y) in blocked:
                y += 1
            if y - start >= 2:
                dy = towards_bays if x in load_columns else -towards_bays
                for yy in range(start, y):
                    oneway[(x, yy)] = dy
    return oneway


def dijkstra(starts, blocked, width, height, extra, oneway=None):
    """Distance map from a goal set where entering cell c costs 1 + extra.get(c, 0).

    Steps against a one-way aisle cost ONEWAY_COST extra.
    """
    oneway = oneway or {}
    dist = DistanceMap(extra, oneway)
    heap = []
    for s in starts:
        if s not in blocked:
            dist[s] = 0
            heap.append((0, s))
    heapq.heapify(heap)
    while heap:
        d, cell = heapq.heappop(heap)
        if d > dist[cell]:
            continue
        step = 1 + extra.get(cell, 0)  # cost of moving from a neighbour into `cell`
        x, y = cell
        for dx, dy in MOVES:
            nxt = (x + dx, y + dy)
            if nxt in blocked or not (0 <= nxt[0] < width and 0 <= nxt[1] < height):
                continue
            nd = d + step
            if oneway and wrong_way(oneway, nxt, cell):
                nd += ONEWAY_COST
            if nd < dist.get(nxt, INF):
                dist[nxt] = nd
                heapq.heappush(heap, (nd, nxt))
    return dist


def step_toward(bot_id, path):
    if not path or len(path) < 2:
        return {"bot": bot_id, "action": "wait"}
    (x, y), (nx, ny) = path[0], path[1]
    return {"bot": bot_id, "action": MOVES[(nx - x, ny - y)]}


def get_static_data(state):
    w, h = state["grid"]["width"], state["grid"]["height"]
    use_oneway = ONEWAY_COST > 0 and len(state["bots"]) >= ONEWAY_MIN_BOTS
    key = (w, h, use_oneway, frozenset(map(tuple, state["grid"]["walls"])),
           tuple((i["id"], i["type"], tuple(i["position"])) for i in state["items"]),
           tuple((t["id"], tuple(map(tuple, t["load_cells"]))) for t in state["trucks"]))
    if STATIC_CACHE.get("key") == key:
        return STATIC_CACHE
    blocked = {(x, y) for x, y in state["grid"]["walls"]}
    blocked |= {tuple(item["position"]) for item in state["items"]}
    truck_cells = {t["id"]: {tuple(c) for c in t["load_cells"]} for t in state["trucks"]}
    all_load = set().union(*truck_cells.values()) if truck_cells else set()
    any_truck_dist = bfs_all(all_load, blocked, w, h)[0] if all_load else {}
    # Lane discipline: walking through the bay area is expensive unless it is the
    # approach to your own bay, so bots use the corridor and drop straight down.
    oneway = find_one_way_aisles(blocked, all_load, w, h) if use_oneway else {}
    bay_zone = {c for c, d in any_truck_dist.items() if d <= BAY_ZONE}
    truck_dist = {}
    for tid, cells in truck_cells.items():
        own = bfs_all(cells, blocked, w, h)[0]
        extra = {c: BAY_COST for c in bay_zone if own.get(c, INF) > 1}
        truck_dist[tid] = dijkstra(cells, blocked, w, h, extra, oneway)
    zone_extra = {c: BAY_COST for c in bay_zone}
    # spot -> {type: item_id} for every free cell next to a shelf item
    spot_items: dict = {}
    type_spots: dict = {}
    for item in state["items"]:
        pos = tuple(item["position"])
        for n in neighbours(pos, w, h):
            if n in blocked:
                continue
            spot_items.setdefault(n, {}).setdefault(item["type"], item["id"])
            type_spots.setdefault(item["type"], set()).add(n)
    type_dist = {t: dijkstra(spots, blocked, w, h, zone_extra, oneway) for t, spots in type_spots.items()}
    # Idle bots park away from the bays so carriers can get through.
    park = {c for c, d in any_truck_dist.items() if d >= PARK_DIST} if any_truck_dist else set()
    park_dist = dijkstra(park, blocked, w, h, zone_extra, oneway) if park else {}
    STATIC_CACHE.clear()
    STATIC_CACHE.update({"key": key, "blocked": blocked, "truck_cells": truck_cells,
                         "truck_dist": truck_dist, "any_truck_dist": any_truck_dist,
                         "all_load": all_load, "spot_items": spot_items, "type_dist": type_dist,
                         "park_dist": park_dist, "oneway": oneway})
    return STATIC_CACHE


INF = 10 ** 6
BAY_ZONE = 1          # cells this close to any loading cell form the bay area
BAY_COST = 3          # extra path cost for stepping through someone else's bay area
PARK_DIST = 4         # idle bots stay at least this far from every loading bay
WAIT_DIST = 4         # bots holding items for a truck that is away wait this far out
STICKY_BONUS = 6     # keep last round's first target unless something is clearly better
COMING_PENALTY = 12   # pre-fetching for a truck that is not docked is worth less
CARRY_PENALTY = 2     # per carried item that is already deliverable to a docked truck
ONEWAY_COST = 3       # extra path cost per step against a one-way aisle (0 = off)
ONEWAY_MIN_BOTS = 12  # one-way aisles only pay off in crowded stores
RIGHT_OF_WAY_AFTER = 4  # blocked rounds before a bot gets right of way
PLAN_WINDOW = 12      # rounds each bot plans ahead when resolving traffic
PLAN_NODE_LIMIT = 1500  # search budget per bot per round
PLAN_REPAIRS = 4      # extra planning passes when a bot is left without a legal plan


def nearest_spot(start, dmap):
    """Walk downhill on a distance map from start to the nearest goal cell."""
    cur = start
    d = dmap.get(cur)
    if d is None:
        return None
    while d > 0:
        x, y = cur
        n = min(((x + dx, y + dy) for dx, dy in MOVES), key=lambda c, cur=cur: route_cost(dmap, c, cur))
        nd = dmap.get(n, INF)
        if nd >= d:
            return None
        cur, d = n, nd
    return cur


def plan_path(bid, start, dmap, stop, res, blocked, width, height, spawn, oneway):
    """Time-expanded A* for one bot over the next PLAN_WINDOW rounds.

    `res` maps (cell, t) to the bot that holds that cell at time t. Actions are
    applied in bot-id order, so a bot may enter a cell another bot is leaving
    only if that bot has a lower id. With dmap=None the bot just wants to stay
    put and only moves to get out of other bots' reserved routes.
    Returns the list of cells for t = 0, 1, ... or None if there is no legal plan.
    """
    extra = getattr(dmap, "extra", {}) if dmap is not None else {}

    def legal(cell, t):
        """May this bot be standing on `cell` at time t (t >= 1)?"""
        if cell == spawn:
            return True
        holder = res.get((cell, t))
        if holder is not None and holder != bid:
            return False
        # A lower-id bot that enters this cell next round moves before we leave.
        nxt = res.get((cell, t + 1))
        return nxt is None or nxt >= bid

    def h(cell):
        return dmap.get(cell, INF) if dmap is not None else 0

    def done(cell):
        return dmap is not None and dmap.get(cell, INF) <= stop

    if dmap is not None and done(start) and legal(start, 1):
        return [start]
    counter = 0
    heap = [(h(start), 0, 0, start, 0)]
    best = {(start, 0): 0}
    parent = {}
    goal = None
    expansions = 0
    while heap:
        f, _, g, cell, t = heapq.heappop(heap)
        if g > best.get((cell, t), INF):
            continue
        if t == PLAN_WINDOW or (t > 0 and done(cell)):
            goal = (cell, t)
            break
        expansions += 1
        if expansions > PLAN_NODE_LIMIT:
            break
        x, y = cell
        for nx, ny in ((x, y), (x, y - 1), (x, y + 1), (x - 1, y), (x + 1, y)):
            n = (nx, ny)
            if n in blocked or not (0 <= nx < width and 0 <= ny < height):
                continue
            if not legal(n, t + 1):
                continue
            if n == cell:
                step = 1 if dmap is not None else 0
            else:
                if n != spawn:
                    occ = res.get((n, t))
                    if occ is not None and occ > bid:
                        continue  # that bot has not moved out yet when we move
                step = 1 + extra.get(n, 0)
                if oneway and wrong_way(oneway, cell, n):
                    step += ONEWAY_COST
            ng = g + step
            key = (n, t + 1)
            if ng < best.get(key, INF):
                best[key] = ng
                parent[key] = (cell, t)
                counter += 1
                heapq.heappush(heap, (ng + h(n), counter, ng, n, t + 1))
    if goal is None:
        return None
    path = [goal[0]]
    node = goal
    while node in parent:
        node = parent[node]
        path.append(node[0])
    return path[::-1]


def decide_actions(state):
    width, height = state["grid"]["width"], state["grid"]["height"]
    static = get_static_data(state)
    blocked = static["blocked"]
    truck_cells = static["truck_cells"]
    truck_dist = static["truck_dist"]
    any_truck_dist = static["any_truck_dist"]
    all_load = static["all_load"]
    spot_items = static["spot_items"]
    oneway = static["oneway"]
    type_dist = static["type_dist"]
    rnd = state.get("round", 0)
    rounds_left = state.get("max_rounds", INF) - rnd
    if rnd == 0:
        LAST_POS.clear()
        LAST_ACT.clear()
        STUCK_COUNT.clear()
        PREV_TARGET.clear()
        PREV_COMMIT.clear()
        RIGHT_OF_WAY.clear()
        TABU.clear()

    bots = state["bots"]
    position = {b["id"]: tuple(b["position"]) for b in bots}
    # STUCK_COUNT = rounds a bot has wanted to move but could not (blocked wait or
    # failed move) since it last picked up or loaded. Long waiters get right of way
    # and keep it until they act, so priorities do not flip from round to round.
    for b in bots:
        bid = b["id"]
        if LAST_ACT.get(bid, "").startswith("move_") and LAST_POS.get(bid) == position[bid]:
            STUCK_COUNT[bid] = STUCK_COUNT.get(bid, 0) + 1
        if STUCK_COUNT.get(bid, 0) >= RIGHT_OF_WAY_AFTER:
            RIGHT_OF_WAY.setdefault(bid, rnd)

    trucks = [t for t in state["trucks"] if t.get("order") and not t["order"].get("complete", False)]
    docked = {t["id"]: t for t in trucks if t["state"] == "docked"}
    coming = {t["id"]: t for t in trucks if t["state"] != "docked"}
    eta = {tid: (t.get("rounds_until_back") or 0) for tid, t in coming.items()}
    need = {t["id"]: needed_items(t["order"]) for t in trucks}
    remaining = {tid: dict(v) for tid, v in need.items()}

    # 1. Commit what bots already carry. Bots closest to a docked truck claim first.
    # Last round's choice is kept while that truck still wants the item, so two
    # carriers of the same type do not swap trucks every round.
    commit = {b["id"]: {} for b in bots}
    commit_type = {b["id"]: {} for b in bots}
    order = sorted(bots, key=lambda b: min((truck_dist[t].get(position[b["id"]], INF) for t in docked), default=INF))
    for b in order:
        bid, pos = b["id"], position[b["id"]]
        prev = PREV_COMMIT.get(bid, {})
        for it in b["inventory"]:
            opts = [t for t in docked if remaining[t].get(it, 0) > 0]
            if prev.get(it) in opts:
                opts = [prev[it]]
            if opts:
                tid = min(opts, key=lambda t: truck_dist[t].get(pos, INF))
            else:
                opts = [t for t in coming if remaining[t].get(it, 0) > 0]
                if not opts:
                    continue
                tid = min(opts, key=lambda t: eta[t])
            remaining[tid][it] -= 1
            commit[bid][tid] = commit[bid].get(tid, 0) + 1
            commit_type[bid][it] = tid
    PREV_COMMIT.clear()
    PREV_COMMIT.update(commit_type)

    # 2. Greedy global assignment of remaining demand to free inventory slots.
    left_total = {tid: sum(v for v in remaining[tid].values() if v > 0) for tid in remaining}
    agents = {}
    for b in bots:
        bid = b["id"]
        slots = INVENTORY_CAPACITY - len(b["inventory"])
        carried_docked = sum(n for t, n in commit[bid].items() if t in docked)
        # Carrying the last pieces of a docked order: go finish it, no detours.
        if any(t in docked and left_total[t] == 0 for t in commit[bid]):
            slots = 0
        agents[bid] = {"vpos": position[bid], "vcost": 0, "vsteps": 0, "slots": slots,
                       "penalty": CARRY_PENALTY * carried_docked, "plan": []}

    spot_cache = {}
    while True:
        best = None
        for bid, ag in agents.items():
            if ag["slots"] <= 0:
                continue
            for tid, wanted in remaining.items():
                tdist = truck_dist[tid]
                for typ, cnt in wanted.items():
                    if cnt <= 0 or typ not in type_dist:
                        continue
                    key = (ag["vpos"], typ)
                    if key not in spot_cache:
                        spot_cache[key] = nearest_spot(ag["vpos"], type_dist[typ])
                    spot = spot_cache[key]
                    if spot is None or spot not in tdist:
                        continue
                    # A lower bound in real rounds (tolls are not elapsed time).
                    # Do not fetch goods that cannot possibly reach this truck
                    # before the cap; prefer delivering what is already carried.
                    sx, sy = spot
                    px, py = ag["vpos"]
                    steps = ag["vsteps"] + abs(sx - px) + abs(sy - py) + 1
                    return_steps = min(abs(sx - x) + abs(sy - y) for x, y in truck_cells[tid])
                    earliest_load = max(steps + return_steps, eta.get(tid, 0)) + 1
                    if earliest_load > rounds_left:
                        continue
                    reach = ag["vcost"] + type_dist[typ][ag["vpos"]] + 1
                    arrive = reach + tdist[spot]
                    if tid in coming:
                        arrive = max(arrive, eta[tid]) + COMING_PENALTY
                    cost = arrive + ag["penalty"] + 2 * left_total[tid]
                    if not ag["plan"] and PREV_TARGET.get(bid) == (tid, typ):
                        cost -= STICKY_BONUS
                    if best is None or cost < best[0]:
                        best = (cost, bid, tid, typ, spot, reach, steps)
        if best is None:
            break
        _, bid, tid, typ, spot, reach, steps = best
        ag = agents[bid]
        ag["plan"].append((tid, typ, spot))
        ag["vpos"], ag["vcost"], ag["slots"] = spot, reach, ag["slots"] - 1
        ag["vsteps"] = steps
        remaining[tid][typ] -= 1

    PREV_TARGET.clear()
    for bid, ag in agents.items():
        if ag["plan"]:
            PREV_TARGET[bid] = ag["plan"][0][:2]

    # 3. Per-bot intent: an immediate action, or a distance map to descend.
    intent = {}      # bid -> ("act", action) | ("go", dmap, prio) | ("idle",)
    closing = set()
    for b in bots:
        bid, pos, inv = b["id"], position[b["id"]], b["inventory"]
        plan = agents[bid]["plan"]
        here = next((t for t in docked if pos in truck_cells[t] and t not in closing), None)
        if here is not None:
            left = dict(need[here])
            hits = 0
            for it in inv:
                if left.get(it, 0) > 0:
                    left[it] -= 1
                    hits += 1
            if hits:
                if hits >= sum(need[here].values()):
                    closing.add(here)
                intent[bid] = ("act", {"bot": bid, "action": "load"})
                continue
        if plan and len(inv) < INVENTORY_CAPACITY:
            adj = spot_items.get(pos, {})
            pick = next((p for p in plan if p[1] in adj), None)
            if pick is not None:
                intent[bid] = ("act", {"bot": bid, "action": "pick_up", "item_id": adj[pick[1]]})
                continue
            tid0 = plan[0][0]
            intent[bid] = ("go", type_dist[plan[0][1]], 1 if tid0 in docked else 2)
            continue
        dock_commit = [t for t in commit[bid] if t in docked]
        if dock_commit:
            tid = min(dock_commit, key=lambda t: truck_dist[t].get(pos, INF))
            intent[bid] = ("go", truck_dist[tid], 0)
            continue
        if commit[bid]:
            tid = min(commit[bid], key=lambda t: eta.get(t, 0))
            if truck_dist[tid].get(pos, INF) > WAIT_DIST:
                intent[bid] = ("go", truck_dist[tid], 3, WAIT_DIST)  # wait short of the bay
                continue
        if static["park_dist"].get(pos, 0) > 0:
            intent[bid] = ("go", static["park_dist"], 4)
            continue
        intent[bid] = ("idle",)

    # 4. Resolve moves with windowed cooperative planning: bots plan in priority
    # order through (cell, time), each avoiding the cells earlier planners reserved.
    # A bot standing in the way of a reserved route has to plan its way out of it.
    spawn = (width - 2, height - 2)  # protocol: collision-exempt, may contain several bots
    def prio(bid):
        it = intent[bid]
        if it[0] == "act":
            return (-2, 0, bid)
        if it[0] == "idle":
            RIGHT_OF_WAY.pop(bid, None)
            return (9, 0, bid)
        if bid in RIGHT_OF_WAY:
            return (-1, RIGHT_OF_WAY[bid], bid)
        return (it[2], 0, bid)

    order = sorted(intent, key=prio)
    best_try = None
    for attempt in range(PLAN_REPAIRS + 1):
        actions = {}
        waits = set()   # bots that want to move but are told to wait this round
        failed = set()
        res = {}  # (cell, t) -> bot id
        occupant = {pos: bid for bid, pos in position.items()}
        next_cell = dict(position)
        retry = []
        wanted_cells = set()
        reserved = set()

        def free(bid, cell):
            if cell in blocked:
                return False
            other = occupant.get(cell)
            return other is None or other == bid

        def crowd(cell, bid):
            other = occupant.get(cell)
            if other is not None and other != bid:
                return 4
            if (cell, 1) in res:
                return 2
            return 0

        desire = {}
        for bid, pos in position.items():
            if pos != spawn:
                res[(pos, 0)] = bid
        for bid in order:
            it = intent[bid]
            pos = position[bid]
            if it[0] == "act":
                actions[bid] = it[1]
                if pos != spawn:
                    res[(pos, 1)] = bid
                continue
            if it[0] == "go":
                dmap, stop = it[1], (it[3] if len(it) > 3 else 0)
            else:
                dmap, stop = None, 0
            cur = dmap.get(pos, INF) if dmap is not None else INF
            nbrs = neighbours(pos, width, height)
            better = sorted(
                (n for n in nbrs if dmap is not None and dmap.get(n, INF) < cur),
                key=lambda n: (dmap[n], crowd(n, bid), (n[0] * 7 + n[1] + rnd + bid) % 5),
            )
            desire[bid] = better[0] if better else pos
            choice = next((n for n in better if free(bid, n)), None)
            if choice is None:
                wanted_cells.update(better)
                want = desire.get(bid)
                blocker = occupant.get(want) if want else None
                head_on = blocker is not None and blocker in desire and desire[blocker] == pos
                # If the higher-ID bot is boxed in by a queue, the lower-ID
                # bot must retreat instead; otherwise neither can give way.
                bid_priority = intent[bid][2] if intent[bid][0] == "go" else 9
                blocker_priority = intent[blocker][2] if (
                    blocker is not None and intent[blocker][0] == "go"
                ) else 9
                boxed = (head_on and bid_priority > blocker_priority and not any(
                    n != pos and n not in blocked and n not in occupant
                    for n in neighbours(position[blocker], width, height)))
                yield_here = head_on and (bid > blocker or boxed)
                if yield_here:
                    # Give way: step sideways (not straight back) if at all possible.
                    back = (2 * pos[0] - want[0], 2 * pos[1] - want[1])
                    side = [n for n in nbrs if n != back and n not in blocked]
                    wanted_cells.update(side)
                    opts = [n for n in side if free(bid, n)] or ([back] if free(bid, back) else [])
                    if opts:
                        choice = min(opts, key=lambda n: (
                            crowd(n, bid),
                            dmap.get(n, INF) if dmap is not None else INF,
                        ))
                        TABU[bid] = (pos, rnd + 3)
                if choice is None and head_on and not yield_here and bid < blocker and STUCK_COUNT.get(bid, 0) < 4:
                    pass  # the other bot gives way
                elif choice is None:
                    undecided = any(occupant.get(n) is not None and occupant[n] not in next_cell for n in better)
                    if undecided and attempt < 2:
                        retry.append(bid)
                        continue
                if STUCK_COUNT.get(bid, 0) >= 6:
                    # Long jam: random step to any free cell to break symmetric deadlocks.
                    opts = [n for n in nbrs if free(bid, n)]
                    wanted_cells.update(n for n in nbrs if n not in blocked)
                    if opts:
                        choice = opts[(rnd * 7 + bid * 13) % len(opts)]
                yielding_other = head_on and not yield_here and bid < blocker and STUCK_COUNT.get(bid, 0) < 4
                if choice is None and STUCK_COUNT.get(bid, 0) >= 2 and not yielding_other:
                    side = [n for n in nbrs if free(bid, n) and (
                        dmap is not None and dmap.get(n, INF) <= cur + 1
                    )]
                    if side:
                        choice = min(side, key=lambda n: (
                            dmap.get(n, INF),
                            crowd(n, bid),
                            (rnd + bid + n[0]) % 3,
                        ))
            if choice is None:
                next_cell[bid] = pos
                reserved.add(pos)
            if it[0] == "go":
                dmap, stop = it[1], (it[3] if len(it) > 3 else 0)
                hold = len(it) > 3 or it[2] >= 4
            else:
                dmap, stop, hold = None, 0, True
            path = plan_path(bid, pos, dmap, stop, res, blocked, width, height, spawn, oneway)
            if path is None:
                failed.add(bid)
                path = [pos]
            # Reserve the route; once at the goal, keep the cell briefly (or for the
            # whole window when the bot is going to stand there).
            last_t = len(path) - 1
            reached = dmap is None or dmap.get(path[-1], INF) <= stop
            keep = PLAN_WINDOW if (hold or not reached) else min(PLAN_WINDOW, last_t + 2)
            for t in range(1, keep + 1):
                cell = path[min(t, last_t)]
                if cell != spawn and (cell, t) not in res:
                    res[(cell, t)] = bid
            nxt = path[1] if len(path) > 1 else pos
            if nxt == pos:
                actions[bid] = {"bot": bid, "action": "wait"}
                if dmap is not None and dmap.get(pos, INF) > stop:
                    waits.add(bid)
            else:
                actions[bid] = step_toward(bid, [pos, nxt])
        if best_try is None or len(failed) < best_try[0]:
            best_try = (len(failed), actions, waits)
        if not failed:
            break
        # A bot left without a legal plan was asked to give way faster than it
        # can. Let it plan first next time, so the others work around it.
        order = ([b for b in order if intent[b][0] == "act"]
                 + [b for b in order if b in failed and intent[b][0] != "act"]
                 + [b for b in order if b not in failed and intent[b][0] != "act"])
    _, actions, waits = best_try
    for bid, it in intent.items():
        if it[0] == "act":
            STUCK_COUNT[bid] = 0
            RIGHT_OF_WAY.pop(bid, None)
        elif bid in waits:
            STUCK_COUNT[bid] = STUCK_COUNT.get(bid, 0) + 1

    result = [actions.get(b["id"], {"bot": b["id"], "action": "wait"}) for b in bots]
    for b in bots:
        LAST_POS[b["id"]] = position[b["id"]]
    for a in result:
        LAST_ACT[a["bot"]] = a["action"]
    return result


def safe_actions(state):
    started = time.monotonic()
    if state.get("action_status", "ok") != "ok":
        STATS["not_ok"] += 1
        log(f"round {state.get('round')}: action_status={state.get('action_status')}")
    try:
        actions = decide_actions(state)
    except Exception:
        STATS["errors"] += 1
        log(traceback.format_exc())
        actions = [{"bot": b["id"], "action": "wait"} for b in state.get("bots", [])]
    STATS["slowest"] = max(STATS["slowest"], time.monotonic() - started)
    return actions


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            log("invalid JSON from CLI:", line[:200])
            continue
        if not isinstance(message, dict):
            log("expected a JSON object from CLI")
            continue
        kind = message.get("type")
        if kind == "hello":
            STATIC_CACHE.clear()
            PREV_TARGET.clear()
            PREV_COMMIT.clear()
            RIGHT_OF_WAY.clear()
            TABU.clear()
            LAST_POS.clear()
            LAST_ACT.clear()
            STUCK_COUNT.clear()
            print(json.dumps({"type": "ready", "protocol_version": 1}), flush=True)
        elif kind == "game_state":
            actions = safe_actions(message)
            print(json.dumps({"round": message["round"], "actions": actions}), flush=True)
        elif kind in ("game_over", "game_end"):
            log(
                f"end: {json.dumps(message)} | not_ok={STATS['not_ok']} "
                f"errors={STATS['errors']} slowest={STATS['slowest']:.3f}s"
            )
            break


if __name__ == "__main__":
    main()


