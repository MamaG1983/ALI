"""MamaG Grocery Bot v3.2 experimental offline candidate.
Stdout is JSON; diagnostics go to stderr.

Changes from v3.1: geometry-aware cache invalidation; reuse unlimited shelves
across bots; reserve only the immediate next path cell; detect two-cell
oscillation with carried cargo and force delivery to a matching truck.
"""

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
PREV2_POS: dict[int, tuple[int, int]] = {}
BOUNCE_COUNT: dict[int, int] = {}
FORCE_DELIVERY: dict[int, bool] = {}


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


def reconstruct_path(came_from, goal):
    path = [goal]
    while came_from.get(path[-1]) is not None:
        path.append(came_from[path[-1]])
    return path[::-1]


def step_toward(bot_id, path):
    if not path or len(path) < 2:
        return {"bot": bot_id, "action": "wait"}
    (x, y), (nx, ny) = path[0], path[1]
    return {"bot": bot_id, "action": MOVES[(nx - x, ny - y)]}


def get_static_data(state):
    w, h = state["grid"]["width"], state["grid"]["height"]
    # Key on actual geometry: equal item counts do not imply equal maps.
    key = (w, h,
           frozenset(map(tuple, state["grid"]["walls"])),
           tuple(sorted((it["id"], tuple(it["position"])) for it in state["items"])),
           tuple(sorted((t["id"], tuple(map(tuple, t["load_cells"])))
                        for t in state["trucks"])))
    if STATIC_CACHE.get("key") == key:
        return STATIC_CACHE
    blocked = {(x, y) for x, y in state["grid"]["walls"]}
    blocked |= {tuple(item["position"]) for item in state["items"]}
    truck_cells = {t["id"]: {tuple(c) for c in t["load_cells"]} for t in state["trucks"]}
    truck_dist = {}
    for t in state["trucks"]:
        tid = t["id"]
        d_map, _ = bfs_all(truck_cells[tid], blocked, w, h)
        truck_dist[tid] = d_map
    item_adj = {}
    for item in state["items"]:
        pos = tuple(item["position"])
        item_adj[item["id"]] = [n for n in neighbours(pos, w, h) if n not in blocked]
    STATIC_CACHE.clear()
    STATIC_CACHE.update({"key": key, "blocked": blocked, "truck_cells": truck_cells,
                         "truck_dist": truck_dist, "item_adj": item_adj})
    return STATIC_CACHE


