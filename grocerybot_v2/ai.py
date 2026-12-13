"""Grocery Bot v2 AI, first full-fleet version.

Uses all 5 trucks and 20 shop robots:
  * claims batches of nearby orders per truck (greedy value-per-time),
  * robots fetch the missing items of every queued order and load at the bay,
  * trucks leave when everything is loaded, with the best stop order,
  * trucks are sent on fast time-dependent routes (traffic, rush hour, lights).
Standard library only. Diagnostics go to stderr.
"""
import hashlib
import heapq
import itertools
import json
import math
import sys
from collections import Counter, deque

MOVES = {"move_up": (0, -1), "move_down": (0, 1), "move_left": (-1, 0), "move_right": (1, 0)}
INF = float("inf")

PARAMS = {
    "batch_max": 5,        # orders per trip
    "lam": 1.0,            # points per tick of truck cycle time that a batch has to earn
    "cong": 1.45,          # multiplier on free-flow drive times when planning
    "dwell_ticks": 4,     # estimated pick + load time before a docked truck can leave
    "end_margin": 6,       # ticks of slack before the end of the match
    "claim_pool": 14,      # candidate orders considered per truck
    "pre_eta": 30,         # robots start picking for a truck this many ticks before it docks
    "plan_eta": 100,        # orders are planned for a truck up to this many ticks before it docks
    "stock_cap": 24,
    "bay_eta": 4,
    "horizon": 10,
    "still_ticks": 3,
    "stall_ticks": 5,      # no loading for this many ticks while trucks wait -> shake robots loose
    "shake_ticks": 3,       # most items robots hold for trucks that are not docked yet
}


def stable_int(*parts):
    return int.from_bytes(hashlib.sha256(":".join(map(str, parts)).encode()).digest()[:8], "big")


class Net:
    """The road graph with the engine's truck speed model, signals and crossings."""

    def __init__(self, mp, rules):
        nodes = mp["nodes"]
        self.ids = [r[0] for r in nodes]
        self.ix = {nid: i for i, nid in enumerate(self.ids)}
        n = len(self.ids)
        cal = (mp.get("town") or {}).get("calibration", {}).get("car_calibration", 1.28)
        self.adj = [[] for _ in range(n)]
        self.edge = {}
        for a, b, length, limit, _kind in mp["edges"]:
            mps = min(limit, 80) / 3.6 / (cal * 1.15)
            ia, ib = self.ix[a], self.ix[b]
            self.adj[ia].append((ib, length, mps))
            self.edge[(ia, ib)] = (length, mps)
        sig, cro, stp = set(mp.get("signals", [])), set(mp.get("crossings", [])), set(mp.get("stops", []))
        self.waits = {}
        for nid in sig | cro | stp:
            self.waits[self.ix[nid]] = (stable_int(nid) % 60 if nid in sig else None,
                                        stable_int(nid) % 50 if nid in cro else None,
                                        2 if nid in stp else 0)
        self.trees = {}
        self.field_key = None
        self.field = {}

    def wait(self, node, seconds):
        rule = self.waits.get(node)
        if rule is None:
            return 0
        signal, crossing, stop = rule
        if signal is not None:
            phase = (seconds + signal) % 60
            if phase >= 32:
                return 60 - phase
        if crossing is not None:
            phase = (seconds + crossing) % 50
            if phase < 7:
                return 7 - phase
        return stop

    def tree(self, src):
        """Free-flow seconds from src to every node (cached, ignores lights)."""
        t = self.trees.get(src)
        if t is None:
            n = len(self.adj)
            d = [INF] * n
            d[src] = 0.0
            q = [(0.0, src)]
            pop, push = heapq.heappop, heapq.heappush
            adj = self.adj
            while q:
                c, u = pop(q)
                if c > d[u]:
                    continue
                for v, length, mps in adj[u]:
                    nc = c + length / mps
                    if nc < d[v]:
                        d[v] = nc
                        push(q, (nc, v))
            self.trees[src] = t = d
        return t

    def set_field(self, key, slow_edges):
        if key != self.field_key:
            self.field_key = key
            ix = self.ix
            self.field = {(ix[a], ix[b]): f for a, b, f in slow_edges}

    def route(self, src, dst, t0, closed=()):
        """Fastest path under the current traffic field and lights, leaving src at game second t0."""
        if src == dst:
            return [src], t0
        field, waits = self.field, self.waits
        best = {src: t0}
        prev = {}
        q = [(t0, src)]
        pop, push = heapq.heappop, heapq.heappush
        adj, wait = self.adj, self.wait
        while q:
            t, u = pop(q)
            if t > best[u]:
                continue
            if u == dst:
                break
            dep = t + (wait(u, t) if u in waits else 0)
            for v, length, mps in adj[u]:
                if closed and (u, v) in closed:
                    continue
                nt = dep + length / (mps * field.get((u, v), 1.0))
                if nt < best.get(v, INF):
                    best[v] = nt
                    prev[v] = u
                    push(q, (nt, v))
        if dst not in prev:
            return None, INF
        path = [dst]
        while path[-1] != src:
            path.append(prev[path[-1]])
        path.reverse()
        return path, best[dst]


