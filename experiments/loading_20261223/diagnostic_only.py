"""Grocerybot v2 AI: deadline-aware batching, traffic-aware routes, full-fleet picking.

Uses only the public match_start/state messages. Standard library only.
"""
import heapq
import json
import math
import sys
import threading
import time
from collections import Counter, deque

MOVES = {"move_up": (0, -1), "move_down": (0, 1), "move_left": (-1, 0), "move_right": (1, 0)}
TRUCK_FACTOR, TRUCK_MAX_KMH, DEFAULT_CAL = 1.15, 80, 1.28


def log(*a):
    print(*a, file=sys.stderr, flush=True)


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

    def field(self, targets, crowd, penalty=4):
        """Distance to targets where cells holding a robot cost extra (Dijkstra on the grid)."""
        dist = {t: 0 for t in targets}
        q = [(0, t) for t in targets]
        heapq.heapify(q)
        while q:
            c, (x, y) = heapq.heappop(q)
            if c > dist[(x, y)]:
                continue
            for dx, dy in MOVES.values():
                n = (x + dx, y + dy)
                if not self.free(n):
                    continue
                nc = c + 1 + (penalty if n in crowd else 0)
                if nc < dist.get(n, 1e9):
                    dist[n] = nc
                    heapq.heappush(q, (nc, n))
        return dist

    def step_toward(self, pos, targets, occupied, salt=0, field=None, stuck=0):
        if pos in targets:
            return "here"
        d = field if field is not None else self.dist_from(frozenset(targets))
        here = d.get(pos, 1e9)
        opts = []
        for i, (act, (dx, dy)) in enumerate(MOVES.items()):
            n = (pos[0] + dx, pos[1] + dy)
            if n in occupied or n not in d:
                continue
            opts.append((d[n], (i + salt) % 4, act))
        if not opts:
            return None
        opts.sort()
        if opts[0][0] < here:
            return opts[0][2]
        if stuck >= 3:
            return opts[(salt + stuck) % len(opts)][2]
        return None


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
        self.min_trip = 0.0
        self.idle_relief = 1.0
        self.max_cands = 40
        self.budget = 0.35
        self.margin = 4
        self.pick_eta = 12
        self.pick_rate = 3.0
        self.backlog = 0
        self.t0 = time.time()
        self.to_home = self.roads.tree(self.home, reverse=True)
        self.from_home = self.roads.tree(self.home)
        self.pre_per_tick = 4     # address trees per tick: deterministic, ~0.1 s
        self.dep_est = {}
        self.park_row = self.shop.h // 2
        sh = self.shop
        self.park_cells = [(x, y) for y in (sh.h - 2, sh.h - 3) for x in range(1, sh.w - 1) if sh.free((x, y)) and (x, y) != sh.spawn]
        self.progress = {}
        self.park_set = set(self.park_cells)
        self.stuck = Counter()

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
            elif not waiting and tick - max(orders[o]["ready_at_tick"] for o in ready) >= 5:
                go = True   # fully loaded for 5 ticks: more orders are unlikely to come soon enough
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
    def robots(self, st, trucks, orders, dispatched):
        shop = self.shop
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
        # 3. Robots with capacity take picks, most urgent truck first, nearest robot first.
        for tid in order_t:
            rem = remaining[tid]
            while +rem:
                cands = [bid for bid in free if len(bots[bid]["inventory"]) < 3]
                if not cands:
                    break
                types = [x for x, n in rem.items() if n > 0]
                best = None
                for bid in cands:
                    p = tuple(bots[bid]["position"])
                    for x in types:
                        for iid, cells in shop.by_type.get(x, ()):
                            d = min(abs(p[0] - c[0]) + abs(p[1] - c[1]) for c in cells)
                            if best is None or d < best[0]:
                                best = (d, bid)
                if best is None:
                    break
                bid = best[1]
                free.remove(bid)
                cur = tuple(bots[bid]["position"])
                cap = 3 - len(bots[bid]["inventory"])
                picks = []
                while cap > 0 and +rem:
                    pick = None
                    for x, n in rem.items():
                        if n <= 0:
                            continue
                        for iid, cells in shop.by_type.get(x, ()):
                            d = min(abs(cur[0] - c[0]) + abs(cur[1] - c[1]) for c in cells)
                            if pick is None or d < pick[0]:
                                pick = (d, iid, x, min(cells, key=lambda c: abs(cur[0] - c[0]) + abs(cur[1] - c[1])))
                    if pick is None:
                        break
                    picks.append((pick[1], pick[2]))
                    rem[pick[2]] -= 1
                    cap -= 1
                    cur = pick[3]
                self.tasks[bid] = {"truck": tid, "picks": picks}
        # Read-only snapshot of useful assignments before executing this tick.
        self._diag_task_counts = Counter(task["truck"] for task in self.tasks.values())
        self._diag_task_tick = tick
        # 4. Execute two action rounds.
        acts = []
        pos = {bid: tuple(b["position"]) for bid, b in bots.items()}
        inv = {bid: list(b["inventory"]) for bid, b in bots.items()}
        item_pos = {it["id"]: tuple(it["position"]) for it in shop.items}
        left_need = {tid: Counter(c) for tid, c in need.items()}
        start_pos = dict(pos)
        for rnd in range(self.rules.get("bot_actions_per_tick", 2)):
            before = len(acts)
            done_ids = {a["bot"] for a in acts}
            crowd = {p for p in pos.values() if p != shop.spawn}
            fields = {}

            def nav(bid, targets):
                targets = frozenset(targets)
                if targets not in fields:
                    fields[targets] = shop.field(targets, crowd)
                p = pos[bid]
                occ = {q for k, q in pos.items() if k != bid and q != shop.spawn}
                if p != start_pos[bid]:
                    occ.add(start_pos[bid])   # no stepping straight back in the same tick (livelock)
                here = fields[targets].get(p, 1e9)
                prog = self.progress.get(bid)
                if prog is None or prog[0] != targets or here < prog[1]:
                    self.progress[bid] = (targets, here, tick)
                elif tick - prog[2] >= 4:
                    self.stuck[bid] = max(self.stuck[bid], 3 + (tick - prog[2]))
                mv = shop.step_toward(p, targets, occ, bid + tick, fields[targets], self.stuck[bid])
                if mv and mv != "here":
                    self.move(acts, bid, mv, pos)
                    if fields[targets].get(pos[bid], 1e9) < here:
                        self.stuck[bid] = 0
                elif mv is None:
                    self.stuck[bid] += 1

            for bid in sorted(bots):
                occupied = {p for k, p in pos.items() if k != bid and p != shop.spawn}
                task = self.tasks.get(bid)
                p = pos[bid]
                if task:
                    tid = task["truck"]
                    if task["picks"] and len(inv[bid]) < 3:
                        iid, tp = task["picks"][0]
                        ipos = item_pos[iid]
                        if abs(p[0] - ipos[0]) + abs(p[1] - ipos[1]) == 1:
                            acts.append({"bot": bid, "action": "pick_up", "item_id": iid})
                            inv[bid].append(tp)
                            task["picks"].pop(0)
                            continue
                        cells = [(ipos[0] + dx, ipos[1] + dy) for dx, dy in MOVES.values()]
                        nav(bid, [c for c in cells if shop.free(c)])
                        continue
                    task["picks"] = []
                    cells = set(shop.bays[tid])
                    useful = left_need.get(tid, Counter())
                    if not any(useful[x] for x in inv[bid]):
                        del self.tasks[bid]
                        continue
                    if p in cells:
                        t = tmap.get(tid)
                        if t and t["status"] == "docked":
                            acts.append({"bot": bid, "action": "load", "truck": tid})
                            rest = []
                            for x in inv[bid]:
                                if useful[x] > 0:
                                    useful[x] -= 1
                                else:
                                    rest.append(x)
                            inv[bid] = rest
                            del self.tasks[bid]
                        continue
                    nav(bid, cells)
                    continue
                # Idle: park in the bottom rows, clear of the shelf aisles and the bays.
                if p not in self.park_set:
                    nav(bid, self.park_cells)
            if rnd == 0:
                have = {a["bot"] for a in acts}
                acts.extend({"bot": b, "action": "wait"} for b in sorted(bots) if b not in have)
        # Drop trailing waits (a bot whose only actions are waits needs none).
        last = {}
        for a in acts:
            last.setdefault(a["bot"], []).append(a)
        acts = [a for b in sorted(last) for a in last[b] if not all(x["action"] == "wait" for x in last[b])]
        return acts

    def move(self, acts, bid, mv, pos):
        dx, dy = MOVES[mv]
        p = pos[bid]
        pos[bid] = (p[0] + dx, p[1] + dy)
        acts.append({"bot": bid, "action": mv})


