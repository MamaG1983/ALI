"""MamaG Grocery Bot v4.1 candidate.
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
TABU: dict[int, tuple] = {}         # bot -> (cell, until_round): cell it gave way from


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

    def __init__(self, extra):
        super().__init__()
        self.extra = extra


def route_cost(dmap, cell):
    """Cost of entering cell, then continuing to the goal."""
    return dmap.get(cell, INF) + getattr(dmap, "extra", {}).get(cell, 0) + 1


def dijkstra(starts, blocked, width, height, extra):
    """Distance map from a goal set where entering cell c costs 1 + extra.get(c, 0)."""
    dist = DistanceMap(extra)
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
    key = (w, h, frozenset(map(tuple, state["grid"]["walls"])),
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
    bay_zone = {c for c, d in any_truck_dist.items() if d <= BAY_ZONE}
    truck_dist = {}
    for tid, cells in truck_cells.items():
        own = bfs_all(cells, blocked, w, h)[0]
        extra = {c: BAY_COST for c in bay_zone if own.get(c, INF) > 1}
        truck_dist[tid] = dijkstra(cells, blocked, w, h, extra)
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
    type_dist = {t: dijkstra(spots, blocked, w, h, zone_extra) for t, spots in type_spots.items()}
    # Idle bots park away from the bays so carriers can get through.
    park = {c for c, d in any_truck_dist.items() if d >= PARK_DIST} if any_truck_dist else set()
    park_dist = dijkstra(park, blocked, w, h, zone_extra) if park else {}
    STATIC_CACHE.clear()
    STATIC_CACHE.update({"key": key, "blocked": blocked, "truck_cells": truck_cells,
                         "truck_dist": truck_dist, "any_truck_dist": any_truck_dist,
                         "all_load": all_load, "spot_items": spot_items, "type_dist": type_dist,
                         "park_dist": park_dist})
    return STATIC_CACHE


INF = 10 ** 6
BAY_ZONE = 1          # cells this close to any loading cell form the bay area
BAY_COST = 3          # extra path cost for stepping through someone else's bay area
PARK_DIST = 4         # idle bots stay at least this far from every loading bay
WAIT_DIST = 4         # bots holding items for a truck that is away wait this far out
STICKY_BONUS = 6     # keep last round's first target unless something is clearly better
COMING_PENALTY = 12   # pre-fetching for a truck that is not docked is worth less
CARRY_PENALTY = 2     # per carried item that is already deliverable to a docked truck


def nearest_spot(start, dmap):
    """Walk downhill on a distance map from start to the nearest goal cell."""
    cur = start
    d = dmap.get(cur)
    if d is None:
        return None
    while d > 0:
        x, y = cur
        n = min(((x + dx, y + dy) for dx, dy in MOVES), key=lambda c: route_cost(dmap, c))
        nd = dmap.get(n, INF)
        if nd >= d:
            return None
        cur, d = n, nd
    return cur


def decide_actions(state):
    width, height = state["grid"]["width"], state["grid"]["height"]
    static = get_static_data(state)
    blocked = static["blocked"]
    truck_cells = static["truck_cells"]
    truck_dist = static["truck_dist"]
    any_truck_dist = static["any_truck_dist"]
    all_load = static["all_load"]
    spot_items = static["spot_items"]
    type_dist = static["type_dist"]
    rnd = state.get("round", 0)
    rounds_left = state.get("max_rounds", INF) - rnd
    if rnd == 0:
        LAST_POS.clear()
        LAST_ACT.clear()
        STUCK_COUNT.clear()
        PREV_TARGET.clear()
        PREV_COMMIT.clear()
        TABU.clear()

    bots = state["bots"]
    position = {b["id"]: tuple(b["position"]) for b in bots}
    # STUCK_COUNT = consecutive rounds a bot wanted to move but did not get anywhere,
    # either because its move failed or because it chose to wait when blocked.
    for b in bots:
        bid = b["id"]
        if LAST_ACT.get(bid, "").startswith("move_"):
            if LAST_POS.get(bid) != position[bid]:
                STUCK_COUNT[bid] = 0
            else:
                STUCK_COUNT[bid] = STUCK_COUNT.get(bid, 0) + 1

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

    # 4. Resolve moves. Bots are applied in id order by the server, so a bot may
    # step into a cell that a lower-id bot is leaving this same round.
    occupant = {pos: bid for bid, pos in position.items()}
    spawn = (width - 2, height - 2)  # protocol: collision-exempt, may contain several bots
    next_cell = {}
    actions = {}
    reserved = set()
    wanted_cells = set()
    for bid, it in intent.items():
        if it[0] == "act":
            STUCK_COUNT[bid] = 0
            actions[bid] = it[1]
            next_cell[bid] = position[bid]
            reserved.add(position[bid])

    def free(bid, n):
        if n in blocked or not (0 <= n[0] < width and 0 <= n[1] < height):
            return False
        if n == spawn:
            return True
        if n in reserved:
            return False
        tabu = TABU.get(bid)
        if tabu and tabu[0] == n and rnd <= tabu[1]:
            return False
        occ = occupant.get(n)
        if occ is None or occ == bid:
            return True
        return occ < bid and occ in next_cell and next_cell[occ] != n

    def crowd(n, bid):
        """Other bots on or next to cell n: a cheap congestion estimate."""
        x, y = n
        c = 0
        for cell in ((x, y), (x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            o = occupant.get(cell)
            if o is not None and o != bid:
                c += 2 if cell == n else 1
        return c

    movers = [bid for bid, it in intent.items() if it[0] == "go"]
    # Bots standing on a bay they are not loading at move first, so they can get out.
    movers.sort(key=lambda bid: (-1 if position[bid] in all_load else intent[bid][2],
                                 intent[bid][1].get(position[bid], INF)))
    # Where each mover would like to step, ignoring other bots (for head-on detection).
    desire = {}
    for bid in movers:
        pos, dmap = position[bid], intent[bid][1]
        cur = dmap.get(pos, INF)
        opts = [n for n in neighbours(pos, width, height) if dmap.get(n, INF) < cur]
        if opts:
            desire[bid] = min(opts, key=lambda n: (dmap[n], crowd(n, bid)))
    pending = movers
    for _ in range(3):
        retry = []
        for bid in pending:
            pos = position[bid]
            dmap = intent[bid][1]
            stop = intent[bid][3] if len(intent[bid]) > 3 else 0
            cur = dmap.get(pos, INF)
            if cur <= stop:
                STUCK_COUNT[bid] = 0
                next_cell[bid] = pos
                reserved.add(pos)
                actions[bid] = {"bot": bid, "action": "wait"}
                continue
            nbrs = neighbours(pos, width, height)
            better = sorted((n for n in nbrs if dmap.get(n, INF) < cur),
                            key=lambda n: (dmap[n], crowd(n, bid), (n[0] * 7 + n[1] + rnd + bid) % 5))
            choice = next((n for n in better if free(bid, n)), None)
            if choice is None:
                wanted_cells.update(better)
                want = desire.get(bid)
                blocker = occupant.get(want) if want else None
                head_on = blocker is not None and blocker in desire and desire[blocker] == pos
                # If the higher-ID bot is boxed in by a queue, the lower-ID
                # bot must retreat instead; otherwise neither can give way.
                boxed = (head_on and intent[bid][2] > intent[blocker][2] and not any(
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
                        choice = min(opts, key=lambda n: (crowd(n, bid), dmap.get(n, INF)))
                        TABU[bid] = (pos, rnd + 3)
                if choice is None and head_on and not yield_here and bid < blocker and STUCK_COUNT.get(bid, 0) < 4:
                    pass  # the other bot gives way
                elif choice is None:
                    undecided = any(occupant.get(n) is not None and occupant[n] not in next_cell for n in better)
                    if undecided and _ < 2:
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
                    side = [n for n in nbrs if free(bid, n) and dmap.get(n, INF) <= cur + 1]
                    if side:
                        choice = min(side, key=lambda n: (dmap.get(n, INF), crowd(n, bid), (rnd + bid + n[0]) % 3))
            if choice is None:
                next_cell[bid] = pos
                reserved.add(pos)
                actions[bid] = {"bot": bid, "action": "wait"}
                STUCK_COUNT[bid] = STUCK_COUNT.get(bid, 0) + 1
            else:
                next_cell[bid] = choice
                reserved.add(choice)
                actions[bid] = step_toward(bid, [pos, choice])
        pending = retry
        if not pending:
            break

    # Idle bots: clear bays, the spawn and any cell another bot wants to pass through.
    for bid, it in intent.items():
        if it[0] != "idle":
            continue
        pos = position[bid]
        here_d = any_truck_dist.get(pos, INF)
        must_move = pos in wanted_cells or here_d <= 1 or STUCK_COUNT.get(bid, 0) >= 3
        choice = None
        if must_move:
            opts = [n for n in neighbours(pos, width, height) if free(bid, n) and n not in wanted_cells]
            if opts:
                choice = max(opts, key=lambda n: (any_truck_dist.get(n, -1), -((n[0] + rnd + bid) % 3)))
        if choice is None:
            next_cell[bid] = pos
            reserved.add(pos)
            actions[bid] = {"bot": bid, "action": "wait"}
        else:
            next_cell[bid] = choice
            reserved.add(choice)
            actions[bid] = step_toward(bid, [pos, choice])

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


