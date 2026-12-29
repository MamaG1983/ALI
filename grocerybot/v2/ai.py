"""MamaG Grocery Bot for grocerybot.v2: all trucks, all robots, batched orders, fast routes.

One JSON message per line on stdin, one {"tick": N, "actions": [...]} reply per state.
Diagnostics go to stderr.
"""
from collections import deque
from itertools import permutations
import heapq
import json
import math
import os
import sys
import time
import traceback

MOVES = {"move_up": (0, -1), "move_down": (0, 1), "move_left": (-1, 0), "move_right": (1, 0)}
FAR = 10 ** 9


def param(name, default):
    return float(os.environ.get("MG_" + name, default))


PICKERS = int(param("PICKERS", 20))        # robots allowed to work at once
PREP = param("PREP", 6)                    # ticks to pick a batch, fixed part
PREP_ORDER = param("PREP_ORDER", 1.5)      # ticks to pick, per order
LOOKAHEAD = param("LOOKAHEAD", 25)         # claim / pick for trucks this close to home (ticks)
MARGIN = param("MARGIN", 8)                # safety ticks at the end of the match


class Bot:
    def __init__(self, start):
        self.me = start["you"]
        self.ticks = start["ticks"]
        self.tick_s = start["tick_seconds"]
        shop = start["shop"]
        self.w, self.h = shop["grid"]["width"], shop["grid"]["height"]
        self.spawn = tuple(shop["spawn"])
        blocked = {tuple(c) for c in shop["grid"]["walls"]} | {tuple(i["position"]) for i in shop["items"]}
        self.floor = {(x, y) for x in range(self.w) for y in range(self.h)} - blocked
        self.nbr = {c: [(n, (c[0] + dx, c[1] + dy)) for n, (dx, dy) in MOVES.items()
                        if (c[0] + dx, c[1] + dy) in self.floor] for c in self.floor}
        self.cells = {b["truck"]: [tuple(c) for c in b["load_cells"]] for b in shop["bays"]}
        # pick spots: type -> {cell: item_id}
        self.spots = {}
        for item in shop["items"]:
            x, y = item["position"]
            for dx, dy in MOVES.values():
                if (x + dx, y + dy) in self.floor:
                    self.spots.setdefault(item["type"], {})[(x + dx, y + dy)] = item["id"]
        self.type_dist = {t: self.field(cells) for t, cells in self.spots.items()}
        self.bay_dist = {t: self.field(cells) for t, cells in self.cells.items()}
        self.spawn_dist = self.field([self.spawn])

        road = start["map"]
        cal = road["town"]["calibration"]["car_calibration"]
        self.coord = {n[0]: (n[1], n[2]) for n in road["nodes"]}
        self.edges = {}
        for a, b, length, limit, _ in road["edges"]:
            speed = min(limit / cal / 1.15, 80) / 3.6
            self.edges.setdefault(a, []).append((b, length / speed))
        self.traffic_key = None
        self.slow, self.closed = {}, set()
        self.cache = {}
        self.job = {}        # robot id -> truck id
        self.picks = {}      # robot id -> list of item types still to fetch
        self.stuck = {}
        self.sent_route = {}

    # ---------- shop helpers ----------
    def field(self, goals):
        dist = {g: 0 for g in goals if g in self.floor}
        queue = deque(dist)
        while queue:
            c = queue.popleft()
            for _, n in self.nbr[c]:
                if n not in dist:
                    dist[n] = dist[c] + 1
                    queue.append(n)
        return dist

    # ---------- road helpers ----------
    def set_traffic(self, state):
        slow = state.get("traffic", {}).get("slow_edges", [])
        closed = set()
        for event in state.get("events", []):
            closed.update((e[0], e[1]) for e in event.get("edges", []))
        key = (hash(tuple(map(tuple, slow))), frozenset(closed), state.get("rush_hour"))
        if key != self.traffic_key:
            self.traffic_key = key
            self.slow = {(a, b): f for a, b, f in slow}
            self.closed = closed
            self.cache = {}
            self.sent_route = {}

    def dijkstra(self, source):
        if source not in self.cache:
            dist, prev = {source: 0.0}, {}
            heap = [(0.0, source)]
            slow, closed, edges = self.slow, self.closed, self.edges
            while heap:
                d, a = heapq.heappop(heap)
                if d > dist[a]:
                    continue
                for b, cost in edges.get(a, ()):
                    if (a, b) in closed:
                        continue
                    nd = d + cost / slow.get((a, b), 1.0)
                    if nd < dist.get(b, FAR):
                        dist[b] = nd
                        prev[b] = a
                        heapq.heappush(heap, (nd, b))
            self.cache[source] = (dist, prev)
        return self.cache[source]

    def path(self, a, b):
        _, prev = self.dijkstra(a)
        if a != b and b not in prev:
            return None
        out = [b]
        while out[-1] != a:
            out.append(prev[out[-1]])
        return out[::-1]

    def rough(self, a, b):
        """Cheap drive estimate in ticks between two road nodes."""
        (la, lo), (lb, lp) = self.coord[a], self.coord[b]
        metres = math.hypot((la - lb) * 111000, (lo - lp) * 111000 * math.cos(math.radians(la)))
        return metres * 1.35 / 7.5 / self.tick_s

    # ---------- truck planning ----------
    def lateness(self, order, arrival):
        deadline = order.get("deadline_tick")
        if deadline is None:
            deadline = order["released_tick"] + 38 + 3 * len(order["items_required"]) \
                + order.get("drive_metres", 0) / 5.5 / self.tick_s
        return max(0.0, 1 - 0.05 * int(max(0, arrival - deadline) // 8))

    def choose_batch(self, state, wait, taken):
        tick, home = state["tick"], state["home"]
        from_home = self.dijkstra(home)[0]
        opened = [o for o in state["orders"] if o["status"] == "open" and o["id"] not in taken
                  and o["node"] in from_home and o.get("expires_tick", FAR) > tick + 1]
        batch, best_rate = [], 0.0
        while len(batch) < 5 and opened:
            choice = None
            for order in opened:
                tour, value, total = list(batch) , 0.0, 0.0
                # cheapest insertion of this order into the current tour
                options = []
                for i in range(len(tour) + 1):
                    cand = tour[:i] + [order] + tour[i:]
                    stops = [home] + [o["node"] for o in cand]
                    length = from_home[cand[0]["node"]] / self.tick_s \
                        + sum(self.rough(a, b) for a, b in zip(stops[1:], stops[2:])) \
                        + self.rough(stops[-1], home)
                    options.append((length, i, cand))
                length, _, cand = min(options, key=lambda x: x[:2])
                prep = max(wait, PREP + PREP_ORDER * len(cand))
                last = tick + prep + length - self.rough(cand[-1]["node"], home) + len(cand)
                if last > self.ticks - MARGIN:
                    continue
                arrival = tick + prep + from_home[cand[0]["node"]] / self.tick_s
                for j, o in enumerate(cand):
                    if j:
                        arrival += self.rough(cand[j - 1]["node"], o["node"]) + 1
                    value += o["reward"] * self.lateness(o, arrival)
                total = prep + length + len(cand)
                rate = value / total
                if choice is None or rate > choice[0]:
                    choice = (rate, order, cand)
            if choice is None or choice[0] <= best_rate:
                break
            best_rate, batch = choice[0], choice[2]
            opened.remove(choice[1])
        return batch

    def stop_order(self, state, orders):
        tick, home = state["tick"], state["home"]
        best = None
        for perm in permutations(orders):
            here, t, value = home, float(tick), 0.0
            for o in perm:
                t += self.dijkstra(here)[0].get(o["node"], FAR) / self.tick_s + 0.5
                if t < self.ticks:
                    value += o["reward"] * self.lateness(o, t)
                else:
                    value -= 50
                here = o["node"]
            t += self.dijkstra(here)[0].get(home, FAR) / self.tick_s
            score = value - 6.0 * (t - tick)
            if best is None or score > best[0]:
                best = (score, [o["id"] for o in perm])
        return best[1]

    def eta_home(self, state, truck):
        node = truck["edge"][1] if truck.get("edge") else truck["node"]
        return self.dijkstra(node)[0].get(state["home"], 0) / self.tick_s + 1

    def trucks_step(self, state, orders, mine):
        actions, taken = [], set()
        tick = state["tick"]
        for tid, truck in mine.items():
            queued = [orders[o] for o in truck["queue"] if o in orders]
            status = truck["status"]
            if status == "docked" and queued:
                ready = [o for o in queued if o.get("ready_at_tick") is not None and o["ready_at_tick"] <= tick]
                if ready:
                    away = max(self.dijkstra(state["home"])[0].get(o["node"], 0) for o in queued) / self.tick_s
                    closing = tick + away + 3 * len(ready) + MARGIN >= self.ticks
                    if len(ready) == len(queued) or closing:
                        actions.append({"type": "dispatch", "truck": tid, "stops": self.stop_order(state, ready)})
            if not queued and (status == "docked" or status == "returning"):
                wait = 0 if status == "docked" else self.eta_home(state, truck)
                if wait <= LOOKAHEAD:
                    for order in self.choose_batch(state, wait, taken):
                        taken.add(order["id"])
                        actions.append({"type": "claim", "truck": tid, "order": order["id"]})
            if status != "docked" and truck.get("route"):
                route = truck["route"]
                start = truck["edge"][1] if truck.get("edge") else truck["node"]
                target = route[-1]
                key = (target, status)
                if start != target and self.sent_route.get(tid) != key:
                    fast = self.path(start, target)
                    if fast and len(fast) <= 4096:
                        actions.append({"type": "route", "truck": tid, "path": fast})
                        self.sent_route[tid] = key
        return actions

    # ---------- robots ----------
    def robots_step(self, state, orders, mine):
        types_left = {}   # truck -> {type: count still to be delivered into its bay}
        priority = []
        for tid, truck in mine.items():
            need = {}
            for oid in truck["queue"]:
                o = orders.get(oid)
                if not o:
                    continue
                for t in o["items_required"]:
                    need[t] = need.get(t, 0) + 1
                for t in o["items_delivered"]:
                    need[t] -= 1
            need = {t: n for t, n in need.items() if n > 0}
            if not need:
                continue
            eta = 0 if truck["status"] == "docked" else self.eta_home(state, truck)
            if truck["status"] != "docked" and (truck["status"] != "returning" or eta > LOOKAHEAD):
                continue
            types_left[tid] = need
            first = min(orders[o].get("deadline_tick") or FAR for o in truck["queue"] if o in orders)
            priority.append((eta, first, tid))
        priority.sort()

        bots = {b["id"]: b for b in state["bots"]}
        remaining = {t: dict(n) for t, n in types_left.items()}
        # what robots already carry or have promised to fetch
        for bid, bot in bots.items():
            tid = self.job.get(bid)
            have = list(bot["inventory"])
            if tid not in remaining or (have and not any(remaining[tid].get(t, 0) for t in have)):
                tid = next((p[2] for p in priority if any(remaining[p[2]].get(t, 0) for t in have)), None)
                self.picks[bid] = []
            if tid is None:
                self.job.pop(bid, None)
                self.picks.pop(bid, None)
                continue
            self.job[bid] = tid
            for t in have:
                if remaining[tid].get(t, 0) > 0:
                    remaining[tid][t] -= 1
            keep = []
            for t in self.picks.get(bid, [])[:3 - len(have)]:
                if remaining[tid].get(t, 0) > 0:
                    remaining[tid][t] -= 1
                    keep.append(t)
            self.picks[bid] = keep
            if not have and not keep:
                self.job.pop(bid)

        # hand out new work
        busy = len(self.job)
        for _, _, tid in priority:
            while busy < PICKERS and any(remaining[tid].values()):
                free = [b for b in bots if b not in self.job and len(bots[b]["inventory"]) < 3]
                if not free:
                    break
                bid = min(free, key=lambda b: min(self.type_dist[t].get(tuple(bots[b]["position"]), FAR)
                                                  for t, n in remaining[tid].items() if n > 0))
                chosen = []
                here = tuple(bots[bid]["position"])
                for _ in range(3 - len(bots[bid]["inventory"])):
                    wanted = [t for t, n in remaining[tid].items() if n > 0]
                    if not wanted:
                        break
                    t = min(wanted, key=lambda x: self.type_dist[x].get(here, FAR))
                    chosen.append(t)
                    remaining[tid][t] -= 1
                    here = min(self.spots[t], key=lambda c: abs(c[0] - here[0]) + abs(c[1] - here[1]))
                self.job[bid] = tid
                self.picks[bid] = chosen
                busy += 1

        pos = {bid: tuple(b["position"]) for bid, b in bots.items()}
        inv = {bid: list(b["inventory"]) for bid, b in bots.items()}
        occupied = {}
        for p in pos.values():
            occupied[p] = occupied.get(p, 0) + 1
        docked = {t for t, v in mine.items() if v["status"] == "docked"}
        actions = []
        moved = set()
        for turn in range(2):
            for bid in sorted(bots):
                action = self.robot(bid, pos, inv, occupied, docked, turn)
                if action:
                    if turn and bid not in moved:
                        # keep this in the engine's second round, as planned here
                        actions.append({"bot": bid, "action": "wait"})
                    actions.append(action)
                    moved.add(bid)
        for bid in bots:
            self.stuck[bid] = 0 if bid in moved or bid not in self.job else self.stuck.get(bid, 0) + 1
        return actions

    def robot(self, bid, pos, inv, occupied, docked, turn):
        here, tid = pos[bid], self.job.get(bid)
        picks = self.picks.get(bid, [])
        if picks:
            for t in picks:
                if here in self.spots[t]:
                    picks.remove(t)
                    inv[bid].append(t)
                    return {"bot": bid, "action": "pick_up", "item_id": self.spots[t][here]}
            goal = min((self.type_dist[t] for t in picks), key=lambda d: d.get(here, FAR))
        elif tid and inv[bid]:
            if here in self.cells[tid]:
                if tid in docked:
                    inv[bid] = []
                    self.job.pop(bid, None)
                    return {"bot": bid, "action": "load", "truck": tid}
                return None
            goal = self.bay_dist[tid]
        else:
            if here == self.spawn:
                return None
            goal = self.spawn_dist
        return self.move(bid, here, goal, pos, occupied)

    def move(self, bid, here, goal, pos, occupied):
        def free(c):
            return c == self.spawn or not occupied.get(c)

        # shortest path around the robots standing in the way right now
        queue, first, target = deque([here]), {here: None}, None
        while queue and target is None:
            c = queue.popleft()
            for name, n in self.nbr[c]:
                if n in first or (c == here and not free(n)):
                    continue
                first[n] = first[c] or (name, n)
                if goal.get(n) == 0:
                    target = n
                    break
                if not occupied.get(n) or n == self.spawn:
                    queue.append(n)
        step = first[target] if target else None
        if step is None:
            options = [(goal.get(n, FAR), name, n) for name, n in self.nbr[here] if free(n)]
            if not options:
                return None
            better = [o for o in options if o[0] < goal.get(here, FAR)]
            if better:
                _, name, n = min(better)
            elif self.stuck.get(bid, 0) >= 2:
                _, name, n = options[(bid + self.stuck[bid]) % len(options)]
            else:
                return None
            step = (name, n)
        name, n = step
        occupied[here] -= 1
        occupied[n] = occupied.get(n, 0) + 1
        pos[bid] = n
        return {"bot": bid, "action": name}

    # ---------- tick ----------
    def actions(self, state):
        self.set_traffic(state)
        orders = {o["id"]: o for o in state["orders"]}
        mine = {t["id"]: t for t in state["trucks"] if t["owner"] == self.me}
        out = self.robots_step(state, orders, mine)
        out += self.trucks_step(state, orders, mine)
        return out[:80]


def main():
    bot = None
    slowest = errors = 0
    for line in sys.stdin:
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = message.get("type")
        if kind == "match_start":
            bot = Bot(message)
        elif kind == "state" and bot is not None:
            began = time.time()
            try:
                actions = bot.actions(message)
            except Exception:
                errors += 1
                traceback.print_exc(file=sys.stderr)
                actions = []
            slowest = max(slowest, time.time() - began)
            print(json.dumps({"tick": message["tick"], "actions": actions}), flush=True)
        elif kind == "game_over":
            print(f"done: errors={errors} slowest={slowest:.3f}s", file=sys.stderr, flush=True)
            break


if __name__ == "__main__":
    main()