class QueueDiag:
    """Separate readiness/queue metrics. Uses only public observations and reply.
    A truck that was fully ready and then accepted new work is classified separately
    until its current queue is ready or leaves. Additional claims while already
    missing are counted separately because the categories are not causal proof.
    """
    def __init__(self, start):
        self.me = start["you"]
        self.prev = {}
        self.reopened = set()
        self.counts = Counter()
        self.early = Counter()
        self.pending_dispatch = []
        self.dispatch = []

    def update(self, st, reply, assigned):
        tick = st["tick"]
        orders = {o["id"]: o for o in st["orders"]}
        opens = sum(o["status"] == "open" for o in orders.values())
        rejected = {r["action"] for r in st.get("rejected") or []}
        for index, at, n, count in self.pending_dispatch:
            if index not in rejected:
                self.dispatch.append((at,n,count))
        self.pending_dispatch = []
        for index, act in enumerate((reply or {}).get("actions", [])):
            if act.get("type") == "dispatch":
                self.pending_dispatch.append((index,tick,len(act.get("stops", [])),opens))
        next_prev = {}
        for t in st["trucks"]:
            if t["owner"] != self.me:
                continue
            tid = t["id"]
            queue = set(t["queue"])
            missing = bool(queue) and any(orders[o].get("ready_at_tick") is None for o in queue)
            ready = bool(queue) and all(orders[o].get("ready_at_tick") is not None and orders[o]["ready_at_tick"] <= tick for o in queue)
            status = t["status"]
            next_prev[tid] = status, queue, missing, ready
            if status != "docked" or not queue or ready:
                self.reopened.discard(tid)
            if tid in self.prev:
                old_status, old_queue, old_missing, old_ready = self.prev[tid]
                new = queue - old_queue
                if new:
                    key = ("accepted_while_returning" if old_status != "docked" else
                           "accepted_when_empty" if not old_queue else
                           "accepted_after_ready" if old_ready else
                           "accepted_while_missing" if old_missing else "accepted_while_fixed_loading")
                    for c in (self.counts, self.early) if tick-1 < 60 else (self.counts,):
                        c[key] += len(new)
                        c["events_" + key] += 1
                    if old_status == status == "docked" and old_ready and not ready:
                        self.reopened.add(tid)
            if status == "docked" and missing:
                for c in (self.counts, self.early) if tick < 60 else (self.counts,):
                    c["docked_missing_total"] += 1
                    if tid in self.reopened:
                        c["missing_after_ready_new_claim"] += 1
                        c["after_ready_assigned_overlap" if assigned.get(tid) else "after_ready_no_assigned_overlap"] += 1
                    elif assigned.get(tid):
                        c["missing_with_assigned_robot"] += 1
                    else:
                        c["missing_no_assigned_robot"] += 1
            elif status == "docked" and queue and not ready:
                for c in (self.counts, self.early) if tick < 60 else (self.counts,):
                    c["fixed_loading"] += 1
        self.prev = next_prev

    def report(self):
        rows = self.dispatch
        def summarize(rows):
            return {"trips": len(rows),
                    "empty_slots": sum(5-n for _,n,_ in rows),
                    "underfilled_trips": sum(n < 5 for _,n,_ in rows),
                    "underfilled_with_open_orders": sum(n < 5 and o > 0 for _,n,o in rows),
                    "mean_open_orders": round(sum(o for _,_,o in rows)/max(1,len(rows)),2)}
        log("DIAG queue breakdown:", json.dumps(dict(self.counts), sort_keys=True))
        log("DIAG queue breakdown t0-59:", json.dumps(dict(self.early), sort_keys=True))
        log("DIAG dispatch context:", json.dumps(summarize(rows), sort_keys=True))
        log("DIAG dispatch context t0-59:", json.dumps(summarize([r for r in rows if r[0]<60]), sort_keys=True))