class Shop:
    def __init__(self, shop):
        self.w, self.h = shop["grid"]["width"], shop["grid"]["height"]
        self.items = shop["items"]
        self.blocked = {tuple(c) for c in shop["grid"]["walls"]} | {tuple(i["position"]) for i in self.items}
        self.spawn = tuple(shop["spawn"])
        self.bays = {b["truck"]: [tuple(c) for c in b["load_cells"]] for b in shop["bays"]}
        self.spots = {}      # type -> {cell: item id}
        for it in self.items:
            x, y = it["position"]
            for dx, dy in MOVES.values():
                c = (x + dx, y + dy)
                if self.free(c):
                    self.spots.setdefault(it["type"], {}).setdefault(c, it["id"])
        self._maps = {}

    def free(self, c):
        return 0 <= c[0] < self.w and 0 <= c[1] < self.h and c not in self.blocked

    def dmap(self, key, targets):
        m = self._maps.get(key)
        if m is None:
            m = {}
            q = deque()
            for t in targets:
                m[t] = 0
                q.append(t)
            while q:
                x, y = q.popleft()
                for dx, dy in MOVES.values():
                    c = (x + dx, y + dy)
                    if c not in m and self.free(c):
                        m[c] = m[(x, y)] + 1
                        q.append(c)
            self._maps[key] = m
        return m

    def to_type(self, typ):
        return self.dmap(("type", typ), self.spots[typ].keys())

    def to_bay(self, tid):
        return self.dmap(("bay", tid), self.bays[tid])

    def to_cell(self, cell):
        return self.dmap(("cell", cell), [cell])


