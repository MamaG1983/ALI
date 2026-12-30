"""Grocery Bot v2 player: full fleet, deadline-aware batching, fast routes, coordinated robots.

Three layers, each driven only by the messages the server sends:
  Roads    travel-time estimates for planning, and time-dependent fastest routes for driving
  Planner  which open orders each truck claims (points minus the value of the truck's time)
  Shop     who picks what (cheapest insertion) and collision-free moves (PIBT)
"""
from collections import Counter, deque
from heapq import heappop, heappush
from itertools import permutations
import hashlib
import json
import math
import sys
import time

INF = float("inf")
MOVES = {"move_up": (0, -1), "move_down": (0, 1), "move_left": (-1, 0), "move_right": (1, 0)}

PARAMS = {
    "tick_value": 8.0,    # points one truck-tick is worth; higher = shorter, denser trips
    "late_risk": 2.5,     # points lost per tick of predicted lateness beyond the real penalty steps
    "slack": 1.0,         # ticks of safety margin on predicted arrivals
    "prep_base": 8.0,     # ticks from claim until robots reach the bay
    "prep_item": 0.35,    # extra ticks per item still to pick for the truck
    "prep_backlog": 0.35, # extra ticks per item other trucks are still waiting for
    "min_value": 0.0,     # a claim must be worth at least this much
    "traffic_mean": 1.25, # average slowdown assumed for traffic that is not known yet
    "fresh": 0.5,         # reluctance to lengthen total walking just to finish a truck sooner
    "queue": 6,           # robots that may press up to one bay at a time; the rest wait in a ring
    "ring": 3,            # distance of that ring from the loading cells
    "exit_row": 4,        # robots without work leave the rows above this one
    "exit_first": 0,      # 1: leaving robots go before arriving ones
    "fresh_away": 4.0,    # the same while the truck is more than "away" ticks from home
    "away": 12,
    "stock": 0,           # units per product idle robots pick in advance (0 = off)
    "end_margin": 2.0,    # ticks before the final whistle a delivery must be predicted for
    "swaps": 2,           # rounds of exchanging single orders in a planned trip
    "candidates": 36,     # open orders considered per truck
}


def stable_int(value):
    return int.from_bytes(hashlib.sha256(str(value).encode()).digest()[:8], "big")