def decide_actions(state):
    width, height = state["grid"]["width"], state["grid"]["height"]
    static = get_static_data(state)
    blocked = static["blocked"]
    truck_cells = static["truck_cells"]
    truck_dist = static["truck_dist"]
    item_adj = static["item_adj"]

    position = {b["id"]: tuple(b["position"]) for b in state["bots"]}
    if state["round"] == 0:
        PREV2_POS.clear()
        BOUNCE_COUNT.clear()
        FORCE_DELIVERY.clear()
    for b in state["bots"]:
        bid = b["id"]
        moved = LAST_POS.get(bid) != position[bid]
        if b["inventory"] and PREV2_POS.get(bid) == position[bid] and moved:
            BOUNCE_COUNT[bid] = BOUNCE_COUNT.get(bid, 0) + 1
            if BOUNCE_COUNT[bid] >= 4:
                FORCE_DELIVERY[bid] = True
        else:
            BOUNCE_COUNT[bid] = 0
        if not b["inventory"]:
            FORCE_DELIVERY.pop(bid, None)
        if moved or not LAST_ACT.get(bid, "").startswith("move_"):
            STUCK_COUNT[bid] = 0
        else:
            STUCK_COUNT[bid] = STUCK_COUNT.get(bid, 0) + 1

    docked = [t for t in state["trucks"] if t["state"] == "docked" and t["order"]]
    coming = [t for t in state["trucks"] if t["state"] != "docked" and t["order"]]
    active_trucks = docked + coming
    truck_by_id = {t["id"]: t for t in active_trucks}

    need = {t["id"]: needed_items(t["order"]) for t in active_trucks}
    demand = {k: dict(v) for k, v in need.items()}

    def matching_count(inventory, tid, pool):
        left = dict(pool[tid])
        hits = 0
        for it in inventory:
            if left.get(it, 0) > 0:
                left[it] -= 1
                hits += 1
        return hits

    goal = {}
    for bot in state["bots"]:
        bid = bot["id"]
        inv = bot["inventory"]
        best = max(docked, key=lambda t: (matching_count(inv, t["id"], demand),
                                          -truck_dist[t["id"]].get(position[bid], 999)), default=None)
        if best is None or matching_count(inv, best["id"], demand) == 0:
            best = max(coming, key=lambda t: (matching_count(inv, t["id"], demand),
                                              -(t.get("rounds_until_back") or 0)), default=None)
        goal[bid] = None
        if best is not None and matching_count(inv, best["id"], demand) > 0:
            goal[bid] = best["id"]
            for it in inv:
                if demand[best["id"]].get(it, 0) > 0:
                    demand[best["id"]][it] -= 1
                else:
                    for other in active_trucks:
                        if demand[other["id"]].get(it, 0) > 0:
                            demand[other["id"]][it] -= 1
                            break

    reserved = set()
    closing_trucks = set()
    actions = []

    for bot in state["bots"]:
        bot_id = bot["id"]
        pos = position[bot_id]
        inventory = bot["inventory"]
        target = goal[bot_id]

        avoid = blocked | reserved | (set(position.values()) - {pos})
        dist_from_bot, came_from_bot = bfs_all({pos}, avoid, width, height)

        here = next((t for t in docked if pos in truck_cells[t["id"]] and t["id"] not in closing_trucks), None)
        action, path = None, None

        if here and (target == here["id"] or matching_count(inventory, here["id"], need) > 0):
            action = {"bot": bot_id, "action": "load"}
            FORCE_DELIVERY.pop(bot_id, None)
            rem = sum(need[here["id"]].values())
            delivered_now = matching_count(inventory, here["id"], need)
            if delivered_now >= rem:
                closing_trucks.add(here["id"])

        if (action is None and len(inventory) < INVENTORY_CAPACITY
                and not (FORCE_DELIVERY.get(bot_id) and target is not None)):
            if target is not None and any(v > 0 for v in demand[target].values()):
                choices = [truck_by_id[target]]
            else:
                choices = [t for t in docked if any(v > 0 for v in demand[t["id"]].values())]
                if not choices:
                    choices = [t for t in coming if any(v > 0 for v in demand[t["id"]].values())]

            best_choice = None
            slots_left = INVENTORY_CAPACITY - len(inventory)

            for truck in choices:
                tid = truck["id"]
                wanted = demand[tid]
                t_dist = truck_dist[tid]
                wait_turns = truck.get("rounds_until_back") or 0
                status_penalty = 0 if truck["state"] == "docked" else 6
                candidates = []
                for item in state["items"]:
                    if wanted.get(item["type"], 0) <= 0:
                        continue
                    best_spot, best_d = None, 9999
                    for spot in item_adj[item["id"]]:
                        if spot in dist_from_bot and dist_from_bot[spot] < best_d:
                            best_d = dist_from_bot[spot]
                            best_spot = spot
                    if best_spot is not None and best_spot in t_dist:
                        candidates.append((best_d, item, best_spot))
                candidates.sort(key=lambda x: x[0])
                top_candidates = candidates[:10]
                for d1, item1, spot1 in top_candidates:
                    ret1 = t_dist[spot1]
                    trip1 = max(d1 + 1 + ret1, wait_turns) + status_penalty
                    score = float(trip1)
                    if slots_left >= 2 and sum(wanted.values()) >= 2:
                        for _, item2, spot2 in top_candidates:
                            if item2["id"] == item1["id"]:
                                continue
                            if item2["type"] == item1["type"] and wanted.get(item1["type"], 0) < 2:
                                continue
                            d12 = abs(spot1[0] - spot2[0]) + abs(spot1[1] - spot2[1])
                            ret2 = t_dist[spot2]
                            trip2 = max(d1 + 1 + d12 + 1 + ret2, wait_turns) + status_penalty
                            chain_score = trip2 * 0.65
                            if chain_score < score:
                                score = chain_score
                    if target is not None and truck_by_id[target]["state"] == "docked":
                        direct_ret = truck_dist[target].get(pos, 999)
                        detour = (d1 + 1 + t_dist[spot1]) - direct_ret
                        if detour > 8:
                            continue
                    if best_choice is None or score < best_choice[0]:
                        best_choice = (score, tid, item1, spot1)

            if best_choice is not None:
                _, tid, item, spot = best_choice
                demand[tid][item["type"]] -= 1
                if target is None:
                    target = tid
                if spot == pos:
                    action = {"bot": bot_id, "action": "pick_up", "item_id": item["id"]}
                    path = [pos]
                else:
                    path = reconstruct_path(came_from_bot, spot)

        if action is None and path is None and target is not None:
            t_obj = truck_by_id[target]
            goals = truck_cells[target] - avoid
            if (t_obj.get("rounds_until_back") or 0) > 2 and t_obj["state"] != "docked" and pos in truck_cells[target]:
                staging = {n for c in truck_cells[target] for n in neighbours(c, width, height)
                           if n not in avoid and n not in truck_cells[target]}
                if staging:
                    goals = staging
            best_goal = min((g for g in goals if g in dist_from_bot), key=lambda g: dist_from_bot[g], default=None)
            if best_goal is not None:
                path = reconstruct_path(came_from_bot, best_goal)

        if action is None:
            if path and len(path) >= 2 and STUCK_COUNT.get(bot_id, 0) < 2:
                action = step_toward(bot_id, path)
            else:
                on_load_cell = any(pos in truck_cells[t["id"]] for t in state["trucks"])
                if STUCK_COUNT.get(bot_id, 0) >= 2 or (path is None and on_load_cell):
                    free = [n for n in neighbours(pos, width, height) if n not in avoid]
                    if free:
                        step = free[(state["round"] + bot_id) % len(free)]
                        action = step_toward(bot_id, [pos, step])
                        path = [pos, step]
                        STUCK_COUNT[bot_id] = 0
                if action is None:
                    action = step_toward(bot_id, path)

        if path:
            reserved.update(path[1:2])
        else:
            reserved.add(pos)
        actions.append(action)

    for b in state["bots"]:
        PREV2_POS[b["id"]] = LAST_POS.get(b["id"])
        LAST_POS[b["id"]] = position[b["id"]]
    for a in actions:
        LAST_ACT[a["bot"]] = a["action"]
    return actions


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
        kind = message.get("type")
        if kind == "hello":
            STATIC_CACHE.clear()
            LAST_POS.clear()
            LAST_ACT.clear()
            STUCK_COUNT.clear()
            PREV2_POS.clear()
            BOUNCE_COUNT.clear()
            FORCE_DELIVERY.clear()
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
