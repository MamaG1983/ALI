"""Grocerybot v2 AI: deadline-aware batching, traffic-aware routes, full-fleet picking.

Uses only the public match_start/state messages. Standard library only.
"""
import heapq
import json
import math
import random
import sys
import threading
import time
from collections import Counter, deque

MOVES = {"move_up": (0, -1), "move_down": (0, 1), "move_left": (-1, 0), "move_right": (1, 0)}
TRUCK_FACTOR, TRUCK_MAX_KMH, DEFAULT_CAL = 1.15, 80, 1.28


def log(*a):
    print(*a, file=sys.stderr, flush=True)


NAMES = {d: m for m, d in MOVES.items()}


class Roads:
    def __init__(self, m, rules):
        cal = (m.get("town") or {}).get("calibration", {}).get("car_calibration", DEFAULT_CAL)
        self.fwd, self.rev = {}, {}
        for a, b, length, limit, *_ in m["edges"]:
            secs = length / (min(limit, TRUCK_MAX_KMH) / 3.6 / (cal * TRUCK_FACTOR))
            self.fwd.setdefault(a, []).append((b, secs))
            self.rev.setdefault(b, []).append((a, secs))
        self.length = {(e[0], e[1]): e[2] for e in m["edges"]}
        self.base = {(e[0], e[1]): e[2] / (min(e[3], TRUCK_MAX_KMH) / 3.6 / (cal * TRUCK_FACTOR)) for e in m["edges"]}
        # Expected waits at lights, crossings and STOP signs (engine timing is uniform over a cycle).
        self.wait = Counter()
        for n in m.get("signals", []):
            self.wait[n] += 28 / 60 * 14
        for n in m.get("crossings", []):
            self.wait[n] += 7 / 50 * 3.5
        for n in m.get("stops", []):
            self.wait[n] += 2
        self.trees = {}
        self.coord = {n[0]: (n[1], n[2]) for n in m["nodes"]}
        self.addr = sorted({a["node"] for a in m.get("addresses", [])})
        self.pair = {}            # (a, b) -> free-flow seconds between address nodes
        self.k = 1.6              # seconds per straight-line metre, refined from real trees
        tr = rules.get("traffic", {})
        jam, slow, js = tr.get("jam", 4) / 100, tr.get("slow", 12) / 100, tr.get("jam_speed", .45)
        rj, rs, rspeed = tr.get("rush_jam", 10) / 100, tr.get("rush_slow", 22) / 100, tr.get("rush_speed", .78)
        # Average slowdown on a smartly routed trip (jams are mostly avoided).
        self.mult = 1 + 0.6 * (jam / js + slow / .7 + (1 - jam - slow) - 1)
        self.rush_mult = (1 + 0.6 * (rj / js + rs / .7 + (1 - rj - rs) - 1)) / rspeed

    def tree(self, src, reverse=False):
        """Free-flow seconds (with expected waits) from src to every node (or to src if reverse)."""
        key = (src, reverse)
        if key in self.trees:
            return self.trees[key]
        adj, wait = (self.rev if reverse else self.fwd), self.wait
        dist = {src: 0.0}
        q = [(0.0, src)]
        pop, push = heapq.heappop, heapq.heappush
        while q:
            c, n = pop(q)
            if c > dist[n]:
                continue
            w = wait.get(n, 0)
            for b, s in adj.get(n, ()):
                nc = c + s + (wait.get(b, 0) if reverse else w)
                if nc < dist.get(b, 1e18):
                    dist[b] = nc
                    push(q, (nc, b))
        self.trees[key] = dist
        return dist

    def hav(self, a, b):
        (la1, lo1), (la2, lo2) = self.coord[a], self.coord[b]
        x = math.radians(lo2 - lo1) * math.cos(math.radians((la1 + la2) / 2))
        y = math.radians(la2 - la1)
        return 6371000 * math.hypot(x, y)

    def precompute(self, home, n=None):
        """Free-flow seconds between every pair of customer addresses.

        Runs a fixed number of sources per call (n), so the result at each tick
        does not depend on machine speed or load. State lives on self."""
        if not hasattr(self, "_pre_i"):
            self._pre_i, self._ratios = 0, []
        targets = set(self.addr) | {home}
        ratios = self._ratios
        end = len(self.addr) if n is None else min(len(self.addr), self._pre_i + n)
        todo, self._pre_i = self.addr[self._pre_i:end], end
        for a in todo:
            d = self._dijkstra(a)
            row = {b: d[b] for b in targets if b in d}
            for b, s in row.items():
                self.pair[(a, b)] = s
                if b != a and len(ratios) < 400:
                    h = self.hav(a, b)
                    if h > 300:
                        ratios.append(s / h)
            if len(ratios) >= 50:
                ratios.sort()
                self.k = ratios[len(ratios) // 2]

    def _dijkstra(self, src):
        adj, wait = self.fwd, self.wait
        dist = {src: 0.0}
        q = [(0.0, src)]
        pop, push = heapq.heappop, heapq.heappush
        while q:
            c, n = pop(q)
            if c > dist[n]:
                continue
            w = wait.get(n, 0)
            for b, s in adj.get(n, ()):
                nc = c + s + w
                if nc < dist.get(b, 1e18):
                    dist[b] = nc
                    push(q, (nc, b))
        return dist

    def estimate(self, a, b):
        s = self.pair.get((a, b))
        if s is not None:
            return s
        return self.hav(a, b) * self.k

    def fastest(self, src, dst, factor, closed):
        """Traffic-aware fastest path src -> dst (node list) with the current traffic field."""
        if src == dst:
            return [src]
        dist, prev = {src: 0.0}, {}
        q = [(0.0, src)]
        fwd, wait, pop, push = self.fwd, self.wait, heapq.heappop, heapq.heappush
        while q:
            c, n = pop(q)
            if n == dst:
                break
            if c > dist[n]:
                continue
            w = wait.get(n, 0)
            for b, s in fwd.get(n, ()):
                if (n, b) in closed:
                    continue
                f = factor.get((n, b), 1.0)
                nc = c + s / f + w
                if nc < dist.get(b, 1e18):
                    dist[b], prev[b] = nc, n
                    push(q, (nc, b))
        if dst not in prev:
            return None
        path = [dst]
        while path[-1] != src:
            path.append(prev[path[-1]])
        path.reverse()
        return path


class Shop:
    def __init__(self, shop):
        self.w, self.h = shop["grid"]["width"], shop["grid"]["height"]
        self.blocked = {tuple(c) for c in shop["grid"]["walls"]} | {tuple(i["position"]) for i in shop["items"]}
        self.spawn = tuple(shop["spawn"])
        self.items = shop["items"]
        self.by_type = {}
        for it in self.items:
            x, y = it["position"]
            cells = [(x + dx, y + dy) for dx, dy in MOVES.values() if self.free((x + dx, y + dy))]
            self.by_type.setdefault(it["type"], []).append((it["id"], cells))
        self.bays = {b["truck"]: [tuple(c) for c in b["load_cells"]] for b in shop["bays"]}
        self.cell_bay = {c: t for t, cells in self.bays.items() for c in cells}
        self.dist_cache = {}

    def free(self, c):
        return 0 <= c[0] < self.w and 0 <= c[1] < self.h and c not in self.blocked

    def dist_from(self, targets):
        """Static BFS distances to a set of target cells (ignoring robots)."""
        key = frozenset(targets)
        d = self.dist_cache.get(key)
        if d is None:
            d = {t: 0 for t in targets}
            q = deque(targets)
            while q:
                x, y = q.popleft()
                for dx, dy in MOVES.values():
                    n = (x + dx, y + dy)
                    if n not in d and self.free(n):
                        d[n] = d[(x, y)] + 1
                        q.append(n)
            self.dist_cache[key] = d
        return d


class Policy:
    def __init__(self, start):
        self.start = start
        self.me = start["you"]
        self.rules = start["rules"]
        self.ticks = start["ticks"]
        self.ts = start["tick_seconds"]
        self.home = start["home"]
        self.roads = Roads(start["map"], self.rules)
        self.shop = Shop(start["shop"])
        self.kmh = self.rules["allowance_kmh"]
        self.factor = {}
        self.factor_key = None
        self.routed = {}
        self.tasks = {}          # robot id -> {"truck": tid, "picks": [(item_id, type)]}
        self.lam = 7.0            # points per truck-tick of driving (5.5 -> 7.0, measured 14.12 and 18.12)
        self.min_gain = 0.0
        self.min_trip = -80.0     # an empty truck also takes a weaker first order: more usually follow (0 -> -80, measured 25.12)
        self.idle_relief = 1.0
        self.max_cands = 40
        self.budget = 0.35
        self.margin = 4
        self.pick_eta = 12
        self.pick_rate = 3.0
        self.robot_cost = 0.3     # weight of robot time against truck time when handing out picks
        self.arrive = {}
        self.backlog = 0
        self.t0 = time.time()
        self.to_home = self.roads.tree(self.home, reverse=True)
        self.from_home = self.roads.tree(self.home)
        self.pre_per_tick = 4     # address trees per tick: deterministic, ~0.1 s
        self.dep_est = {}
        self.park_row = self.shop.h // 2
        sh = self.shop
        self.park_cells = [(x, y) for y in (sh.h - 2, sh.h - 3) for x in range(1, sh.w - 1) if sh.free((x, y)) and (x, y) != sh.spawn]
        self.park_key = tuple(sorted(self.park_cells))
        self.togo_cache = {}
        self.leg_sets = {}
        self.tries = 8            # extra rounds of planning with the latest robot moved up
        self.shuffles = 10        # then this many rounds with a random held-up robot moved up
        self.look = 6             # robot steps planned ahead (2 per tick)
        self.retries = 6          # rounds of planning before the one-step fallback

    # ---------- time estimates (ticks) ----------
    def mult(self, rush):
        return self.roads.rush_mult if rush else self.roads.mult

    def leg(self, a, b, rush=False):
        if a == b:
            return 0.0
        if a == self.home:
            s = self.from_home.get(b)
        elif b == self.home:
            s = self.to_home.get(a)
        else:
            s = self.roads.estimate(a, b)
        if s is None:
            return 1e6
        return s * self.mult(rush) / self.ts

    def rush_at(self, tick):
        r = self.rules
        clock = r["clock_start"] + (r["day_end"] - r["clock_start"]) * tick / self.ticks
        return any(a <= clock < b for a, b in r["rush_hours"])

    def deadline(self, o):
        if o.get("deadline_tick") is not None:
            return o["deadline_tick"]
        r = self.rules
        allow = math.ceil(o.get("drive_metres", o["distance"]) / (self.kmh / 3.6) / self.ts)
        return o["released_tick"] + r["accept_grace_ticks"] + r["prep_base_ticks"] + r["prep_ticks_per_item"] * len(o["items_required"]) + allow

    def points(self, o, arrive):
        late = max(0.0, arrive - self.deadline(o))
        f = max(0.0, 1 - 0.05 * math.floor(late / self.rules["late_step_ticks"]))
        p = math.floor(o["reward"] * f)
        if self.rush_at(arrive):
            p += math.floor(p * 0.2)
        return p

    def simulate(self, seq, depart, orders):
        """Arrival ticks for seq leaving home at depart; returns (points, total_ticks, arrivals)."""
        t, node, pts, arr = depart, self.home, 0, []
        rush = self.rush_at(depart)
        for oid in seq:
            o = orders[oid]
            t += self.leg(node, o["node"], rush) + 0.5
            node = o["node"]
            arr.append(t)
            pts += self.points(o, t) if t < self.ticks - 1 else -50
        t += self.leg(node, self.home, rush)
        return pts, t - depart, arr

    def best_order(self, seq, depart, orders):
        """Best stop order: exhaustive up to 5 stops."""
        from itertools import permutations
        best = None
        if len(seq) <= 1:
            return list(seq), self.simulate(seq, depart, orders)
        for p in permutations(seq):
            pts, T, arr = self.simulate(p, depart, orders)
            v = pts - self.lam * T
            if best is None or v > best[0]:
                best = (v, list(p), (pts, T, arr))
        return best[1], best[2]

    def insert_best(self, seq, oid, depart, orders):
        best = None
        for i in range(len(seq) + 1):
            s = seq[:i] + [oid] + seq[i:]
            pts, T, _ = self.simulate(s, depart, orders)
            v = pts - self.lam * T
            if best is None or v > best[0]:
                best = (v, s)
        return best

    # ---------- main ----------
    def act(self, st):
        if st.get("type") != "state":
            return None
        tick = st["tick"]
        t_start = time.time()
        if self.roads.__dict__.get("_pre_i", 0) < len(self.roads.addr):
            self.roads.precompute(self.home, self.pre_per_tick)
            t_start = time.time()
        orders = {o["id"]: o for o in st["orders"]}
        trucks = [t for t in st["trucks"] if t["owner"] == self.me]
        rush_now = bool(st.get("rush_hour"))
        self.update_traffic(st)
        actions = []

        # ---- truck availability ----
        avail = {}
        for t in trucks:
            if t["status"] == "docked":
                avail[t["id"]] = tick
            elif t["returning"]:
                anchor = t["edge"][1] if t["edge"] else t["node"]
                avail[t["id"]] = tick + 1 + self.to_home.get(anchor, 600) * self.mult(rush_now) / self.ts
            else:
                avail[t["id"]] = None

        self.arrive = {k: v for k, v in avail.items() if v is not None}

        # Ready estimate per queued order.
        carried = Counter()
        for b in st["bots"]:
            carried.update(b["inventory"])

        # Picking backlog: docked trucks first, then returning ones by arrival.
        eta = {}
        backlog = 0
        order_trucks = sorted((t for t in trucks if avail[t["id"]] is not None), key=lambda t: avail[t["id"]])
        for t in order_trucks:
            for oid in t["queue"]:
                o = orders.get(oid)
                if not o or o.get("ready_at_tick") is not None:
                    continue
                backlog += len(o["items_required"]) - len(o["items_delivered"])
                eta[oid] = max(avail[t["id"]], tick + 5 + backlog / self.pick_rate) + 2
        self.backlog = backlog

        def ready_est(o):
            if o.get("ready_at_tick") is not None:
                return o["ready_at_tick"]
            return eta.get(o["id"], tick + 5 + (backlog + len(o["items_required"])) / self.pick_rate + 2)

        plans = {}
        for t in trucks:
            if avail[t["id"]] is None:
                continue
            q = [oid for oid in t["queue"] if oid in orders]
            dep = max([avail[t["id"]]] + [ready_est(orders[o]) for o in q])
            plans[t["id"]] = {"seq": q, "dep": dep, "slots": 5 - len(t["queue"]) - len(t["cargo"])}
            self.dep_est[t["id"]] = dep

        # ---- dispatch ----
        dispatched = set()
        for t in trucks:
            if t["status"] != "docked" or not t["queue"]:
                continue
            ready = [oid for oid in t["queue"] if orders[oid].get("ready_at_tick") is not None and orders[oid]["ready_at_tick"] <= tick]
            if not ready:
                continue
            waiting = [oid for oid in t["queue"] if oid not in ready]
            seq, (pts, T, arr) = self.best_order(ready, tick, orders)
            slack = min(self.deadline(orders[o]) - a for o, a in zip(seq, arr))
            later = [ready_est(orders[o]) for o in waiting]
            touched = [o for o in waiting if orders[o]["items_delivered"]]
            go = False
            if not waiting and (len(ready) >= 5 or slack <= self.margin + 0.1 * T):
                go = True
            elif not waiting and tick - max(orders[o]["ready_at_tick"] for o in ready) >= 0:
                go = True   # fully loaded: leave at once instead of waiting 5 ticks for more orders (measured 25.12)
            elif waiting and not touched and slack <= self.margin + 0.1 * T and max(later) > tick + 3:
                go = True
            if tick + T + 12 >= self.ticks:
                go = True
            if go:
                actions.append({"type": "dispatch", "truck": t["id"], "stops": seq})
                dispatched.add(t["id"])
                plans.pop(t["id"], None)
                for oid in waiting:
                    if not orders[oid]["items_delivered"]:
                        actions.append({"type": "unassign", "order": oid, "truck": t["id"]})

        # ---- claims: build the best batch for each claimable truck ----
        cands = [o for o in orders.values() if o["status"] == "open" and o["expires_tick"] > tick + 1]
        cands.sort(key=lambda o: o.get("drive_seconds", 1e9))
        cands = cands[:self.max_cands]
        taken = set()
        for tid in sorted(plans, key=lambda k: (plans[k]["dep"], k)):
            if time.time() - t_start > self.budget:
                break
            p = plans[tid]
            if p["slots"] <= 0:
                continue
            pool = [o for o in cands if o["id"] not in taken]
            if not pool:
                break
            dep0 = p["dep"]

            def dep_with(extra):
                return max(dep0, tick + 7 + (self.backlog + extra) / self.pick_rate)

            seq = list(p["seq"])
            base = self.value(seq, dep0, orders) if seq else 0.0
            added, extra = [], 0
            if not seq:
                # Seed: the order (or nearby pair) giving the best stand-alone trip value.
                best = None
                for o in pool:
                    d = dep_with(len(o["items_required"]))
                    v = self.value([o["id"]], d, orders)
                    best = max(best, (v, o["id"])) if best else (v, o["id"])
                if best is None:
                    continue
                seed_v, seed = best
                # Grow from the seed; accept the batch if its total is positive.
                seq, extra, added = [seed], len(orders[seed]["items_required"]), [seed]
                cur = seed_v
            else:
                cur = base
            while len(seq) < len(p["seq"]) + p["slots"] and len(seq) < 5:
                best = None
                for o in pool:
                    if o["id"] in added:
                        continue
                    d = dep_with(extra + len(o["items_required"]))
                    v, s2 = self.insert_best(seq, o["id"], d, orders)
                    if best is None or v > best[0]:
                        best = (v, s2, o)
                if best is None or best[0] - cur <= self.min_gain:
                    break
                cur, seq = best[0], best[1]
                added.append(best[2]["id"])
                extra += len(best[2]["items_required"])
            if not added:
                continue
            if not p["seq"]:
                # An idle truck's time is cheap: accept a weaker first trip when many trucks wait.
                idle = sum(1 for t in trucks if t["status"] == "docked" and not t["queue"])
                T_est = self.best_order(seq, dep_with(extra), orders)[1][1]
                if cur + self.lam * T_est * self.idle_relief * max(0, idle - 1) / 4 <= self.min_trip:
                    continue
            for oid in added:
                actions.append({"type": "claim", "order": oid, "truck": tid})
                taken.add(oid)
            p["seq"] = seq

        # ---- shop robots ----
        actions.extend(self.robots(st, trucks, orders, dispatched))
        # ---- routes ----
        actions.extend(self.routes(st, trucks, orders))
        return {"tick": tick, "actions": actions}

    def value(self, seq, dep, orders):
        _, (pts, T, _) = self.best_order(list(seq), dep, orders)
        return pts - self.lam * T

    def simulate_cached(self, p, orders):
        if "cache" not in p:
            if not p["seq"]:
                p["cache"] = 0.0
            else:
                dep = p["dep"]
                pts, T, _ = self.simulate(p["seq"], dep, orders)
                p["cache"] = pts - self.lam * T
        return p["cache"]

    # ---------- traffic & routes ----------
    def update_traffic(self, st):
        tr = st.get("traffic") or {}
        slow = tr.get("slow_edges") or []
        key = (len(slow), tuple(slow[0]) if slow else None, tuple(slow[-1]) if slow else None, bool(st.get("rush_hour")))
        if key != self.factor_key:
            self.factor = {(a, b): f for a, b, f in slow}
            self.factor_key = key
            self.routed = {}

    def routes(self, st, trucks, orders):
        out = []
        closed = {tuple(e) for ev in st.get("events", []) for e in ev.get("edges", [])}
        for t in trucks:
            if t["status"] in ("docked", "blocked") or not t.get("route"):
                continue
            target = t["route"][-1]
            anchor = t["edge"][1] if t["edge"] else t["node"]
            key = (target, len(closed))
            if self.routed.get(t["id"]) == key:
                continue
            path = self.roads.fastest(anchor, target, self.factor, closed)
            self.routed[t["id"]] = key
            if path and len(path) > 1 and path != t["route"][-len(path):]:
                out.append({"type": "route", "truck": t["id"], "path": path})
        return out

    # ---------- robots ----------
    def tour_steps(self, pos, cells_list, bay):
        """Shortest walk pos -> one cell of each shelf in order -> bay, in steps."""
        cur = {pos: 0}
        for cells in cells_list:
            cur = {c: min(d + self.shop.dist_from((p,)).get(c, 999) for p, d in cur.items()) for c in cells}
        to_bay = self.shop.dist_from(self.shop.bays[bay])
        return min(d + to_bay.get(p, 999) for p, d in cur.items())

    def assign(self, order_t, remaining, bots, free, prio, tick):
        shop = self.shop
        cells_of = {iid: cells for lst in shop.by_type.values() for iid, cells in lst}
        for tid in order_t:
            rem = remaining[tid]
            if not +rem:
                continue
            docked, dep = prio[tid]
            # Returning trucks only need the goods when they arrive.
            goal = 0.0 if docked == 0 else max(0.0, self.arrive.get(tid, tick) - tick)
            tours = {}
            for bid, task in self.tasks.items():
                if task["truck"] == tid and len(bots[bid]["inventory"]) + len(task["picks"]) < 3:
                    tours[bid] = list(task["picks"])
            for bid in free:
                if len(bots[bid]["inventory"]) < 3:
                    tours[bid] = []
            pos = {bid: tuple(bots[bid]["position"]) for bid in tours}

            def cost(bid, picks):
                return (self.tour_steps(pos[bid], [cells_of[i] for i, _ in picks], tid) + len(picks) + 1) / 2

            now = {bid: cost(bid, p) for bid, p in tours.items() if p or bid in self.tasks}
            units = [x for x, n in rem.items() for _ in range(max(0, n))]
            # Hardest goods first: those whose quickest delivery is latest.
            bay = shop.dist_from(shop.bays[tid])
            hard = {x: min(min(bay.get(c, 99) for c in cells) for _, cells in shop.by_type.get(x, [(0, [(-1, -1)])])) for x in set(units)}
            units.sort(key=lambda x: (-hard[x], x))
            for x in units:
                best = None
                for bid, picks in tours.items():
                    if len(bots[bid]["inventory"]) + len(picks) >= 3:
                        continue
                    old = now.get(bid, 0.0)
                    for iid, _ in shop.by_type.get(x, ()):
                        for k in range(len(picks) + 1):
                            cand = picks[:k] + [(iid, x)] + picks[k:]
                            c = cost(bid, cand)
                            # Finish time after the goal matters most, then the robot time used.
                            v = max(c, goal) + self.robot_cost * (c - old)
                            if best is None or v < best[0]:
                                best = (v, bid, cand, c)
                if best is None:
                    break
                _, bid, cand, c = best
                tours[bid], now[bid] = cand, c
                rem[x] -= 1
                self.tasks[bid] = {"truck": tid, "picks": cand}
                if bid in free:
                    free.remove(bid)

    def robots(self, st, trucks, orders, dispatched):
        tmap = {t["id"]: t for t in trucks}
        tick = st["tick"]
        # Demand per truck in queue order (the engine fills queued orders in that order).
        need, prio = {}, {}
        for t in trucks:
            if t["id"] in dispatched:
                continue
            c = Counter()
            for oid in t["queue"]:
                o = orders.get(oid)
                if o:
                    c += Counter(o["items_required"]) - Counter(o["items_delivered"])
            if c:
                need[t["id"]] = c
                # Docked trucks first, then by how soon they are back.
                prio[t["id"]] = (0 if t["status"] == "docked" else 1, self.dep_est.get(t["id"], tick))
        order_t = sorted(need, key=lambda k: prio[k])
        bots = {b["id"]: b for b in st["bots"]}
        remaining = {tid: Counter(need[tid]) for tid in need}
        # 1. Validate tasks: count inventory then planned picks against the truck's need.
        for bid in sorted(self.tasks):
            task = self.tasks[bid]
            tid = task["truck"]
            inv = Counter(bots[bid]["inventory"])
            if tid not in remaining:
                del self.tasks[bid]
                continue
            rem = remaining[tid]
            useful = 0
            for x, n in inv.items():
                k = min(n, rem[x])
                rem[x] -= k
                useful += k
            keep = []
            for iid, tp in task["picks"]:
                if rem[tp] > 0 and len(keep) + len(bots[bid]["inventory"]) < 3:
                    rem[tp] -= 1
                    keep.append((iid, tp))
            task["picks"] = keep
            if not keep and not useful:
                del self.tasks[bid]
        # Goods nobody has picked yet are handed out afresh every tick.
        for bid in sorted(self.tasks):
            task = self.tasks[bid]
            for _, tp in task["picks"]:
                remaining[task["truck"]][tp] += 1
            task["picks"] = []
            if not bots[bid]["inventory"]:
                del self.tasks[bid]
        # 2. Free robots carrying useful items: send them to the truck that needs most of them.
        free = [bid for bid in sorted(bots) if bid not in self.tasks]
        for bid in list(free):
            inv = Counter(bots[bid]["inventory"])
            if not inv:
                continue
            best = None
            for tid in order_t:
                m = sum(min(n, remaining[tid][x]) for x, n in inv.items())
                if m and (best is None or m > best[0]):
                    best = (m, tid)
            if best:
                tid = best[1]
                for x, n in inv.items():
                    remaining[tid][x] -= min(n, remaining[tid][x])
                self.tasks[bid] = {"truck": tid, "picks": []}
                free.remove(bid)
        # 3. Hand out picks by estimated finish time: real walking distance, including the walk to the bay.
        self.assign(order_t, remaining, bots, free, prio, tick)
        # 4. Plan everybody's walk together, then act.
        acts = self.floor(tick, bots, tmap, need, prio)
        # Drop trailing waits (a bot whose only actions are waits needs none).
        last = {}
        for a in acts:
            last.setdefault(a["bot"], []).append(a)
        acts = [a for b in sorted(last) for a in last[b] if not all(x["action"] == "wait" for x in last[b])]
        return acts

    def to_go(self, legs):
        """Steps left from every cell when the shelves/bay in `legs` are visited in order (one step each to act)."""
        v = self.togo_cache.get(legs)
        if v is None:
            after = self.to_go(legs[1:]) if len(legs) > 1 else None
            v = {c: (1 + after.get(c, 999) if after else 0) for c in legs[0]}
            q = [(d, c) for c, d in v.items()]
            heapq.heapify(q)
            while q:
                d, (x, y) = heapq.heappop(q)
                if d > v[(x, y)]:
                    continue
                for dx, dy in MOVES.values():
                    n = (x + dx, y + dy)
                    if self.shop.free(n) and d + 1 < v.get(n, 1e9):
                        v[n] = d + 1
                        heapq.heappush(q, (d + 1, n))
            if len(self.togo_cache) > 3000:
                self.togo_cache.clear()
            self.togo_cache[legs] = v
        return v

    def floor(self, tick, bots, tmap, need, prio):
        """Plan every robot's walk `look` steps ahead (cooperative A*), most urgent robot first, and play the
        first steps. A robot that is boxed in goes first in a new round; if that never works out, floor_greedy
        moves everybody one step at a time instead."""
        plan = self.walks(bots, tmap, need, prio, tick)
        if plan is None:
            self.fallbacks = getattr(self, "fallbacks", 0) + 1
            return self.floor_greedy(tick, bots, tmap, need, prio)
        acts = []
        left_need = {tid: Counter(c) for tid, c in need.items()}
        inv = {bid: list(b["inventory"]) for bid, b in bots.items()}
        for s in range(self.rules.get("bot_actions_per_tick", 2)):
            for bid in sorted(bots):
                a, b, act = plan[bid][s]
                task = self.tasks.get(bid)
                if act and task and task["picks"]:
                    iid, tp = task["picks"].pop(0)
                    inv[bid].append(tp)
                    acts.append({"bot": bid, "action": "pick_up", "item_id": iid})
                elif act and task:
                    acts.append({"bot": bid, "action": "load", "truck": task["truck"]})
                    useful, rest = left_need.get(task["truck"], Counter()), []
                    for x in inv[bid]:
                        if useful[x] > 0:
                            useful[x] -= 1
                        else:
                            rest.append(x)
                    inv[bid] = rest
                    del self.tasks[bid]
                elif a == b:
                    acts.append({"bot": bid, "action": "wait"})
                else:
                    acts.append({"bot": bid, "action": NAMES[(b[0] - a[0], b[1] - a[1])]})
        return acts

    def walks(self, bots, tmap, need, prio, seed):
        """{robot: [(cell, next cell, acts here?), ...]} without conflicts, or None."""
        shop = self.shop
        cells_of = {iid: tuple(c) for lst in shop.by_type.values() for iid, c in lst}
        legs, order, done_at = {}, [], {}
        for bid in sorted(bots):
            task = self.tasks.get(bid)
            inv = bots[bid]["inventory"]
            if task and len(inv) >= 3:
                task["picks"] = []
            if task and not task["picks"] and not any(need.get(task["truck"], {}).get(x, 0) > 0 for x in inv):
                del self.tasks[bid]
                task = None
            if not task:
                legs[bid], done_at[bid] = (self.park_key,), 99
                order.append(((3, 0), 0, bid))
                continue
            tid = task["truck"]
            work = tuple(cells_of[i] for i, _ in task["picks"]) + (tuple(shop.bays[tid]),)
            order.append((prio.get(tid, (2, 0)), self.to_go(work).get(tuple(bots[bid]["position"]), 999), bid))
            # A docked truck: load, then walk off. A truck on its way: wait at the bay.
            docked = tid in tmap and tmap[tid]["status"] == "docked"
            legs[bid], done_at[bid] = (work + (self.park_key,), len(work)) if docked else (work, 99)
        start = {bid: tuple(b["position"]) for bid, b in bots.items()}
        ids = [b for _, _, b in sorted(order)]
        plan = self.together(ids, start, legs, done_at)
        if plan is None or not self.tries:
            return plan
        truck = {b: self.tasks[b]["truck"] for b in ids if b in self.tasks}
        free = {b: self.to_go(legs[b][:done_at[b]]).get(start[b], 999) for b in truck}

        def score(plan):
            """Per truck when its last robot is done, and the robot that is held up most on the way there."""
            late, worst = {}, None
            seen = []
            for b, tid in truck.items():
                p = plan[b]
                k = sum(a for _, _, a in p)
                n = next((s for s, x in enumerate(p) if k >= done_at[b] and sum(a for _, _, a in p[:s + 1]) == k), len(p))
                f = n if k >= done_at[b] else len(p) + self.to_go(legs[b][k:done_at[b]]).get(p[-1][1], 999)
                late.setdefault(tid, []).append((f, f - free[b], b))
                if f > free[b]:
                    seen.append(b)
            total = 0.0
            for tid, xs in late.items():
                w = 1.0 if prio.get(tid, (2, 0))[0] == 0 else 0.3
                f, d, b = max(xs)
                total += w * (f + 0.1 * sum(x[0] for x in xs) / len(xs))
                if d > 0 and (worst is None or w * d > worst[0]) and b not in moved:
                    worst = (w * d, b)
            return total, worst, seen
        moved = set()
        best, worst, held = score(plan)
        for _ in range(self.tries):
            if worst is None:
                break
            b = worst[1]
            moved.add(b)
            ids2 = [b] + [x for x in ids if x != b]
            p2 = self.together(ids2, start, legs, done_at)
            if p2 is None:
                _, worst, _ = score(plan)
                continue
            s2, w2, h2 = score(p2)
            if s2 < best - 1e-9:
                best, plan, ids, worst, held = s2, p2, ids2, w2, h2
            else:
                _, worst, _ = score(plan)
        rnd = random.Random(seed)
        for _ in range(self.shuffles):
            if not held:
                break
            ids2 = list(ids)
            b = rnd.choice(held)
            i = ids2.index(b)
            ids2.insert(rnd.randrange(i) if i else 0, ids2.pop(i))
            p2 = self.together(ids2, start, legs, done_at)
            if p2 is None:
                continue
            s2, _, h2 = score(p2)
            if s2 <= best + 1e-9:
                best, plan, ids, held = s2, p2, ids2, h2
        return plan

    def together(self, ids, start, legs, done_at):
        ids = list(ids)
        for _ in range(self.retries):
            at = [{} for _ in range(self.look + 1)]      # step -> cell -> robots there at that moment
            plan, stuck = {}, None
            for bid in ids:
                p = self.walk(bid, start, legs[bid], done_at[bid], at)
                if p is None:
                    stuck = bid
                    break
                plan[bid] = p
                for s, (a, b, _) in enumerate(p):
                    at[s].setdefault(a, []).append(bid)
                at[len(p)].setdefault(p[-1][1], []).append(bid)
            if stuck is None:
                return plan
            ids.remove(stuck)
            ids.insert(0, stuck)
        return None

    def walk(self, bid, start, legs, done_at, at):
        shop, spawn, look = self.shop, self.shop.spawn, self.look
        h = [self.to_go(legs[k:]) for k in range(len(legs))]
        first = {c: b for b, c in start.items() if b > bid and c != spawn}     # still standing there when we move
        s0 = (0, start[bid], 0)
        best, prev = {s0: 0.0}, {}
        q = [(h[0].get(start[bid], 999), 0, start[bid], 0)]
        end = None
        while q:
            f, nt, cell, k = heapq.heappop(q)
            t = -nt
            key = (t, cell, k)
            if key in prev and prev[key][2]:
                continue
            if key in prev:
                prev[key][2] = True
            if t >= look or (k >= done_at and t >= 2):
                end = key
                break
            g = best[key]
            here = at[t].get(cell, ())
            x, y = cell
            opts = []
            if cell in h[k] and k < len(legs) - 1 and cell in self.leg_set(legs[k]):
                opts.append((cell, k + 1, 1.0))
            opts.append((cell, k, 1.0))
            for dx, dy in MOVES.values():
                c = (x + dx, y + dy)
                if shop.free(c):
                    opts.append((c, k, 1.001))
            nxt = at[t + 1]
            for c, k2, cost in opts:
                if c != spawn:
                    if nxt.get(c):
                        continue
                    if c != cell and (any(o > bid for o in at[t].get(c, ())) or (t == 0 and c in first)):
                        continue
                if cell != spawn and any(o < bid and o not in here for o in nxt.get(cell, ())):
                    continue             # a lower id steps onto our cell before we have left it
                n2 = (t + 1, c, k2)
                g2 = g + cost
                if g2 < best.get(n2, 1e9):
                    best[n2] = g2
                    prev[n2] = [key, k2 != k, False]
                    heapq.heappush(q, (g2 + h[k2].get(c, 999), -(t + 1), c, k2))
        if end is None:
            return None
        path = []
        while end != s0:
            before, act, _ = prev[end]
            path.append((before[1], end[1], act))
            end = before
        path.reverse()
        return path

    def leg_set(self, leg):
        v = self.leg_sets.get(leg)
        if v is None:
            v = self.leg_sets[leg] = frozenset(leg)
        return v

    def floor_greedy(self, tick, bots, tmap, need, prio):
        """Move everybody with priority inheritance: a robot in the way of a more urgent one is
        pushed on, and a step is only taken when the whole chain works out. Robots act in id
        order within a step, so a cell can be entered at once only if a lower id leaves it."""
        shop, spawn = self.shop, self.shop.spawn
        cells_of = {iid: tuple(c) for lst in shop.by_type.values() for iid, c in lst}
        pos = {bid: tuple(b["position"]) for bid, b in bots.items()}
        inv = {bid: list(b["inventory"]) for bid, b in bots.items()}
        left_need = {tid: Counter(c) for tid, c in need.items()}
        acts = []
        for _ in range(self.rules.get("bot_actions_per_tick", 2)):
            legs, order, chosen, nxt, taken = {}, [], {}, {}, {}
            for bid in sorted(bots):
                task = self.tasks.get(bid)
                if task and len(inv[bid]) >= 3:
                    task["picks"] = []
                if task and not task["picks"] and not any(left_need.get(task["truck"], {}).get(x, 0) > 0 for x in inv[bid]):
                    del self.tasks[bid]
                    task = None
                p = pos[bid]
                if not task:
                    legs[bid] = (self.park_key,)
                    order.append(((3, 0), 0, bid))
                    continue
                tid = task["truck"]
                legs[bid] = tuple(cells_of[i] for i, _ in task["picks"]) + (tuple(shop.bays[tid]),)
                order.append((prio.get(tid, (2, 0)), self.to_go(legs[bid]).get(p, 999), bid))
                docked = tid in tmap and tmap[tid]["status"] == "docked"
                if p in legs[bid][0] and (task["picks"] or docked):
                    if task["picks"]:
                        iid, tp = task["picks"].pop(0)
                        chosen[bid] = {"bot": bid, "action": "pick_up", "item_id": iid}
                        inv[bid].append(tp)
                    else:
                        chosen[bid] = {"bot": bid, "action": "load", "truck": tid}
                        useful = left_need.get(tid, Counter())
                        rest = []
                        for x in inv[bid]:
                            if useful[x] > 0:
                                useful[x] -= 1
                            else:
                                rest.append(x)
                        inv[bid] = rest
                        del self.tasks[bid]
                    nxt[bid] = p
                    taken[p] = bid
            at = {p: b for b, p in pos.items() if p != spawn}

            def settle(i, pusher):
                """Choose robot i's next cell; True if it leaves the cell it is on."""
                a, far = pos[i], self.to_go(legs[i])
                near = [(x, y) for x, y in ((a[0] + dx, a[1] + dy) for dx, dy in MOVES.values()) if shop.free((x, y))]
                opts = sorted([a] + near, key=lambda c: (far.get(c, 999), c != a and c in at, (c[0] * 7 + c[1] * 3 + i + tick) % 5))
                nxt[i] = a
                later = None
                for c in opts:
                    if c == a:
                        if pusher is not None or a in taken:
                            continue
                        break
                    if c != spawn:
                        if c in taken or (pusher is not None and c == pos[pusher]):
                            continue
                        o = at.get(c)
                        if o is not None:
                            if o > i:
                                # It moves after us: ask it to clear out, and follow in the next step.
                                if o not in nxt and later is None:
                                    later = o
                                if pusher is None and a not in taken:
                                    break
                                continue
                            if o in nxt:
                                if nxt[o] == c:
                                    continue
                            else:
                                taken[c] = i
                                if not settle(o, i):
                                    taken[c] = o
                                    continue
                        taken[c] = i
                    nxt[i] = c
                    return True
                if a != spawn:
                    taken[a] = i
                if later is not None and later not in nxt:
                    settle(later, i)
                return False

            for _, _, bid in sorted(order):
                if bid not in nxt:
                    settle(bid, None)
            for bid in sorted(bots):
                p, c = pos[bid], nxt[bid]
                if bid in chosen:
                    acts.append(chosen[bid])
                elif c == p or (c != spawn and any(q == c for b, q in pos.items() if b != bid)):
                    acts.append({"bot": bid, "action": "wait"})
                else:
                    acts.append({"bot": bid, "action": NAMES[(c[0] - p[0], c[1] - p[1])]})
                    pos[bid] = c
        return acts


class Fleets:
    """What every player's trucks do, from the public truck status. Used by Diag only, never by the policy."""

    def __init__(self):
        self.now = {}                  # (player, truck) -> (docked?, since tick)
        self.first = {}                # player -> first departure tick of each truck
        self.dock = {}                 # player -> ticks at the dock between two trips
        self.out = {}                  # player -> ticks from departure to return

    def update(self, st):
        tick = st["tick"]
        for t in st["trucks"]:
            pid, key, docked = t["owner"], (t["owner"], t["id"]), t["status"] == "docked"
            was = self.now.get(key)
            if was is not None and was[0] == docked:
                continue
            self.now[key] = (docked, tick)
            if was is None:
                self.first.setdefault(pid, {})
            elif docked:
                self.out.setdefault(pid, []).append(tick - was[1])
            elif t["id"] not in self.first[pid]:
                self.first[pid][t["id"]] = tick
            else:
                self.dock.setdefault(pid, []).append(tick - was[1])

    def report(self, results, me, curve):
        def avg(xs):
            return f"{sum(xs) / len(xs):.1f}" if xs else "-"
        for r in results:
            pid = r["id"]
            first, dock = sorted(self.first.get(pid, {}).values()), self.dock.get(pid, [])
            trips = len(first) + len(dock)
            sc = [0] + [curve[t].get(pid, 0) for t in (150, 300, 450) if t in curve] + [r["score"]]
            name = " ".join(str(r.get("name")).split())
            log(f"DIAG fleet #{r.get('placement')} {name}{' (us)' if pid == me else ''}: {r['score']} points, {r['delivered']} delivered,"
                f" {trips} trips, {r['delivered'] / trips if trips else 0:.2f} per trip, dock {avg(dock)} ticks, out {avg(self.out.get(pid, []))} ticks,"
                f" first departures {'/'.join(map(str, first)) or '-'}, gained per 150 ticks {'/'.join(str(b - a) for a, b in zip(sc, sc[1:]))}")


class Stops:
    """Which orders each player delivers, worked out from what the game shows everybody. An order leaves the list when
    it is claimed. When a player's score goes up, the delivered orders are the claimed ones that player's trucks can have
    passed in that tick and whose rewards add up to exactly that. An estimate, used by Diag only, never by the policy."""
    LIMIT = 1500                       # search steps per player and tick, so that the time is bounded

    def __init__(self, start, roads):
        self.roads = roads             # read only
        self.homes = dict(start.get("shops") or {})
        self.far = {}                  # player -> free-flow seconds from their shop to every node
        self.open, self.gone = {}, {}  # order id -> (node, reward, expires or claim tick), while open / once claimed
        self.ours = set()
        self.me = start["you"]
        self.trip = {}                 # (player, truck) -> [back at the shop, departure or None, last stop, last status, last place]
        self.reach = {}                # node -> (seconds to the nodes close after it, seconds from the nodes close before it)
        self.score, self.rush = {}, False
        self.seen = {}                 # player -> [(node, metres from the last stop, claim to departure or None if unsure, claimed on the way home, order id)]

    def around(self, node):
        """Free-flow driving seconds from the node (10 s, the truck stands still the other 10) and to it (20 s)."""
        if node not in self.reach:
            both = []
            for adj, most in ((self.roads.fwd, 11), (self.roads.rev, 21)):
                dist, q = {node: 0.0}, [(0.0, node)]
                while q:
                    c, n = heapq.heappop(q)
                    if c > dist[n]:
                        continue
                    for b, s in adj.get(n, ()):
                        if c + s < min(most, dist.get(b, 1e9)):
                            dist[b] = c + s
                            heapq.heappush(q, (c + s, b))
                both.append(dist)
            self.reach[node] = both
        return self.reach[node]

    def passed(self, node, old, new):
        """Seconds since the truck can have left the customer, or None if it cannot have been there in this tick."""
        after, before = self.around(node)
        if (old[1][1] if old[1] else old[0]) not in before and not (old[1] and old[1][0] == node):
            return None
        a = new[1][0] if new[1] else new[0]
        if a in after:
            secs = after[a] + (new[2] * self.roads.base.get(tuple(new[1]), 0) if new[1] else 0)
            return secs if secs <= 11 else None
        return None

    def update(self, st):
        tick, rush, scores = st["tick"], bool(st.get("rush_hour")), st["scores"]
        now = {o["id"]: (o["node"], o["reward"], o["expires_tick"]) for o in st["orders"] if o["status"] == "open"}
        mine = {o["id"] for o in st["orders"] if o["status"] != "open"}
        for oid, o in self.open.items():
            if oid not in now and (oid in mine or tick < o[2]):
                self.gone[oid] = o[:2] + (tick - 1,)
                if oid in mine:
                    self.ours.add(oid)
        for oid in [oid for oid in now if oid in self.gone]:   # handed back
            del self.gone[oid]
        self.open = now
        near = {}                      # player -> [(truck, [(seconds since it was there, order id)])]
        for t in st["trucks"]:
            pid, key = t["owner"], (t["owner"], t["id"])
            place = (t["node"], t["edge"], t["progress"])
            trip = self.trip.setdefault(key, [0, None, None, "docked", place])
            was, old, trip[3], trip[4] = trip[3], trip[4], t["status"], place
            if t["status"] == "docked":
                if was != "docked":
                    self.trip[key] = [tick, None, None, "docked", place]
                continue
            if was == "docked":
                trip[1] = tick
            if was != "returning" and scores.get(pid, 0) > self.score.get(pid, 0) - 5:
                found = []
                for oid, o in self.gone.items():
                    if o[2] < trip[1] - 1 and (oid in self.ours) == (pid == self.me):
                        secs = self.passed(o[0], old, place)
                        if secs is not None:
                            found.append((secs, oid))
                if found:
                    near.setdefault(pid, []).append((key, sorted(found)[:4]))
        for pid, trucks in near.items():
            trucks = [(key, [f for f in found if f[1] in self.gone]) for key, found in trucks]
            for key, oid in self.explain(scores[pid] - self.score.get(pid, 0), trucks, {rush, self.rush}):
                node, _, claim = self.gone.pop(oid)
                sure = all(o[0] != node for o in self.gone.values())   # several orders at one address look the same
                trip = self.trip[key]
                leg = self.roads.hav(trip[2], node) if trip[2] is not None else None
                self.seen.setdefault(pid, []).append((node, leg, trip[1] - 1 - claim if sure else None, claim < trip[0], oid))
                trip[2] = node
        self.score, self.rush = dict(scores), rush
        # One shop per tick, late in the match and after our reply: a search over the map takes some hundredths of a second.
        if tick >= 300 and len(self.far) < len(self.homes):
            pid = next(p for p in self.homes if p not in self.far)
            self.far[pid] = self.roads._dijkstra(self.homes[pid])

    def explain(self, gain, trucks, rushes):
        """The most likely [(truck, order id)] whose points add up to gain: on time and close by first."""
        best, steps = [1e9, []], [0]

        def points(oid, most):
            out = {}
            for late in range(most + 1):
                p = math.floor(self.gone[oid][1] * max(0.0, 1 - 0.05 * late))
                for r in rushes:
                    out.setdefault(p + (math.floor(p * 0.2) if r else 0), late)
            return out

        def go(i, left, cost, used):
            steps[0] += 1
            if cost >= best[0] or steps[0] > self.LIMIT:
                return
            if left == 0 and used:
                best[:] = [cost, used]
                return
            if i == len(trucks) or left <= 0:
                return
            key, found = trucks[i]
            go(i + 1, left, cost, used)
            for m, oid in found:
                if any(o == oid for _, o in used):
                    continue
                for p, late in worth[oid].items():
                    if 0 < p <= left:
                        c = cost + 1 + late + m / 10
                        go(i + 1, left - p, c, used + [(key, oid)])
                        if sum(k == key for k, _ in used) == 0:   # two customers next to each other in one tick
                            go(i, left - p, c + 1, used + [(key, oid)])

        for most, fee in ((0, 0), (2, 0), (0, 5), (0, 10), (19, 0)):   # on time first; an order handed back costs 5 points
            worth = {oid: points(oid, most) for _, found in trucks for _, oid in found}
            steps[0] = 0
            go(0, gain + fee, 0.0, [])
            if best[1]:
                break
        return best[1]

    def report(self, results, me):
        for r in results:
            pid = r["id"]
            rows, far = self.seen.get(pid), self.far.get(pid)
            if not rows or not far:
                continue
            n, secs = len(rows), [far.get(row[0], 1e9) for row in rows]
            legs = sorted(row[1] for row in rows if row[1] is not None)
            sure = [row for row in rows if row[2] is not None]
            k = len(sure) or 1
            name = " ".join(str(r.get("name")).split())
            log(f"DIAG stops #{r.get('placement')} {name}{' (us)' if pid == me else ''}: {n} of {r['delivered']} deliveries seen,"
                f" from their shop <200s {100 * sum(s < 200 for s in secs) / n:.0f}% 200-400s {100 * sum(200 <= s < 400 for s in secs) / n:.0f}%"
                f" >400s {100 * sum(s >= 400 for s in secs) / n:.0f}%,"
                f" next stop {f'{legs[len(legs) // 2]:.0f}' if legs else '-'} m away (median), claim to departure ~{sum(row[2] for row in sure) / k:.1f} ticks,"
                f" claimed on the way home ~{100 * sum(row[3] for row in sure) / k:.0f}%")


class Lost:
    """Where the nearest rival truck that could claim stood when we lost a contested order. The game never says who won,
    so this is an estimate: free-flow driving time, without traffic. Used by Diag only, never by the policy."""
    QUEUE = 10                         # one order is looked up per tick, two while more than this wait: the time is bounded

    def __init__(self, roads, me):
        self.roads, self.me = roads, me   # read only
        self.sent = {}                 # our claims sent last tick: order -> (node, our truck)
        self.before = (0, [])          # tick and trucks that those claims were decided on
        self.todo, self.rows = [], []  # lost orders to look up / (tick, dock|home|none, seconds ahead of our truck)

    def near(self, node, trucks, ours):
        """(seconds our truck needs to the order, {(player, truck): seconds} for the rivals that are not clearly slower)."""
        ends, rivals = {}, {}
        for t in trucks:
            a, extra = t["node"], 0.0
            if t["edge"]:
                a, extra = t["edge"][1], (1 - t["progress"]) * self.roads.base.get(tuple(t["edge"]), 0.0)
            if t["owner"] != self.me and t["status"] in ("docked", "returning") or (t["owner"], t["id"]) == (self.me, ours):
                ends.setdefault(a, []).append(((t["owner"], t["id"]), extra))
        mine, dist, done, q = None, {node: 0.0}, set(), [(0.0, node)]
        while q:
            c, n = heapq.heappop(q)
            if n in done:
                continue
            if mine is not None and c > mine + 30:
                break
            done.add(n)
            for key, extra in ends.get(n, ()):
                if key[0] == self.me:
                    mine = c + extra
                else:
                    rivals[key] = c + extra
            for b, s in self.roads.rev.get(n, ()):
                if c + s < dist.get(b, 1e18):
                    dist[b] = c + s
                    heapq.heappush(q, (c + s, b))
        return mine, rivals

    def update(self, st, reply):
        if self.sent:
            there = {o["id"] for o in st["orders"] if o["status"] == "open" or o.get("by") == self.me}
            self.todo += [(*self.before, *claim) for oid, claim in self.sent.items() if oid not in there]
        now = 2 if len(self.todo) > self.QUEUE else 1
        for tick, trucks, node, ours in self.todo[:now]:
            status = {(t["owner"], t["id"]): t["status"] for t in trucks}
            mine, rivals = self.near(node, trucks, ours)
            if mine is not None:
                best = min(rivals, key=lambda k: (rivals[k], k), default=None)
                self.rows.append((tick, "none" if best is None else "dock" if status[best] == "docked" else "home",
                                  None if best is None else mine - rivals[best]))
        del self.todo[:now]
        nodes = {o["id"]: o["node"] for o in st["orders"] if o["status"] == "open"}
        self.sent = {a["order"]: (nodes[a["order"]], a["truck"]) for a in (reply or {}).get("actions", [])
                     if a.get("type") == "claim" and a.get("order") in nodes}
        self.before = (st["tick"], st["trucks"])

    def report(self):
        def line(rows):
            lead = sorted(r[2] for r in rows if r[2] is not None)
            kinds = Counter(r[1] for r in rows)
            return (f"{len(rows)} lost, dock {kinds['dock']} home {kinds['home']} none {kinds['none']},"
                    f" ahead by {f'{lead[len(lead) // 2]:.0f}' if lead else '-'} s")
        if not self.rows:
            return
        late = f" ({len(self.todo)} more not looked up)" if self.todo else ""
        log(f"DIAG lost claims, nearest rival truck that could claim (estimate, median seconds ahead of our truck): {line(self.rows)}{late}")
        wins = {}
        for r in self.rows:
            wins.setdefault(r[0] // 30, []).append(r)
        log("DIAG lost claims per 30 ticks: " + "  ".join(f"t{30 * w}: {line(rows)}" for w, rows in sorted(wins.items())))


class Diag:
    """Read-only match statistics, printed to stderr at game over. Never affects play:
    it runs after each reply is sent, and any error just switches it off."""
    BUCKETS = (200, 400, 700)          # free-flow seconds from our shop

    def __init__(self, start, roads=None):
        self.me = start["you"]
        self.open = {}                 # order id -> (released_tick, drive_seconds) while open
        self.fate = Counter()          # (bucket, ours|rival|expired)
        self.rival_age = []            # ticks from release to a rival claim
        self.our_age = []              # ticks from release to our claim
        self.claimed = {}              # our claims sent last tick: order -> age
        self.lost = Counter()          # bucket of contested losses
        self.lost_age = Counter()      # release age of contested losses (0, 1, 2+)
        self.truck = Counter()         # truck-ticks per state
        self.trips = []                # orders per dispatched trip
        self.scores = {}
        self.expires = {}              # order id -> expires_tick
        self.names = start.get("player_names") or {}
        town = start.get("town") or {}
        self.town = (town.get("id") or town.get("name") or "?") if isinstance(town, dict) else str(town)
        self.n_players = len(start.get("players") or self.names or [])
        self.curve = {}                # tick -> {player id: score}, every 30 ticks
        self.win = Counter()           # (30-tick window, truck state) -> truck-ticks
        self.stay = {}                 # truck id -> [arrival, last new order, all picked]
        self.stays = []                # finished dock stays: (arrival, last new order, all picked, departure)
        self.fleets = Fleets()         # the same for every player, from what the game shows of their trucks
        try:
            self.stops = Stops(start, roads) if roads is not None else None   # and where they deliver
        except Exception:
            self.stops = None
        self.lead = Lost(roads, self.me) if roads is not None else None   # who stood closer when we lost an order
        self.sites = {}                # player id -> (shop site id, home node): the site explains most of the spread between equal bots
        try:
            site_of = {s["node"]: s.get("id", "?") for s in (start.get("map") or {}).get("shops") or [] if isinstance(s, dict) and "node" in s}
            self.sites = {pid: (site_of.get(node, "?"), node) for pid, node in (start.get("shops") or {}).items()}
        except Exception:
            self.sites = {}

    def bucket(self, secs):
        return sum(secs >= b for b in self.BUCKETS)

    def update(self, st, reply):
        tick = st["tick"]
        mine = {o["id"] for o in st["orders"] if o.get("by") == self.me}
        now_open = {o["id"]: o for o in st["orders"] if o["status"] == "open"}
        for oid, (rel, secs) in list(self.open.items()):
            if oid in now_open:
                continue
            b = self.bucket(secs)
            if oid in mine:
                self.fate[b, "ours"] += 1
            elif tick >= self.expires.get(oid, 1e9):
                self.fate[b, "expired"] += 1
            else:
                self.fate[b, "rival"] += 1
                self.rival_age.append(tick - 1 - rel)
            del self.open[oid]
        for oid, o in now_open.items():
            if oid not in self.open:
                self.open[oid] = (o["released_tick"], o.get("drive_seconds") or 1e9)
                self.expires[oid] = o["expires_tick"]
        lost_now = sum(r.get("reason", "").startswith("Contested") for r in st.get("rejected") or [])
        if self.claimed:
            won = {oid for oid in self.claimed if oid in mine}
            for oid, (age, secs) in self.claimed.items():
                if oid in won:
                    self.our_age.append(age)
                elif oid not in now_open:
                    self.lost[self.bucket(secs)] += 1
                    self.lost_age[min(age, 2)] += 1
        self.lost_reported = getattr(self, "lost_reported", 0) + lost_now
        self.claimed = {}
        orders = {o["id"]: o for o in st["orders"]}
        for a in (reply or {}).get("actions", []):
            if a.get("type") == "claim" and a.get("order") in now_open:
                o = now_open[a["order"]]
                self.claimed[a["order"]] = (tick - o["released_tick"], o.get("drive_seconds") or 1e9)
            elif a.get("type") == "dispatch":
                self.trips.append(len(a.get("stops", [])))
        for t in st["trucks"]:
            if t["owner"] != self.me:
                continue
            if t["status"] == "docked":
                q = [orders[o] for o in t["queue"] if o in orders]
                if not q:
                    s = "docked_empty"
                elif all(o.get("ready_at_tick") is not None for o in q):
                    s = "docked_ready"
                else:
                    s = "docked_loading"
            else:
                s = "returning" if t.get("returning") else "out"
            self.truck[s] += 1
            self.win[tick // 30, s] += 1
            e = self.stay.get(t["id"])
            if t["status"] == "docked":
                if e is None:
                    e = self.stay[t["id"]] = [tick, tick, None, set(t["queue"])]
                new = set(t["queue"]) - e[3]
                if new:
                    e[1], e[2] = tick, None
                    e[3] |= new
                if e[2] is None and s == "docked_ready":
                    e[2] = tick
            elif e is not None:
                self.stays.append((e[0], e[1], e[2] if e[2] is not None else tick, tick))
                del self.stay[t["id"]]
        if tick % 30 == 29:
            self.curve[tick + 1] = dict(st.get("scores") or {})
        if tick % 150 == 149 or tick in (59, 99):
            sc = st.get("scores") or {}
            top = max((v for k, v in sc.items() if k != self.me), default=0)
            self.scores[tick + 1] = (sc.get(self.me, 0), top)
        if self.fleets is not None:
            try:
                self.fleets.update(st)
            except Exception as exc:  # keep the other statistics
                log(f"DIAG fleets off: {exc!r}")
                self.fleets = None
        if self.lead is not None:
            try:
                t0 = time.perf_counter()
                self.lead.update(st, reply)
                if time.perf_counter() - t0 > 0.3:   # never let logging delay the next tick
                    raise TimeoutError(f"{time.perf_counter() - t0:.2f} s in tick {tick}")
            except Exception as exc:
                log(f"DIAG lost claims off: {exc!r}")
                self.lead = None
        if self.stops is not None:
            try:
                t0 = time.perf_counter()
                self.stops.update(st)
                if time.perf_counter() - t0 > 0.3:   # normally below 0.03 s: never let logging delay the next tick
                    raise TimeoutError(f"{time.perf_counter() - t0:.2f} s in tick {tick}")
            except Exception as exc:
                log(f"DIAG stops off: {exc!r}")
                self.stops = None

    def report(self, msg):
        def med(xs):
            return sorted(xs)[len(xs) // 2] if xs else None
        names = ["<200s", "200-400s", "400-700s", ">700s"]
        log("DIAG ---- match statistics (read-only, no effect on play) ----")
        log(f"DIAG town: {self.town} ({self.n_players} players)")
        for b, n in enumerate(names):
            tot = sum(self.fate[b, k] for k in ("ours", "rival", "expired"))
            log(f"DIAG orders {n:>9}: {tot:4d} released  ours {self.fate[b, 'ours']:4d}  rival {self.fate[b, 'rival']:4d}"
                f"  expired {self.fate[b, 'expired']:4d}  contested lost {self.lost[b]:4d}")
        log(f"DIAG claim age (ticks after release): ours median {med(self.our_age)}, rival median {med(self.rival_age)};"
            f" rival claims at age 0: {sum(a <= 0 for a in self.rival_age)}/{len(self.rival_age)}")
        log(f"DIAG contested lost by our claim age: 0={self.lost_age[0]} 1={self.lost_age[1]} 2+={self.lost_age[2]}"
            f" (engine count {getattr(self, 'lost_reported', 0)})")
        tt = sum(self.truck.values()) or 1
        log("DIAG truck time: " + "  ".join(f"{k} {100 * v / tt:.0f}%" for k, v in sorted(self.truck.items())))
        if self.trips:
            log(f"DIAG trips {len(self.trips)}, orders per trip {sum(self.trips) / len(self.trips):.2f}")
        log("DIAG score vs best rival: " + "  ".join(f"t{k}: {a}/{b}" for k, (a, b) in sorted(self.scores.items())))
        self.curves()
        self.states()
        if self.lead is not None:
            try:
                self.lead.report()
            except Exception as exc:
                log(f"DIAG lost claims off: {exc!r}")
        self.done = True
        self.results(msg)

    def curves(self):
        """Our score against the final winner (or runner-up if we won) and our rank, every 30 ticks."""
        if not self.curve:
            return
        last = self.curve[max(self.curve)]
        rivals = sorted((k for k in last if k != self.me), key=lambda k: -last[k])
        if not rivals:
            return
        w = rivals[0]
        name = self.names.get(w, w)
        row, gap = [], []
        prev = (0, 0)
        for t in sorted(self.curve):
            sc = self.curve[t]
            a, b = sc.get(self.me, 0), sc.get(w, 0)
            rank = 1 + sum(v > a for k, v in sc.items() if k != self.me)
            row.append(f"t{t}: {a}/{b} #{rank}")
            if t % 150 == 0:
                gap.append(f"t{t - 150}-{t}: {a - prev[0]:+d}/{b - prev[1]:+d}")
                prev = (a, b)
        log(f"DIAG vs top rival {name}: " + "  ".join(row))
        log(f"DIAG gained per 150 ticks (ours/{name}): " + "  ".join(gap))

    def states(self):
        """Truck states per 30 ticks, and how long each dock stay took, to see what trucks do when the score stalls."""
        keys = ("docked_empty", "docked_loading", "docked_ready", "out", "returning")
        rows = []
        for w in sorted({w for w, _ in self.win}):
            tot = sum(self.win[w, k] for k in keys) or 1
            rows.append(f"t{30 * w}: " + "/".join(f"{100 * self.win[w, k] // tot}" for k in keys))
        log("DIAG truck states per 30 ticks, % empty/loading/ready/out/returning: " + "  ".join(rows))

        def avg(xs):
            return f"{sum(xs) / len(xs):.1f}" if xs else "-"
        for lo, hi in ((0, 150), (150, 300), (300, 450), (450, 600)):
            rs = [r for r in self.stays if lo <= r[0] < hi]
            log(f"DIAG dock stays t{lo}-{hi}: {len(rs)} stays, dwell {avg([r[3] - r[0] for r in rs])},"
                f" arrival->last claim {avg([r[1] - r[0] for r in rs])}, last claim->all picked {avg([r[2] - r[1] for r in rs])},"
                f" all picked->departure {avg([r[3] - r[2] for r in rs])}")

    def results(self, msg):
        res = msg.get("results") or []
        if res:
            log("DIAG results: " + "  ".join(f"{r.get('name')}: {r.get('delivered')} del/{r.get('onTime')} on time/{r.get('score')}" for r in res))
            if self.fleets is not None:
                self.fleets.report(res, self.me, self.curve)
            if self.sites:
                log(f"DIAG sites ({self.town}): " + "  ".join(
                    f"#{r.get('placement')} {' '.join(str(r.get('name')).split())}{' (us)' if r.get('id') == self.me else ''}:"
                    f" {self.sites.get(r.get('id'), ('?', '?'))[0]} (node {self.sites.get(r.get('id'), ('?', '?'))[1]})" for r in res))
            if self.stops is not None:     # last, so that an error here costs no other line
                self.stops.report(res, self.me)


def main():
    policy = None
    diag = None
    for line in sys.stdin:
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "match_start":
            policy = Policy(msg)
            try:
                diag = Diag(msg, policy.roads)
            except Exception:
                diag = None
        elif kind == "state":
            if policy is None:
                print(json.dumps({"tick": msg["tick"], "actions": []}), flush=True)
                continue
            try:
                reply = policy.act(msg)
            except Exception as exc:  # never miss a tick because of a bug
                import traceback
                traceback.print_exc(file=sys.stderr)
                reply = {"tick": msg["tick"], "actions": []}
            print(json.dumps(reply), flush=True)
            if diag is not None:
                try:
                    diag.update(msg, reply)
                    if msg["tick"] >= (msg.get("planned_ticks") or 600) - 1 and not getattr(diag, "done", False):
                        diag.report(msg)
                except Exception as exc:
                    log(f"DIAG off: {exc!r}")
                    diag = None
        elif kind == "game_over":
            if diag is not None:
                try:
                    if getattr(diag, "done", False):
                        diag.results(msg)
                    else:
                        diag.report(msg)
                except Exception as exc:
                    log(f"DIAG report failed: {exc!r}")
            break


if __name__ == "__main__":
    main()