class Roads:
    """Road graph. Edge times are seconds; traffic comes from state["traffic"]["slow_edges"]."""

    def __init__(self, start, params):
        data, self.p = start["map"], params
        cal = data.get("town", {}).get("calibration", {}).get("car_calibration", 1.28) * 1.15
        self.pos = {n[0]: (n[1], n[2]) for n in data["nodes"]}
        speed = {}
        self.adj = adj = {n: [] for n in self.pos}
        for a, b, metres, limit, *_ in data["edges"]:
            mps = speed.get(limit)
            if mps is None:
                mps = speed[limit] = min(limit, 80) / 3.6 / cal
            adj[a].append((b, metres / mps))
        self.waits = {}
        signals, crossings, stops = (set(data.get(k, ())) for k in ("signals", "crossings", "stops"))
        for n in signals | crossings | stops:
            h = stable_int(n)
            self.waits[n] = (h % 60 if n in signals else None, h % 50 if n in crossings else None, 2 if n in stops else 0)
        # Average wait at a node, for estimates that do not know the arrival second.
        self.mean_wait = {n: (6.5 if s is not None else 0) + (0.5 if c is not None else 0) + st for n, (s, c, st) in self.waits.items()}
        self.trees, self.slow = {}, {}

    def set_traffic(self, slow_edges):
        self.slow = {(a, b): f for a, b, f in slow_edges}

    def _wait(self, node, seconds):
        signal, crossing, stop = self.waits[node]
        if signal is not None and (seconds + signal) % 60 >= 32:
            return 60 - (seconds + signal) % 60
        if crossing is not None and (seconds + crossing) % 50 < 7:
            return 7 - (seconds + crossing) % 50
        return stop

    def tree(self, start):
        """Expected seconds from start to every node, in average traffic."""
        best, queue, done = {start: 0.0}, [(0.0, start)], set()
        adj, wait, k = self.adj, self.mean_wait, self.p["traffic_mean"]
        while queue:
            cost, node = heappop(queue)
            if node in done:
                continue
            done.add(node)
            base = cost + wait.get(node, 0)
            for b, sec in adj[node]:
                c = base + sec * k
                if c < best.get(b, INF):
                    best[b] = c
                    heappush(queue, (c, b))
        return best

    def ready(self, node):
        return node in self.trees

    def compute(self, node, keep):
        tree = self.tree(node)
        self.trees[node] = {n: tree[n] for n in keep if n in tree}

    def seconds(self, a, b):
        if a == b:
            return 0.0
        tree = self.trees.get(a)
        if tree is not None:
            return tree.get(b, INF)
        back = self.trees.get(b)
        if back is not None and a in back:
            return back[a]
        (la, oa), (lb, ob) = self.pos[a], self.pos[b]
        metres = math.hypot((la - lb) * 111320, (oa - ob) * 111320 * math.cos(math.radians(la)))
        return metres * 1.4 / 5.6 + 15

    def route(self, start, goal, now, known_until, closed):
        """Fastest path leaving start at game second `now`: real lights, current traffic until it changes."""
        if start == goal:
            return [start], 0.0
        best, prev, queue, done = {start: now}, {}, [(now, start)], set()
        adj, slow, waits, k = self.adj, self.slow, self.waits, self.p["traffic_mean"]
        while queue:
            t, node = heappop(queue)
            if node in done:
                continue
            if node == goal:
                break
            done.add(node)
            leave = t + self._wait(node, t) if node in waits else t
            fresh = leave < known_until
            for b, sec in adj[node]:
                if b in done or (closed and (node, b) in closed):
                    continue
                c = leave + (sec / slow.get((node, b), 1.0) if fresh else sec * k)
                if c < best.get(b, INF):
                    best[b], prev[b] = c, node
                    heappush(queue, (c, b))
        if goal not in prev:
            return None, INF
        path = [goal]
        while path[-1] != start:
            path.append(prev[path[-1]])
        path.reverse()
        return path, best[goal] - now