class Bot:
    def __init__(self, start, params=None):
        self.p = dict(PARAMS)
        if params:
            self.p.update(params)
        self.me = start["you"]
        self.rules = start["rules"]
        self.tick_s = start["tick_seconds"]
        self.ticks = start["ticks"]
        self.net = Net(start["map"], self.rules)
        self.home = self.net.ix[start["home"]]
        self.shop = Shop(start["shop"])
        self.turns = self.rules.get("bot_actions_per_tick", 2)
        self.routed = {}
        self.parking = self._parking_cells()
        self.park_of = {}
        self.tasks = {}
        self.gaps = {}
        self.plans = {}
        self.claimed_at = {}
        self.stage_cells = {}
        self.bay_cells = {c for cells in self.shop.bays.values() for c in cells}
        self.goal = {}
        self.bay_assign = {}
        self.claimed_cells = set()
        self.still = {}
        self.last_pos = {}
        self.owned = {}
        self.runs = {}
        self.prog_val = None
        self.prog_tick = 0
        self.shake_until = -1

    def _parking_cells(self):
        s = self.shop
        cells = [(x, y) for y in (s.h - 2, s.h - 3) for x in range(1, s.w - 1) if s.free((x, y)) and (x, y) != s.spawn]
        cells.sort(key=lambda c: (c[1] != s.h - 2, c[0]))
        return cells or [s.spawn]

    # ---------------------------- order value model --------------------------------------
    def deadline(self, o):
        if o.get("deadline_tick") is not None:
            return o["deadline_tick"]
        r = self.rules
        metres = o.get("drive_metres", o["distance"])
        allow = math.ceil(metres / (r["allowance_kmh"] / 3.6) / self.tick_s)
        return o["released_tick"] + r["accept_grace_ticks"] + r["prep_base_ticks"] + r["prep_ticks_per_item"] * len(o["items_required"]) + allow

    def points(self, o, arrive_s):
        late = max(0.0, arrive_s - self.deadline(o) * self.tick_s)
        steps = int(late // (self.rules["late_step_ticks"] * self.tick_s))
        pts = math.floor(o["reward"] * max(0, 100 - steps * self.rules["late_step_percent"]) / 100)
        if self.in_rush(arrive_s):
            pts += math.floor(pts * self.rules["rush_bonus_percent"] / 100)
        return pts

    def in_rush(self, seconds):
        r = self.rules
        clock = r["clock_start"] + (r["day_end"] - r["clock_start"]) * seconds / (self.ticks * self.tick_s)
        return any(a <= clock < b for a, b in r["rush_hours"])

    def leg(self, a, b):
        return self.net.tree(a)[b] * self.p["cong"]

    def plan_stops(self, orders, t0):
        """Best stop order for orders leaving home at game second t0 -> (points, cycle seconds, ids)."""
        home = self.home
        dwell = self.rules["delivery_seconds"]
        nodes = [self.net.ix[o["node"]] for o in orders]
        best = None
        for perm in itertools.permutations(range(len(orders))):
            t, cur, pts = t0, home, 0
            for k in perm:
                t += self.leg(cur, nodes[k]) + dwell
                pts += self.points(orders[k], t)
                cur = nodes[k]
            end = t + self.leg(cur, home)
            key = (pts, -end)
            if best is None or key > best[0]:
                best = (key, perm, end)
        (pts, _), perm, end = best
        return pts, end - t0, [orders[k]["id"] for k in perm]

    # ---------------------------- per-tick entry -----------------------------------------
    def actions(self, st):
        if st.get("type") != "state":
            return []
        self.st = st
        self.tick = st["tick"]
        self.now = self.tick * self.tick_s
        self.orders = {o["id"]: o for o in st["orders"]}
        self.trucks = {t["id"]: t for t in st["trucks"] if t["owner"] == self.me}
        every = self.rules["traffic"]["every"]
        self.net.set_field((self.tick // every, st["rush_hour"]), st["traffic"]["slow_edges"])
        self.closed = {(self.net.ix[a], self.net.ix[b]) for ev in st["events"] for a, b in ev.get("edges", [])}
        for t in self.trucks.values():
            t["_q"] = [self.orders[o] for o in t["queue"] if o in self.orders]
            t["_eta"], t["_claim_eta"] = self.truck_eta(t)
        self.update_plans()
        out = self.truck_actions()
        robot = self.robot_actions()
        robot = self.stall_guard(robot)
        return out + robot

    def stall_guard(self, robot):
        """If no item has been loaded for a while although trucks wait, shake the robots loose."""
        st = self.st
        loaded = sum(len(o["items_delivered"]) for o in st["orders"] if o.get("by") == self.me)
        val = (loaded, sum(len(t["queue"]) for t in self.trucks.values()), sum(1 for t in self.trucks.values() if t["status"] != "docked"))
        if val != self.prog_val:
            self.prog_val, self.prog_tick = val, self.tick
        if not any(t["status"] == "docked" and t["queue"] for t in self.trucks.values()):
            self.prog_tick = self.tick
        if self.tick - self.prog_tick >= self.p["stall_ticks"] and self.tick > self.shake_until:
            self.shake_until = self.tick + self.p["shake_ticks"]
            self.prog_tick = self.tick
            self.runs = {}
            self.goal = {}
            self.bay_assign = {}
        if self.tick > self.shake_until:
            return robot
        dirs = [("move_down", 0, 1), ("move_left", -1, 0), ("move_right", 1, 0), ("move_up", 0, -1)]
        occ = {tuple(b["position"]) for b in st["bots"]}
        acts = []
        for b in sorted(st["bots"], key=lambda b: b["id"]):
            x, y = b["position"]
            for k in range(2):
                opts = [d for d in dirs if self.shop.free((x + d[1], y + d[2])) and (x + d[1], y + d[2]) not in occ]
                down = [d for d in opts if d[0] == "move_down"]
                if down and y <= 3:
                    d = down[0]
                elif opts:
                    d = opts[stable_int(self.tick, b["id"], k) % len(opts)]
                else:
                    acts.append({"bot": b["id"], "action": "wait"})
                    continue
                acts.append({"bot": b["id"], "action": d[0]})
                occ.discard((x, y)); x, y = x + d[1], y + d[2]; occ.add((x, y))
        return acts

    # ---------------------------- truck timing -------------------------------------------
    def truck_eta(self, t):
        """(ticks until docked, ticks until it can claim again) with free-flow estimates."""
        if t["status"] == "docked":
            return 0.0, 0.0
        anchor = self.net.ix[t["edge"][1] if t["edge"] else t["node"]]
        back = self.net.tree(anchor)[self.home] * self.p["cong"] / self.tick_s
        if t["status"] == "returning" or t["returning"] or not t["stops"]:
            return back, 0.0
        dwell = self.rules["delivery_seconds"] / self.tick_s
        secs, cur = 0.0, anchor
        for oid in t["stops"]:
            o = self.orders.get(oid)
            if not o:
                continue
            nxt = self.net.ix[o["node"]]
            secs += self.leg(cur, nxt) / self.tick_s + dwell
            cur = nxt
        ret = self.leg(cur, self.home) / self.tick_s
        return secs + ret, secs

    # ---------------------------- planning -----------------------------------------------
    def feasible(self, o, depart_s):
        node = self.net.ix[o["node"]]
        arrive = depart_s + self.leg(self.home, node) + self.rules["delivery_seconds"]
        return arrive < (self.ticks - self.p["end_margin"]) * self.tick_s

    def update_plans(self):
        orders = self.orders
        queued = set()
        for t in self.trucks.values():
            queued.update(t["queue"])
            queued.update(t["cargo"])
        for tid in self.trucks:
            self.plans[tid] = [o for o in self.plans.get(tid, []) if o in orders and orders[o]["status"] == "open" and o not in queued]
        planned = {o for p in self.plans.values() for o in p}
        cands = [o for o in orders.values() if o["status"] == "open" and o["id"] not in planned]
        cands.sort(key=lambda o: (o["expires_tick"], -o["reward"]))
        lam = self.p["lam"] / self.tick_s
        cap = self.p["batch_max"]
        base = {}
        for tid, t in self.trucks.items():
            members = t["_q"] + [orders[o] for o in self.plans[tid]]
            depart = self.now + (t["_eta"] + self.p["dwell_ticks"]) * self.tick_s
            base[tid] = (members, depart, self.plan_value(members, depart, lam))
        for o in cands:
            best = None
            for tid, t in self.trucks.items():
                members, depart, v0 = base[tid]
                if len(members) >= cap or t["_eta"] > self.p["plan_eta"]:
                    continue
                if self.tick + t["_claim_eta"] >= o["expires_tick"] - 1:
                    continue
                if not self.feasible(o, depart):
                    continue
                v1 = self.plan_value(members + [o], depart, lam)
                gain = v1 - v0
                if best is None or gain > best[0]:
                    best = (gain, tid)
            if best is not None and (best[0] > 0 or base[best[1]][0]):
                tid = best[1]
                members, depart, _ = base[tid]
                members = members + [o]
                base[tid] = (members, depart, self.plan_value(members, depart, lam))
                self.plans[tid].append(o["id"])

    def plan_value(self, members, depart, lam):
        if not members:
            return 0.0
        pts, cycle, _ = self.plan_stops(members, depart)
        return pts - lam * cycle

    # ---------------------------- trucks -------------------------------------------------
    def truck_actions(self):
        acts = []
        trucks = sorted(self.trucks.values(), key=lambda t: t["id"])
        for t in trucks:
            if t["status"] != "docked":
                continue
            queue = t["_q"]
            if queue and all(o.get("ready_at_tick") is not None and o["ready_at_tick"] <= self.tick for o in queue):
                _, _, stops = self.plan_stops(queue, self.now)
                acts.append({"type": "dispatch", "truck": t["id"], "stops": stops})
                t["_dispatched"] = True
        for t in trucks:
            if t.get("_dispatched") or t["status"] not in ("docked", "returning"):
                continue
            room = self.p["batch_max"] - len(t["queue"]) - len(t["cargo"])
            for oid in self.plans.get(t["id"], [])[:max(0, room)]:
                acts.append({"type": "claim", "truck": t["id"], "order": oid})
        acts += self.route_actions()
        return acts

    def route_actions(self):
        acts = []
        net = self.net
        for t in self.trucks.values():
            if t["status"] in ("docked", "blocked") or not t.get("route"):
                continue
            anchor_id = t["edge"][1] if t["edge"] else t["node"]
            if t["stops"] and not t["returning"]:
                target_id = self.orders[t["stops"][0]]["node"] if t["stops"][0] in self.orders else t["route"][-1]
            else:
                target_id = self.st["home"]
            key = (target_id, anchor_id, self.tick // self.rules["traffic"]["every"], self.st["rush_hour"], len(self.closed))
            if self.routed.get(t["id"]) == key:
                continue
            self.routed[t["id"]] = key
            src, dst = net.ix[anchor_id], net.ix[target_id]
            path, _ = net.route(src, dst, self.now, self.closed)
            if not path or len(path) < 2:
                continue
            ids = [net.ids[i] for i in path]
            if ids != t["route"]:
                acts.append({"type": "route", "truck": t["id"], "path": ids})
        return acts

    # ---------------------------- robots -------------------------------------------------
    def truck_priority(self, t):
        return (t["_eta"], t["id"])

    def robot_actions(self):
        st, shop = self.st, self.shop
        docked = {tid: t for tid, t in self.trucks.items() if t["status"] == "docked" and not t.get("_dispatched")}
        demand_trucks = {}
        for tid, t in self.trucks.items():
            if t.get("_dispatched"):
                continue
            if t["status"] == "docked" or t["_eta"] <= self.p["pre_eta"]:
                demand_trucks[tid] = t
        self.demand_trucks = demand_trucks
        self.claimed_cells = set()
        prio = sorted(demand_trucks, key=lambda x: self.truck_priority(demand_trucks[x]))
        need = {}
        for tid, t in demand_trucks.items():
            c = Counter()
            members = t["_q"] + [self.orders[o] for o in self.plans.get(tid, []) if o in self.orders]
            for o in members:
                c.update(Counter(o["items_required"]) - Counter(o["items_delivered"]))
            need[tid] = c
        bots = {b["id"]: {"id": b["id"], "pos": tuple(b["position"]), "inv": list(b["inventory"])} for b in st["bots"]}
        occupied = {b["pos"] for b in bots.values() if b["pos"] != shop.spawn}
        ids = sorted(bots)
        # 1. ledger: every carried item belongs to a truck (or to nobody)
        for bid in ids:
            inv = Counter(bots[bid]["inv"])
            led = self.owned.setdefault(bid, [])
            keep, seen = [], Counter()
            for tid, typ in led:
                if seen[typ] < inv[typ]:
                    keep.append((tid, typ))
                    seen[typ] += 1
            for typ, n in inv.items():
                for _ in range(n - seen[typ]):
                    keep.append((None, typ))
            self.owned[bid] = keep
        # 2. what the trucks still lack after the items already on their way
        for bid in ids:
            led = self.owned[bid]
            for i, (tid, typ) in enumerate(led):
                if tid is not None and (tid not in need or need[tid][typ] <= 0):
                    led[i] = (None, typ)
                elif tid is not None:
                    need[tid][typ] -= 1
            run = self.runs.get(bid)
            if run:
                run["picks"] = [typ for typ in run["picks"] if run["tid"] in need and need[run["tid"]][typ] > 0 and not need[run["tid"]].subtract({typ: 1})]
        # 3. loose items go to the first truck that still wants them
        for bid in ids:
            led = self.owned[bid]
            for i, (tid, typ) in enumerate(led):
                if tid is None:
                    for x in prio:
                        if need[x][typ] > 0:
                            need[x][typ] -= 1
                            led[i] = (x, typ)
                            break
        # 4. new runs for robots with room, truck by truck in priority order
        stock = sum(1 for b in ids for tid, _ in self.owned[b] if tid is not None and tid not in docked)
        for x in prio:
            while sum(need[x].values()) > 0:
                if x not in docked and x != prio[0] and stock >= self.p["stock_cap"]:
                    break
                run = self.new_run(x, need[x], bots, ids)
                if run is None:
                    break
                bid, picks = run
                for typ in picks:
                    need[x][typ] -= 1
                self.runs[bid] = {"tid": x, "picks": picks}
                if x not in docked:
                    stock += len(picks)
        # 5. one robot per load cell of a docked truck, nearest first
        self.bay_assign = {}
        for x in list(docked) + [tid for tid, t in demand_trucks.items() if tid not in docked and t["_eta"] <= self.p["bay_eta"]]:
            want = []
            for bid in ids:
                if any(tid == x for tid, _ in self.owned[bid]) and not (self.runs.get(bid) and self.runs[bid]["picks"]):
                    want.append(bid)
            want.sort(key=lambda bid: (shop.to_bay(x).get(bots[bid]["pos"], 999), bid))
            free = list(shop.bays[x])
            for bid in want:
                if not free:
                    break
                dm = lambda c: shop.to_cell(c).get(bots[bid]["pos"], 999)
                cell = min(free, key=lambda c: (dm(c), c))
                free.remove(cell)
                self.bay_assign[bid] = cell
        # 6. what every robot wants, then conflict-free paths, then the two actions per robot
        intents = {}
        for bid in ids:
            intents[bid] = self.intent(bots[bid], docked, demand_trucks, occupied)
        for bid in ids:
            g, inter, cls = intents[bid]
            if inter and inter[0] == "load" and bots[bid]["pos"] == g and g in self.bay_cells:
                intents[bid] = (self.exit_cell(bots[bid]["pos"], bots, bid), ("leave",) + inter[1:], 0)
        paths = self.plan_paths(bots, ids, intents)
        per = {bid: [] for bid in ids}
        for k in (1, 2):
            for bid in ids:
                per[bid].append(self.step_action(bots[bid], intents[bid], paths[bid], k, docked))
        acts = []
        for bid in ids:
            acts += per[bid]
        return acts

    def new_run(self, tid, need_t, bots, ids):
        """Best (robot, picks) for the next run of truck tid: nearest free robot, chain of nearby items."""
        shop = self.shop
        bay = shop.to_bay(tid)
        units = [typ for typ, n in sorted(need_t.items()) for _ in range(n) if n > 0]
        if not units:
            return None
        best = None
        for bid in ids:
            b = bots[bid]
            room = 3 - len(b["inv"])
            run = self.runs.get(bid)
            if run and run["picks"]:
                continue
            if room <= 0 or any(t is not None and t != tid for t, _ in self.owned[bid]):
                continue
            for typ in sorted(set(units)):
                d = shop.to_type(typ).get(b["pos"])
                if d is None:
                    continue
                score = d + 0.5 * min(bay[c] for c in shop.spots[typ])
                if best is None or score < best[0]:
                    best = (score, bid, typ)
        if best is None:
            return None
        _, bid, first = best
        room = 3 - len(bots[bid]["inv"])
        picks = [first]
        rest = list(units)
        rest.remove(first)
        while len(picks) < room and rest:
            cur = picks[-1]
            nxt = min(sorted(set(rest)), key=lambda u: self.type_gap(cur, u) + 0.5 * min(bay[c] for c in shop.spots[u]))
            picks.append(nxt)
            rest.remove(nxt)
        return bid, picks

    def exit_cell(self, pos, bots, bid):
        """A free cell right below a bay cell, where a robot steps after loading."""
        occupied = {b["pos"] for k, b in bots.items() if k != bid}
        for c in ((pos[0], pos[1] + 1), (pos[0] - 1, pos[1] + 1), (pos[0] + 1, pos[1] + 1)):
            if self.shop.free(c) and c not in occupied:
                return c
        return pos

    def hold_cells(self, tid):
        cells = self.stage_cells.get(tid)
        if cells is None:
            shop = self.shop
            bays = shop.bays[tid]
            dm = shop.to_bay(tid)
            exits = {(bx + dx, by + 1) for cs in shop.bays.values() for bx, by in cs for dx in (-1, 0, 1)}
            cand = [c for c in dm if c not in self.bay_cells and c not in exits and dm[c] <= 5 and c[1] >= 2]
            cand.sort(key=lambda c: (dm[c], c))
            cells = cand[:12]
            self.stage_cells[tid] = cells
        return cells

    def intent(self, b, docked, demand_trucks, occupied):
        """(goal cell, interaction, priority class) for one robot."""
        shop = self.shop
        pos, inv, bid = b["pos"], b["inv"], b["id"]
        if inv:
            for x, t in docked.items():
                if pos in shop.bays[x] and any(self.queue_wants(t, item) for item in inv):
                    return (pos, ("load", x), 0)
        run = self.runs.get(bid)
        if run and run["picks"]:
            typ = min(run["picks"], key=lambda u: shop.to_type(u).get(pos, 999))
            cell = self.goal_cell(b, ("pick", typ), shop.spots[typ].keys(), occupied)
            if cell is not None:
                return (cell, ("pick", typ), 1)
        owners = [tid for tid, _ in self.owned.get(bid, []) if tid is not None and tid in demand_trucks]
        if owners and inv:
            tid = min(owners, key=lambda x: self.truck_priority(demand_trucks[x]))
            cell = self.bay_assign.get(bid)
            if cell is not None and (tid in docked or demand_trucks[tid]["_eta"] <= self.p["bay_eta"]):
                return (cell, ("load", tid) if tid in docked else None, 0 if tid in docked else 2)
            goals = self.hold_cells(tid)
            cell = self.hold_goal(b, tid, goals)
            return (cell if cell is not None else pos, None, 2)
        cell = self.park_of.get(bid)
        if cell is None:
            cell = self.parking[bid % len(self.parking)]
            self.park_of[bid] = cell
        return (cell, None, 3)

    def hold_goal(self, b, tid, goals):
        """First free holding cell counted from the bay outwards (kept while it stays free)."""
        bid = b["id"]
        cur = self.goal.get(bid)
        if cur and cur[0] == ("hold", tid) and cur[1] in goals and (cur[1] == b["pos"] or cur[1] not in self.claimed_cells):
            self.claimed_cells.add(cur[1])
            return cur[1]
        for c in goals:
            if c in self.claimed_cells and c != b["pos"]:
                continue
            self.goal[bid] = (("hold", tid), c)
            self.claimed_cells.add(c)
            return c
        return None

    def goal_cell(self, b, key, cells, occupied):
        """A fixed goal cell: keep the earlier choice, otherwise the nearest cell nobody else holds."""
        bid = b["id"]
        cur = self.goal.get(bid)
        if cur and cur[0] == key and cur[1] in cells and (cur[1] == b["pos"] or cur[1] not in self.claimed_cells):
            self.claimed_cells.add(cur[1])
            return cur[1]
        best = None
        for c in cells:
            if c in self.claimed_cells and c != b["pos"]:
                continue
            d = self.shop.to_cell(c).get(b["pos"])
            if d is None:
                continue
            if best is None or (d, c) < best[0]:
                best = ((d, c), c)
        if best is None:
            self.goal.pop(bid, None)
            return None
        self.goal[bid] = (key, best[1])
        self.claimed_cells.add(best[1])
        return best[1]

    def plan_paths(self, bots, ids, intents):
        """Prioritised space-time A*: positions of each robot after each action slot (0..H)."""
        shop = self.shop
        H = self.p["horizon"]
        spawn = shop.spawn
        res = [dict() for _ in range(H + 2)]       # slot -> {cell: robot id}
        bay_cells = {c for cells in shop.bays.values() for c in cells}
        for i in ids:
            at_goal = bots[i]["pos"] == intents[i][0]
            self.still[i] = self.still.get(i, 0) + 1 if (bots[i]["pos"] == self.last_pos.get(i) and not at_goal) else 0
            self.last_pos[i] = bots[i]["pos"]

        def rank(i):
            cls = intents[i][2]
            on_bay = bots[i]["pos"] in bay_cells and not (intents[i][1] and intents[i][1][0] == "load" and bots[i]["pos"] == intents[i][0])
            if on_bay or self.still[i] >= self.p["still_ticks"]:
                cls = -1
            return (cls, -self.still[i], i)
        order = sorted(ids, key=rank)
        paths = {}
        planned = set()
        for bid in order:
            pos = bots[bid]["pos"]
            if pos != spawn:
                res[0][pos] = bid
        # robots not planned yet hold their cell for the first two slots
        waiting = {bid: bots[bid]["pos"] for bid in ids}
        for bid in order:
            goal = intents[bid][0]
            start = bots[bid]["pos"]
            del waiting[bid]
            inter = intents[bid][1]
            if inter and inter[0] == "leave":
                ok = goal != start and goal not in waiting.values()
                if ok:
                    for t in range(2, H + 1):
                        o = res[t].get(goal)
                        if o is not None and o != bid:
                            ok = False
                            break
                    o = res[1].get(goal)
                    if o is not None and o > bid:
                        ok = False
                path = ([start, start] + [goal] * (H - 1)) if ok else [start] * (H + 1)
            else:
                path = self.astar(bid, start, goal, res, waiting, H)
            if path is None:
                path = [start] * (H + 1)
            paths[bid] = path
            planned.add(bid)
            for s, c in enumerate(path):
                if c != spawn:
                    res[s][c] = bid
        return paths

    def astar(self, bid, start, goal, res, waiting, H):
        shop = self.shop
        spawn = shop.spawn
        h = shop.to_cell(goal)
        if start not in h:
            return None
        frozen = {}
        for j, c in waiting.items():
            if c != spawn:
                frozen[c] = j
        heap = [(h[start], 0, start)]
        came = {(start, 0): None}
        best_end = None
        while heap:
            f, s, c = heapq.heappop(heap)
            if c == goal and self.free_after(bid, c, s, res, H):
                best_end = (c, s)
                break
            if s >= H:
                continue
            ns = s + 1
            for dx, dy in ((0, 0), (0, -1), (0, 1), (-1, 0), (1, 0)):
                n = (c[0] + dx, c[1] + dy)
                if n not in h:
                    continue
                if n != spawn:
                    if self.blocked_at(bid, c, n, ns, res, frozen):
                        continue
                key = (n, ns)
                if key in came:
                    continue
                came[key] = (c, s)
                heapq.heappush(heap, (ns + h[n], ns, n))
        if best_end is None:
            # no full path: head for the reachable cell closest to the goal
            best = None
            for (c, s), _ in came.items():
                v = (h[c], s)
                if best is None or v < best[0]:
                    best = (v, (c, s))
            if best is None:
                return None
            best_end = best[1]
        c, s = best_end
        path = [c] * (H + 1)
        cur = (c, s)
        while cur is not None:
            path[cur[1]] = cur[0]
            cur = came[cur]
        for i in range(1, H + 1):
            if path[i] is None:
                path[i] = path[i - 1]
        # positions after the end are the end cell
        out, last = [], path[0]
        for i in range(H + 1):
            last = path[i] if path[i] is not None else last
            out.append(last)
        return out

    def blocked_at(self, bid, frm, to, s, res, frozen):
        """May robot bid move frm -> to during slot s (1-based)?"""
        other = res[s].get(to)
        if other is not None and other != bid:
            return True
        prev = res[s - 1].get(to)
        if prev is not None and prev != bid and prev > bid:
            return True
        if s <= 2:
            j = frozen.get(to)
            if j is not None and j != bid:
                return True
        # a robot with a lower id already moved into frm's cell this slot? (swap)
        swap = res[s].get(frm)
        if swap is not None and swap != bid:
            return True
        return False

    def free_after(self, bid, c, s, res, H):
        for t in range(s + 1, min(H, s + 3) + 1):
            o = res[t].get(c)
            if o is not None and o != bid:
                return False
        return True

    def step_action(self, b, intent, path, k, docked):
        """The k-th (1 or 2) action of this tick for robot b, following its planned path."""
        shop = self.shop
        bid = b["id"]
        goal, inter, _ = intent
        cur = b["pos"]
        nxt = path[k]
        if nxt != cur:
            for name, (dx, dy) in MOVES.items():
                if (cur[0] + dx, cur[1] + dy) == nxt:
                    b["pos"] = nxt
                    return {"bot": bid, "action": name}
            return {"bot": bid, "action": "wait"}
        if inter is not None and inter[0] == "leave":
            inter = ("load",) + inter[1:]
            goal = cur
        if cur == goal and inter is not None:
            if inter[0] == "pick":
                run = self.runs.get(bid)
                typ = inter[1]
                if run and typ in run["picks"] and cur in shop.spots[typ] and len(b["inv"]) < 3:
                    run["picks"].remove(typ)
                    self.goal.pop(bid, None)
                    b["inv"] = b["inv"] + [typ]
                    self.owned[bid].append((run["tid"], typ))
                    return {"bot": bid, "action": "pick_up", "item_id": shop.spots[typ][cur]}
            elif inter[0] == "load":
                x = inter[1]
                t = docked.get(x)
                if t is not None and cur in shop.bays[x] and any(self.queue_wants(t, item) for item in b["inv"]):
                    self.apply_load(t, b)
                    inv = Counter(b["inv"])
                    keep, seen = [], Counter()
                    for tid, typ in self.owned[bid]:
                        if seen[typ] < inv[typ]:
                            keep.append((tid, typ))
                            seen[typ] += 1
                    self.owned[bid] = keep
                    return {"bot": bid, "action": "load", "truck": x}
        return {"bot": bid, "action": "wait"}

    def type_gap(self, a, b):
        key = (a, b)
        v = self.gaps.get(key)
        if v is None:
            dm = self.shop.to_type(b)
            v = self.gaps[key] = min(dm[c] for c in self.shop.spots[a] if c in dm)
        return v

    def queue_wants(self, truck, item):
        for o in truck["_q"]:
            if Counter(o["items_required"])[item] > Counter(o["items_delivered"])[item]:
                return True
        return False

    def apply_load(self, truck, b):
        for o in truck["_q"]:
            miss = Counter(o["items_required"]) - Counter(o["items_delivered"])
            for item in list(b["inv"]):
                if miss[item] > 0:
                    o["items_delivered"] = list(o["items_delivered"]) + [item]
                    b["inv"].remove(item)
                    miss[item] -= 1

def main():
    bot = None
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        kind = msg.get("type")
        if kind == "match_start":
            bot = Bot(msg)
        elif kind == "state" and bot is not None:
            try:
                acts = bot.actions(msg)
            except Exception as exc:  # never lose a tick: robots simply wait
                print("error:", repr(exc), file=sys.stderr, flush=True)
                acts = []
            print(json.dumps({"tick": msg["tick"], "actions": acts}), flush=True)
        elif kind == "game_over":
            break


if __name__ == "__main__":
    main()