class Diag:
    """Read-only match statistics, printed to stderr at game over. Never affects play:
    it runs after each reply is sent, and any error just switches it off."""
    BUCKETS = (200, 400, 700)          # free-flow seconds from our shop

    def __init__(self, start):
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
        self.curve = {}                # tick -> {player id: score}, every 30 ticks
        self.queue_diag = QueueDiag(start)

    def bucket(self, secs):
        return sum(secs >= b for b in self.BUCKETS)

    def update(self, st, reply, policy=None):
        tick = st["tick"]
        if policy is not None and getattr(policy, "_diag_task_tick", None) == tick:
            try:
                self.queue_diag.update(st, reply, policy._diag_task_counts)
            except Exception as exc:
                log(f"DIAG queue skipped tick {tick}: {exc!r}")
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
        if tick % 30 == 29:
            self.curve[tick + 1] = dict(st.get("scores") or {})
        if tick % 150 == 149 or tick in (59, 99):
            sc = st.get("scores") or {}
            top = max((v for k, v in sc.items() if k != self.me), default=0)
            self.scores[tick + 1] = (sc.get(self.me, 0), top)

    def report(self, msg):
        def med(xs):
            return sorted(xs)[len(xs) // 2] if xs else None
        names = ["<200s", "200-400s", "400-700s", ">700s"]
        log("DIAG ---- match statistics (read-only, no effect on play) ----")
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
        self.queue_diag.report()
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

    def results(self, msg):
        res = msg.get("results") or []
        if res:
            log("DIAG results: " + "  ".join(f"{r.get('name')}: {r.get('delivered')} del/{r.get('onTime')} on time/{r.get('score')}" for r in res))


def main():
    policy = None
    diag = None
    for line in sys.stdin:
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "match_start":
            policy = Policy(msg)
            try:
                diag = Diag(msg)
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
                    diag.update(msg, reply, policy)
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