class Shop:
    """Robots: persistent pick jobs plus PIBT movement, simulated exactly like the engine resolves them."""

    def __init__(self, start, params):
        shop, self.p = start["shop"], params
        self.turns = start["rules"].get("bot_actions_per_tick", 1)
        self.capacity = start["rules"]["bot_capacity"]
        walls = {tuple(c) for c in shop["grid"]["walls"]} | {tuple(i["position"]) for i in shop["items"]}
        self.cells = [(x, y) for y in range(shop["grid"]["height"]) for x in range(shop["grid"]["width"]) if (x, y) not in walls]
        floor = set(self.cells)
        self.nbr = {c: [(c[0] + dx, c[1] + dy) for dx, dy in MOVES.values() if (c[0] + dx, c[1] + dy) in floor] for c in self.cells}
        self.dist = {c: self._bfs([c]) for c in self.cells}
        self.type = {i["id"]: i["type"] for i in shop["items"]}
        self.access = {i["id"]: [c for c in ((i["position"][0] + dx, i["position"][1] + dy) for dx, dy in MOVES.values()) if c in floor] for i in shop["items"]}
        self.shelves = {}
        for i in shop["items"]:
            self.shelves.setdefault(i["type"], []).append(i["id"])
        self.bay = {b["truck"]: [tuple(c) for c in b["load_cells"]] for b in shop["bays"]}
        self.spawn = tuple(shop["spawn"])
        self.fields, self.rings = {}, {}
        self.exit = self._bfs([c for c in self.cells if c[1] >= self.p["exit_row"]])
        self.jobs = {}      # bot id -> [truck, [shelf ids still to visit]]
        self.stuck = Counter()
        self.away = {}      # truck -> ticks until it is home

    def _bfs(self, goals):
        dist, queue = {g: 0 for g in goals}, deque(goals)
        while queue:
            c = queue.popleft()
            for n in self.nbr[c]:
                if n not in dist:
                    dist[n] = dist[c] + 1
                    queue.append(n)
        return dist

    def field(self, goals):
        key = tuple(goals)
        if key not in self.fields:
            self.fields[key] = self._bfs(goals)
        return self.fields[key]

    def queue_field(self, truck):
        """Distance to the waiting ring around a bay, a few steps from its loading cells."""
        if truck not in self.rings:
            near, r = self.field(self.bay[truck]), self.p["ring"]
            self.rings[truck] = self._bfs([c for c in self.cells if near[c] == r])
        return self.rings[truck]

    def tour(self, pos, picks, bay):
        """Robot actions to visit the shelves in order and then reach the bay (or stop there)."""
        front = [(0, pos)]
        for shelf in picks:
            front = [(min(c + self.dist[a][cell] for c, a in front) + 1, cell) for cell in self.access[shelf]]
        if bay is None:
            return min(c for c, _ in front)
        field = self.field(self.bay[bay])
        return min(c + field[a] for c, a in front)

    def eta(self, truck, state_bots, need):
        """Ticks until the robots on their way have loaded everything, or None if something is unassigned."""
        need, worst = Counter(need), 0
        for bot in state_bots:
            job = self.jobs.get(bot["id"])
            if job and job[0] == truck:
                need.subtract(bot["inventory"])
                need.subtract(self.type[s] for s in job[1])
                worst = max(worst, self.tour(tuple(bot["position"]), job[1], truck) + 1)
        return None if +need else math.ceil(worst * 1.2 / self.turns)

    def assign(self, bots, demand, priority):
        """Update self.jobs so every needed item is covered. demand: truck -> Counter."""
        jobs = self.jobs
        for bot in bots:
            job = jobs.get(bot["id"])
            if job and job[0] is not None and job[0] not in demand:
                del jobs[bot["id"]]
        for truck in priority:
            need = Counter(demand[truck])
            crew = [b for b in bots if jobs.get(b["id"], (None,))[0] == truck]
            for bot in crew:
                useful = 0
                for item in bot["inventory"]:
                    if need[item] > 0:
                        need[item] -= 1
                        useful += 1
                bot["useful"] = useful
            for bot in crew:
                job, kept = jobs[bot["id"]], []
                for shelf in job[1]:
                    if need[self.type[shelf]] > 0:
                        need[self.type[shelf]] -= 1
                        kept.append(shelf)
                job[1] = kept
                if not kept and not bot["useful"]:
                    del jobs[bot["id"]]
            need = +need
            if not need:
                continue
            # Items someone already carries come first, then new picks; hardest (farthest) items first.
            field = self.field(self.bay[truck])
            # A truck that is still far away needs few robots with full loads, not many fast ones.
            fresh = self.p["fresh_away"] if self.away.get(truck, 0) > self.p["away"] else self.p["fresh"]
            free = [b for b in bots if jobs.get(b["id"], (None,))[0] in (None, truck)]
            while need:
                best = None
                for bot in free:
                    if jobs.get(bot["id"], (None,))[0] == truck:
                        continue
                    left, count = Counter(need), 0
                    for item in bot["inventory"]:
                        if left[item] > 0:
                            left[item] -= 1
                            count += 1
                    if count:
                        score = field[bot["position"]] - 8 * count
                        if best is None or score < best[0]:
                            best = (score, bot, +left)
                if best is None:
                    break
                jobs[best[1]["id"]] = [truck, []]
                need = best[2]
            units = sorted(need.elements(), key=lambda t: -min(field[c] for s in self.shelves[t] for c in self.access[s]))
            for item in units:
                best = None
                for bot in free:
                    job = jobs.get(bot["id"])
                    picks = job[1] if job and job[0] == truck else []
                    if len(bot["inventory"]) + len(picks) >= self.capacity:
                        continue
                    old = self.tour(bot["position"], picks, truck) if picks else 0
                    for shelf in self.shelves[item]:
                        for at in range(len(picks) + 1):
                            cost = self.tour(bot["position"], picks[:at] + [shelf] + picks[at:], truck)
                            # Finish early, but do not spend a fresh robot to save a step or two.
                            score = cost + fresh * (cost - old)
                            if best is None or score < best[0]:
                                best = (score, bot, picks[:at] + [shelf] + picks[at:])
                if best is None:
                    break
                jobs[best[1]["id"]] = [truck, best[2]]
        if self.p["stock"]:
            self._stock(bots)

    def _stock(self, bots):
        """Idle robots fetch products the shop floor is short of, so later orders load at once."""
        have = Counter()
        idle = []
        for bot in bots:
            job = self.jobs.get(bot["id"])
            if job is None or job[0] is None:
                have.update(bot["inventory"])
                if job:
                    have.update(self.type[s] for s in job[1])
                elif len(bot["inventory"]) < self.capacity:
                    idle.append(bot)
        for bot in idle:
            best = None
            for item, shelves in self.shelves.items():
                if have[item] >= self.p["stock"] or item in bot["inventory"]:
                    continue
                for shelf in shelves:
                    score = self.tour(bot["position"], [shelf], None) + 12 * have[item]
                    if best is None or score < best[0]:
                        best = (score, shelf, item)
            if best:
                self.jobs[bot["id"]] = [None, [best[1]]]
                have[best[2]] += 1

    def act(self, state_bots, demand, priority, docked):
        bots = [{"id": b["id"], "position": tuple(b["position"]), "inventory": list(b["inventory"])} for b in state_bots]
        demand = {t: Counter(c) for t, c in demand.items()}
        actions = []
        for _ in range(self.turns):
            self.assign(bots, demand, priority)
            actions.extend(self._slot(bots, demand, docked))
        return actions

    def _slot(self, bots, demand, docked):
        out, goal, busy = {}, {}, set()
        for bot in bots:
            bid, pos, job = bot["id"], bot["position"], self.jobs.get(bot["id"])
            if job and job[1]:
                shelf = job[1][0]
                if pos in self.access[shelf]:
                    out[bid] = {"bot": bid, "action": "pick_up", "item_id": shelf}
                    busy.add(bid)
                    continue
                goal[bid] = self.field(self.access[shelf])
            elif job and job[0]:
                if pos in self.bay[job[0]]:
                    if job[0] in docked:
                        out[bid] = {"bot": bid, "action": "load", "truck": job[0]}
                    busy.add(bid)
                    if bid in out:
                        continue
                goal[bid] = self.field(self.bay[job[0]])
        # Robots done at a bay clear out of the way, and only a few at a time crowd each bay.
        crews = {}
        for bot in bots:
            job = self.jobs.get(bot["id"])
            if job is None and bot["position"][1] < self.p["exit_row"]:
                goal[bot["id"]] = self.exit
            elif job and job[0] and not job[1] and bot["id"] in goal:
                crews.setdefault(job[0], []).append((goal[bot["id"]][bot["position"]], bot["id"]))
        for truck, crew in crews.items():
            for _, bid in sorted(crew)[int(self.p["queue"]):]:
                goal[bid] = self.queue_field(truck)
        target = self._pibt(bots, goal, {b for b in busy if b in out})
        occupied = Counter(b["position"] for b in bots)
        for bot in bots:  # resolve in ID order, as the engine does
            bid, pos = bot["id"], bot["position"]
            action = out.get(bid)
            # Rank grows until the goal is reached, so the order between waiting robots is stable.
            self.stuck[bid] = self.stuck[bid] + 1 if bid in goal and goal[bid][pos] > 0 else 0
            if action is None:
                dest = target.get(bid, pos)
                if dest == pos or (occupied[dest] and dest != self.spawn):
                    # Say so explicitly: a skipped slot would turn the next action into the first.
                    yield {"bot": bid, "action": "wait"}
                    continue
                occupied[pos] -= 1
                occupied[dest] += 1
                bot["position"] = dest
                name = next(k for k, d in MOVES.items() if (pos[0] + d[0], pos[1] + d[1]) == dest)
                yield {"bot": bid, "action": name}
                continue
            yield action
            job = self.jobs[bid]
            if action["action"] == "pick_up":
                bot["inventory"].append(self.type[action["item_id"]])
                job[1] = job[1][1:]
                if not job[1] and job[0] is None:
                    del self.jobs[bid]
            else:
                need = demand[job[0]]
                for item in bot["inventory"][:]:
                    if need[item] > 0:
                        need[item] -= 1
                        bot["inventory"].remove(item)
                del self.jobs[bid]

    def _pibt(self, bots, goal, fixed):
        """Priority inheritance with backtracking: robots in the way are pushed aside."""
        at, target, taken = {}, {}, {}
        for bot in bots:
            at.setdefault(bot["position"], []).append(bot["id"])
        pos = {b["id"]: b["position"] for b in bots}
        for bid in fixed:
            target[bid] = pos[bid]
            taken[pos[bid]] = bid

        active, settled = set(), {}

        def plan(bid, pusher):
            active.add(bid)
            settled[bid] = result = step(bid, pusher)
            active.discard(bid)
            return result

        def step(bid, pusher):
            """2: moves now, 1: moves next slot (the robot ahead resolves later), 0: cannot move."""
            here = pos[bid]
            field = goal.get(bid)
            options = self.nbr[here] + [here]
            if field:
                options.sort(key=lambda c: (field[c], bool(at.get(c)) and c != here))
            else:
                options.sort(key=lambda c: (c != here, bool(at.get(c)), c[1] < 3))
            for cell in options:
                if cell in taken and cell != self.spawn:
                    continue
                if pusher is not None and (cell == pos[pusher] or cell == here):
                    continue
                others = at.get(cell, ()) if cell != here and cell != self.spawn else ()
                if any(o in active for o in others):
                    continue  # a ring of robots cannot rotate when they resolve one at a time
                target[bid], taken[cell] = cell, bid
                if others:
                    other = others[0]
                    if other in target and settled.get(other):
                        moved = settled[other]
                    else:
                        moved = plan(other, bid)
                    if not moved:
                        continue
                    if moved == 1 or other > bid:
                        # Robots resolve in ID order: the cell is free only from the next slot.
                        target[bid], taken[here] = here, bid
                        return 1
                return 2
            target[bid], taken[here] = here, bid
            return 0

        carrying = {b["id"]: len(b["inventory"]) for b in bots}
        for bid in sorted(pos, key=lambda b: (b not in goal, self.p["exit_first"] * (goal.get(b) is not self.exit), -self.stuck[b], -carrying[b], b)):
            if bid not in target:
                plan(bid, None)
        return target


class Bot:
    def __init__(self, start, params=None):
        self.p = {**PARAMS, **(params or {})}
        self.me, self.rules, self.home = start["you"], start["rules"], start["home"]
        self.T, self.sec = start["ticks"], start["tick_seconds"]
        self.roads, self.shop = Roads(start, self.p), Shop(start, self.p)
        span = self.rules["day_end"] - self.rules["clock_start"]
        self.rush = [((a - self.rules["clock_start"]) / span * self.T, (b - self.rules["clock_start"]) / span * self.T) for a, b in self.rules["rush_hours"]]
        self.keep = {a["node"] for a in start["map"]["addresses"]} | {self.home}
        self.routed, self.lost, self.dropped = {}, Counter(), set()
        self.eta = {}

    # ---- time and value -------------------------------------------------
    def drive(self, a, b):
        return self.roads.seconds(a, b) / self.sec

    def deadline(self, o):
        if o["deadline_tick"] is not None:
            return o["deadline_tick"]
        r = self.rules
        allowance = math.ceil(o["drive_metres"] / (r["allowance_kmh"] / 3.6) / self.sec)
        return o["released_tick"] + r["accept_grace_ticks"] + r["prep_base_ticks"] + r["prep_ticks_per_item"] * len(o["items_required"]) + allowance

    def points(self, o, arrive):
        if arrive >= self.T - self.p["end_margin"]:
            return -self.rules["undelivered_penalty"]
        late = arrive + self.p["slack"] - self.deadline(o)
        value = o["reward"]
        if late > 0:
            steps = late // self.rules["late_step_ticks"]
            value = value * max(0, 100 - steps * self.rules["late_step_percent"]) / 100 - self.p["late_risk"] * late
        if any(a <= arrive < b for a, b in self.rush):
            value *= 1 + self.rules["rush_bonus_percent"] / 100
        return value

    def trip(self, stops, depart):
        """(points, tick the truck is home again)"""
        t, node, total = depart, self.home, 0.0
        for o in stops:
            t += self.drive(node, o["node"])
            total += self.points(o, t)
            t += self.rules["delivery_seconds"] / self.sec
            node = o["node"]
        return total, t + self.drive(node, self.home)

    def cost(self, back):
        # The last trip of the day costs nothing: there is no later trip to delay.
        return self.p["tick_value"] * self.scale * min(back, self.T - 25)

    def best_sequence(self, orders, depart):
        best = None
        for seq in permutations(orders):
            pts, back = self.trip(seq, depart)
            if best is None or pts - self.cost(back) > best[0]:
                best = (pts - self.cost(back), list(seq))
        return best

    def late(self):
        return time.perf_counter() > self.limit

    # ---- claims ---------------------------------------------------------
    def missing(self, o):
        return Counter(o["items_required"]) - Counter(o["items_delivered"])

    def depart(self, tick, home_at, orders):
        items = sum(sum(self.missing(o).values()) for o in orders)
        ready = max([o["ready_at_tick"] or 0 for o in orders], default=0)
        if items:
            pick = tick + self.p["prep_base"] + self.p["prep_item"] * items + self.p["prep_backlog"] * self.backlog
            return max(home_at + 1, pick, ready) + 2
        return max(home_at, ready, tick)

    def claims(self, tick, trucks, orders):
        cap = min(self.rules["max_claims_per_truck"], self.rules["truck_capacity"])
        pool = [o for o in orders.values() if o["status"] == "open" and self.lost[o["id"]] < 2 and o["id"] not in self.dropped]
        pool.sort(key=lambda o: self.drive(self.home, o["node"]))
        pool = pool[: self.p["candidates"]]
        out = []
        plans = []
        for t in trucks:
            if t["status"] != "docked" and not t["returning"]:
                continue
            home_at = tick if t["status"] == "docked" else self.eta.get(t["id"], tick + self.drive(t["node"], self.home))
            plans.append((home_at, t, [orders[i] for i in t["queue"]]))
        plans.sort(key=lambda x: x[0])
        size = lambda batch: sum(sum(self.missing(o).values()) for o in batch)
        waiting = {t["id"]: size(q) for _, t, q in plans}
        for home_at, truck, queue in plans:
            room = cap - len(queue)
            if room <= 0 or not pool:
                continue
            if self.late():
                break  # the remaining trucks claim next tick
            self.backlog = sum(n for tid, n in waiting.items() if tid != truck["id"])
            best = self._fill(tick, home_at, queue, pool, room)
            while not best and not queue and self.scale > 0.1:
                # Nothing beats the usual value of time, but an idle truck earns nothing at all.
                self.scale *= 0.7
                best = self._fill(tick, home_at, queue, pool, room)
            self.scale = 1.0
            waiting[truck["id"]] += size(best)
            for o in best:
                out.append({"type": "claim", "truck": truck["id"], "order": o["id"]})
                pool.remove(o)
        return out

    def _fill(self, tick, home_at, queue, pool, room):
        def value(seq):
            dep = self.depart(tick, home_at, seq)
            pts, back = self.trip(seq, dep)
            return pts - self.cost(back)

        def grow(seq, score, added):
            while len(added) < room and not self.late():
                best = None
                for o in pool:
                    if o in added:
                        continue
                    for at in range(len(seq) + 1):
                        new = seq[:at] + [o] + seq[at:]
                        v = value(new)
                        if best is None or v > best[0]:
                            best = (v, new, o)
                if best is None or best[0] <= score + self.p["min_value"]:
                    break
                score, seq, added = best[0], best[1], added + [best[2]]
            for _ in range(int(self.p["swaps"])):
                if self.late():
                    break
                best = None
                for old in added:
                    rest = [o for o in seq if o is not old]
                    for o in pool:
                        if o in added:
                            continue
                        for at in range(len(rest) + 1):
                            new = rest[:at] + [o] + rest[at:]
                            v = value(new)
                            if v > score + 0.5 and (best is None or v > best[0]):
                                best = (v, new, old, o)
                if best is None:
                    break
                score, seq = best[0], best[1]
                added = [o for o in added if o is not best[2]] + [best[3]]
            return score, added

        if queue:
            base = self.best_sequence(queue, self.depart(tick, home_at, queue))[1]
            return grow(base, value(base), [])[1]
        idle = -self.cost(home_at)
        seeds = sorted(((value([o]), i) for i, o in enumerate(pool)), reverse=True)[:6]
        best = (idle, [])
        for v, i in seeds:
            if best[1] and self.late():
                break
            got = grow([pool[i]], v, [pool[i]])
            if got[0] > best[0]:
                best = got
        return best[1]

    # ---- one tick -------------------------------------------------------
    def actions(self, state, budget=0.45, began=None):
        """One reply. `budget` is seconds from `began`; planning stops early rather than miss a tick."""
        began = began or time.perf_counter()
        self.limit = began + budget
        tick, orders = state["tick"], {o["id"]: o for o in state["orders"]}
        trucks = [t for t in state["trucks"] if t["owner"] == self.me]
        for r in state.get("rejected", ()):
            if "Contested" in r["reason"] and 0 <= r["action"] < len(self.sent):
                self.lost[self.sent[r["action"]].get("order")] += 1
        closed = {tuple(e) for ev in state["events"] for e in ev.get("edges", ())}
        every = self.rules["traffic"]["every"]
        change = (tick // every + 1) * every
        for a, b in self.rush:
            change = min([change] + [math.ceil(x) for x in (a, b) if x > tick])
        if change != self.traffic_until:  # the field is constant until then
            self.traffic_until = change
            self.roads.set_traffic(state["traffic"]["slow_edges"])
        now, known = tick * self.sec, change * self.sec

        self.bots = state["bots"]
        moves = self.dispatch(tick, trucks, orders)
        gone = {a["truck"]: a["stops"] for a in moves if a["type"] == "dispatch"}
        dropped = {a["order"] for a in moves if a["type"] == "unassign"}
        for t in trucks:
            t["queue"] = [i for i in t["queue"] if i not in dropped]
        self.dropped |= dropped
        actions = list(moves)
        for t in trucks:
            tid = t["id"]
            if tid in gone:
                anchor, target = self.home, orders[gone[tid][0]]["node"]
            elif t["status"] == "docked":
                self.routed.pop(tid, None)
                continue
            else:
                anchor = t["edge"][1] if t["edge"] else t["node"]
                target = orders[t["stops"][0]]["node"] if t["stops"] and not t["returning"] else self.home
            key = (target, change, len(closed))
            if self.routed.get(tid) == key or anchor == target:
                continue
            path, seconds = self.roads.route(anchor, target, now, known, closed)
            if path and len(path) <= 4096:
                actions.append({"type": "route", "truck": tid, "path": path})
                self.routed[tid] = key
                if target == self.home:
                    self.eta[tid] = tick + seconds / self.sec
        for t in trucks:  # an ETA can never be in the past
            self.eta[t["id"]] = max(self.eta.get(t["id"], 0), tick + 1)

        # Learn exact travel times for the nodes that matter, within the reply budget.
        near = sorted((o for o in orders.values() if o["status"] in ("open", "claimed")), key=lambda o: o["drive_seconds"])
        for node in [self.home] + [o["node"] for o in near]:
            if time.perf_counter() - began > budget * (0.6 if tick else 0.35):
                break
            if not self.roads.ready(node):
                self.roads.compute(node, self.keep)

        actions.extend(self.claims(tick, [t for t in trucks if t["id"] not in gone], orders))

        demand, order_by = {}, {}
        for t in trucks:
            if t["queue"] and t["id"] not in gone and (t["status"] == "docked" or t["returning"]):
                need = sum((self.missing(orders[i]) for i in t["queue"]), Counter())
                if need:
                    demand[t["id"]] = need
                    order_by[t["id"]] = tick if t["status"] == "docked" else self.eta[t["id"]]
        self.shop.away = {t: at - tick for t, at in order_by.items()}
        docked = {t["id"] for t in trucks if t["status"] == "docked" and t["id"] not in gone}
        actions.extend(self.shop.act(state["bots"], demand, sorted(demand, key=lambda t: (order_by[t], t)), docked))
        self.sent = actions
        return actions

    sent = ()
    traffic_until = None
    scale = 1.0
    backlog = 0
    limit = INF

    def dispatch(self, tick, trucks, orders):
        out = []
        for t in trucks:
            if t["status"] != "docked" or not t["queue"]:
                continue
            queue = [orders[i] for i in t["queue"]]
            ready = [o for o in queue if o["ready_at_tick"] is not None and o["ready_at_tick"] <= tick]
            if ready and len(ready) == len(queue):
                seq = self.best_sequence(ready, tick)[1]
                out.append({"type": "dispatch", "truck": t["id"], "stops": [o["id"] for o in seq]})
            elif self.p.get("eg",1) and tick > self.T - 70:
                out.extend(self.endgame(tick, t, queue, ready))
        return out

    def endgame(self, tick, truck, queue, ready):
        """Late in the day: leave with what is ready if waiting costs more, hand back what cannot make it."""
        def best_subset(orders, depart):
            best = (0.0, [])
            for n in range(1, len(orders) + 1):
                for seq in permutations(orders, n):
                    pts = self.trip(seq, depart)[0] + self.rules["undelivered_penalty"] * n
                    if pts > best[0]:
                        best = (pts, list(seq))
            return best

        left = sum((self.missing(o) for o in queue), Counter())
        eta = self.shop.eta(truck["id"], self.bots, left) if left else 0
        if eta is None:
            depart = self.depart(tick, tick, queue)
        else:
            depart = max([tick + eta + 2 if left else tick] + [o["ready_at_tick"] or 0 for o in queue])
        wait, now = best_subset(queue, depart), best_subset(ready, tick)
        if now[1] and now[0] > wait[0]:
            return [{"type": "dispatch", "truck": truck["id"], "stops": [o["id"] for o in now[1]]}]
        return [{"type": "unassign", "truck": truck["id"], "order": o["id"]} for o in queue
                if o not in wait[1] and not o["items_delivered"] and tick > self.T - 25]


def main():
    bot = started = None
    for line in sys.stdin:
        began = time.perf_counter()
        message = json.loads(line)
        if message.get("type") == "match_start":
            started = began
            bot = Bot(message)
        elif message.get("type") == "state" and bot is not None:
            try:
                # Ranked games send tick 0 right after match_start, so both share one reply window.
                actions = bot.actions(message, message.get("response_ms", 1000) / 1000 * 0.45, started or began)
            except Exception as exc:  # never lose the match to one bad tick
                print(f"tick {message['tick']}: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
                actions = []
            started = None
            print(json.dumps({"tick": message["tick"], "actions": actions}, separators=(",", ":")), flush=True)
        elif message.get("type") == "game_over":
            break


if __name__ == "__main__":
    main()
