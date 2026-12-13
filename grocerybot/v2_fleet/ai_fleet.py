"""Grocery Bot v2 fleet AI: all trucks, all robots, batched orders, fast routes.

Standard library only. One JSON message per line on stdin/stdout; diagnostics on stderr.
"""
from collections import Counter, deque
from itertools import permutations
import heapq
import json
import os
import sys
import time

MOVES = {"move_up": (0, -1), "move_down": (0, 1), "move_left": (-1, 0), "move_right": (1, 0)}

# Tunables (environment overrides make offline sweeps easy).
BATCH = int(os.environ.get("GB_BATCH", "5"))            # max orders per truck trip
ALPHA = float(os.environ.get("GB_ALPHA", "0.5"))        # min marginal rate vs seed rate
FAST_ROUTES = os.environ.get("GB_ROUTES", "1") == "1"
PICK_TICKS_PER_ITEM = float(os.environ.get("GB_PICK", "0.6"))
END_MARGIN = int(os.environ.get("GB_END", "4"))
DEBUG = os.environ.get("GB_DEBUG") == "1"
MAX_CANDS = int(os.environ.get("GB_CANDS", "40"))       # open orders considered per batch
TOPUP = os.environ.get("GB_TOPUP", "1") == "1"
TOPUP_ALPHA = float(os.environ.get("GB_TOPUP_ALPHA", "1.5"))
CLAIM_BUDGET_S = float(os.environ.get("GB_BUDGET", "0.35"))


def log(*args):
    if DEBUG:
        print(*args, file=sys.stderr, flush=True)


class Roads:
    def __init__(self, start):
        town = start["map"].get("town", {})
        self.cal = town.get("calibration", {}).get("car_calibration", 1.28)
        self.adj = {}
        self.base = {}
        for a, b, length, limit, _kind in start["map"]["edges"]:
            kmh = min((limit or 30) / self.cal / 1.15, 80.0)
            secs = length / (kmh / 3.6)
            if (a, b) not in self.base or secs < self.base[(a, b)]:
                self.base[(a, b)] = secs
            self.adj.setdefault(a, []).append(b)
        self.slow = {}
        self.closed = set()
        self.free_cache = {}
        self.free_rev_cache = {}
        self.rev = {}
        for (a, b) in self.base:
            self.rev.setdefault(b, []).append(a)

    def update(self, state):
        self.slow = {(a, b): f for a, b, f in state.get("traffic", {}).get("slow_edges", [])}
        closed = set()
        for ev in state.get("events", []):
            for e in ev.get("edges", []) or []:
                closed.add((e[0], e[1]))
        self.closed = closed

    def cost(self, a, b, traffic):
        if (a, b) in self.closed:
            return None
        c = self.base[(a, b)]
        if traffic:
            c /= max(self.slow.get((a, b), 1.0), 0.05)
        return c

    def dijkstra(self, src, traffic=False, reverse=False, target=None):
        dist = {src: 0.0}
        prev = {}
        heap = [(0.0, src)]
        nbrs = self.rev if reverse else self.adj
        while heap:
            d, u = heapq.heappop(heap)
            if d > dist.get(u, 1e18):
                continue
            if u == target:
                break
            for v in nbrs.get(u, ()):
                c = self.cost(v, u, traffic) if reverse else self.cost(u, v, traffic)
                if c is None:
                    continue
                nd = d + c
                if nd < dist.get(v, 1e18):
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(heap, (nd, v))
        return dist, prev

    def free_from(self, src):
        if src not in self.free_cache:
            self.free_cache[src] = self.dijkstra(src)[0]
        return self.free_cache[src]

    def secs(self, a, b):
        if a == b:
            return 0.0
        return self.free_from(a).get(b, 1e9)

    def path(self, src, dst):
        dist, prev = self.dijkstra(src, traffic=True, target=dst)
        if dst not in dist:
            return None
        out = [dst]
        while out[-1] != src:
            out.append(prev[out[-1]])
        out.reverse()
        return out


class Shop:
    def __init__(self, start):
        shop = start["shop"]
        grid = shop["grid"]
        self.w, self.h = grid["width"], grid["height"]
        blocked = {tuple(c) for c in grid["walls"]} | {tuple(i["position"]) for i in shop["items"]}
        self.floor = {(x, y) for x in range(self.w) for y in range(self.h)} - blocked
        self.spawn = tuple(shop["spawn"])
        self.bays = {b["truck"]: [tuple(c) for c in b["load_cells"]] for b in shop["bays"]}
        self.shelf = {}   # type -> {floor cell: item id}
        for it in shop["items"]:
            x, y = it["position"]
            for dx, dy in MOVES.values():
                c = (x + dx, y + dy)
                if c in self.floor:
                    self.shelf.setdefault(it["type"], {}).setdefault(c, it["id"])
        self._dist = {}
        self.parking = {c for c in self.floor if c[1] >= self.h - 3}
        self.waiting = {c for c in self.floor if c[1] >= 3}

    def dist_map(self, goals):
        goals = frozenset(goals)
        if goals not in self._dist:
            d = dict.fromkeys(goals, 0)
            q = deque(goals)
            while q:
                x, y = q.popleft()
                for dx, dy in MOVES.values():
                    c = (x + dx, y + dy)
                    if c in self.floor and c not in d:
                        d[c] = d[(x, y)] + 1
                        q.append(c)
            self._dist[goals] = d
        return self._dist[goals]

    def step(self, pos, goals, occupied):
        """First move toward the nearest goal avoiding occupied cells; None if stuck or there."""
        if pos in goals:
            return None
        q = deque()
        seen = {pos}
        for name, (dx, dy) in MOVES.items():
            c = (pos[0] + dx, pos[1] + dy)
            if c in self.floor and c not in occupied:
                if c in goals:
                    return name
                seen.add(c)
                q.append((c, name))
        while q:
            (x, y), first = q.popleft()
            for dx, dy in MOVES.values():
                c = (x + dx, y + dy)
                if c in self.floor and c not in seen and c not in occupied:
                    if c in goals:
                        return first
                    seen.add(c)
                    q.append((c, first))
        # Fully blocked: step greedily along static distances if that cell is free.
        dm = self.dist_map(goals)
        best = None
        for name, (dx, dy) in MOVES.items():
            c = (pos[0] + dx, pos[1] + dy)
            if c in self.floor and c not in occupied and dm.get(c, 1e9) < dm.get(pos, 1e9):
                best = name
        return best


class Fleet:
    def __init__(self, start):
        self.me = start["you"]
        self.rules = start["rules"]
        self.ticks = start.get("ticks", self.rules.get("ticks", 600))
        self.tick_s = start.get("tick_seconds", 20)
        self.turns = self.rules.get("bot_actions_per_tick", 2)
        self.cap = self.rules.get("bot_capacity", 3)
        self.max_claims = self.rules.get("max_claims_per_truck", 5)
        self.home = start["home"]
        self.roads = Roads(start)
        self.shop = Shop(start)
        self.jobs = {}           # robot id -> {"truck": tid, "want": [types]}
        self.sent_route = {}     # truck id -> (target, tick)
        self.claimed_at = {}     # truck id -> tick of last batch claim
        self.tour_cache = {}
        self.blocked_for = {}
        self.last_pos = {}
        import random
        self.rng = random.Random(start.get("seed", 0) or 12345)

    # ---------- road helpers ----------
    def tour(self, nodes):
        """Best stop order (free-flow) from home through nodes and back; returns (secs, order)."""
        key = tuple(sorted(nodes))
        if key in self.tour_cache:
            return self.tour_cache[key]
        best = (1e18, list(nodes))
        cands = permutations(nodes) if len(nodes) <= 5 else [tuple(nodes)]
        for p in cands:
            t, cur = 0.0, self.home
            for n in p:
                t += self.roads.secs(cur, n)
                cur = n
            t += self.roads.secs(cur, self.home)
            if t < best[0]:
                best = (t, list(p))
        self.tour_cache[key] = best
        return best

    # ---------- claiming ----------
    def plan_claims(self, state, trucks, orders, tick, actions):
        taken = set()
        open_orders = [o for o in orders.values() if o["status"] == "open" and tick < o.get("expires_tick", 10**9)]
        if not open_orders:
            return
        for tid in sorted(trucks):
            t = trucks[tid]
            if t["status"] not in ("docked",) and not t.get("returning"):
                continue
            if t["queue"]:
                if TOPUP and len(t["queue"]) < BATCH:
                    self.top_up(tid, t, orders, open_orders, taken, tick, actions)
                continue
            if time.perf_counter() - self.tick_t0 > CLAIM_BUDGET_S:
                break  # out of time this tick; claim the rest next tick
            avail = tick
            if t["status"] != "docked":
                avail += 1 + int(self.roads.secs(t.get("node") or self.home, self.home) / self.tick_s)
            cands = [o for o in open_orders if o["id"] not in taken]
            batch = self.choose_batch(cands, tick, avail)
            for o in batch:
                taken.add(o["id"])
                actions.append({"type": "claim", "truck": tid, "order": o["id"]})
            if batch:
                self.claimed_at[tid] = tick
                log(tick, "claim", tid, [o["id"] for o in batch])

    def top_up(self, tid, t, orders, open_orders, taken, tick, actions):
        """Add a close order to a batch that is still being picked."""
        qs = [orders[o] for o in t["queue"] if o in orders]
        if not qs or any(o.get("ready_at_tick") is not None for o in qs):
            return
        nodes = [o["node"] for o in qs]
        cur, _ = self.tour(nodes)
        base_rate = sum(o["reward"] for o in qs) / (cur / self.tick_s + 4 + sum(len(o["items_required"]) for o in qs) * PICK_TICKS_PER_ITEM)
        items = sum(len(o["items_required"]) for o in qs)
        best = None
        for o in open_orders:
            if o["id"] in taken:
                continue
            secs, _ = self.tour(nodes + [o["node"]])
            extra = (secs - cur) / self.tick_s + len(o["items_required"]) * PICK_TICKS_PER_ITEM
            if not self.order_ok(o, tick, tick, secs, items + len(o["items_required"])):
                continue
            rate = o["reward"] / max(extra, 0.5)
            if rate >= TOPUP_ALPHA * base_rate and (best is None or rate > best[0]):
                best = (rate, o)
        if best:
            taken.add(best[1]["id"])
            actions.append({"type": "claim", "truck": tid, "order": best[1]["id"]})

    def order_ok(self, o, tick, avail, tour_secs, items):
        finish = max(avail, tick) + 3 + items * PICK_TICKS_PER_ITEM / 4 + tour_secs / self.tick_s
        return finish < self.ticks - END_MARGIN

    def choose_batch(self, cands, tick, avail):
        scored = []
        for o in cands:
            rt, _ = self.tour([o["node"]])
            n = len(o["items_required"])
            if not self.order_ok(o, tick, avail, rt, n):
                continue
            ticks = rt / self.tick_s + 4 + n * PICK_TICKS_PER_ITEM
            scored.append((o["reward"] / ticks, o, rt))
        if not scored:
            return []
        scored.sort(key=lambda s: -s[0])
        scored = scored[:MAX_CANDS]
        seed_rate, seed, _ = scored[0]
        batch = [seed]
        nodes = [seed["node"]]
        cur_secs, _ = self.tour(nodes)
        items = len(seed["items_required"])
        while len(batch) < BATCH:
            best = None
            for _, o, _ in scored:
                if o in batch:
                    continue
                n2 = nodes + [o["node"]]
                secs, _ = self.tour(n2)
                extra = (secs - cur_secs) / self.tick_s + len(o["items_required"]) * PICK_TICKS_PER_ITEM
                rate = o["reward"] / max(extra, 0.5)
                if not self.order_ok(o, tick, avail, secs, items + len(o["items_required"])):
                    continue
                if best is None or rate > best[0]:
                    best = (rate, o, secs)
            if best is None or best[0] < ALPHA * seed_rate:
                break
            batch.append(best[1])
            nodes.append(best[1]["node"])
            cur_secs = best[2]
            items += len(best[1]["items_required"])
        return batch

    # ---------- shop robots ----------
    def robot_actions(self, state, trucks, orders, actions):
        bots = {b["id"]: b for b in state["bots"]}
        pos = {i: tuple(b["position"]) for i, b in bots.items()}
        for i, p in pos.items():
            if self.last_pos.get(i) == p and (self.jobs.get(i) or p not in self.shop.parking):
                self.blocked_for[i] = self.blocked_for.get(i, 0) + 1
            else:
                self.blocked_for[i] = 0
        self.last_pos = dict(pos)
        inv = {i: list(b["inventory"]) for i, b in bots.items()}

        # Outstanding need per truck: missing items of queued orders, less what robots carry/plan.
        need = {}
        for tid, t in trucks.items():
            if t["status"] != "docked" and not t.get("returning"):
                continue
            c = Counter()
            for oid in t["queue"]:
                o = orders.get(oid)
                if o and o.get("ready_at_tick") is None:
                    c += Counter(o["items_required"]) - Counter(o["items_delivered"])
            if c:
                need[tid] = c
        # Drop jobs whose truck no longer needs anything; trim wants.
        for rid in list(self.jobs):
            job = self.jobs[rid]
            if rid not in bots or not inv[rid] and (job["truck"] not in need or not job["want"]):
                del self.jobs[rid]
        for rid, job in self.jobs.items():
            tid = job["truck"]
            if tid in need:
                for it in inv[rid]:
                    if need[tid][it] > 0:
                        need[tid][it] -= 1
        for rid in sorted(self.jobs):
            job = self.jobs[rid]
            tid = job["truck"]
            keep = []
            for it in job["want"]:
                if tid in need and need[tid][it] > 0:
                    need[tid][it] -= 1
                    keep.append(it)
            job["want"] = keep
        # Robots carrying items without a job: attach to a truck that wants them.
        for rid in sorted(bots):
            if rid in self.jobs or not inv[rid]:
                continue
            for tid, c in need.items():
                if any(c[it] > 0 for it in inv[rid]):
                    for it in inv[rid]:
                        if c[it] > 0:
                            c[it] -= 1
                    self.jobs[rid] = {"truck": tid, "want": []}
                    break
        # Idle robots take new work: the truck whose batch was claimed earliest first.
        order_trucks = sorted(need, key=lambda tid: (trucks[tid]["status"] != "docked", self.claimed_at.get(tid, 0), tid))
        for rid in sorted(bots, key=lambda r: r):
            if rid in self.jobs or inv[rid]:
                continue
            for tid in order_trucks:
                c = need[tid]
                if sum(v for v in c.values() if v > 0) <= 0:
                    continue
                want = self.pick_list(pos[rid], c)
                if want:
                    for it in want:
                        c[it] -= 1
                    self.jobs[rid] = {"truck": tid, "want": want}
                    break

        if DEBUG and state["tick"] % 15 == 0:
            log(state["tick"], "need-after-assign", {k: dict(+v) for k, v in need.items()})
        # Act: two rounds in robot-id order, simulating positions.
        active = set(bots)
        for _ in range(self.turns):
            for rid in sorted(bots):
                if rid not in active:
                    continue
                act = self.robot_step(rid, pos, inv, trucks)
                if DEBUG and act is None and self.jobs.get(rid, {}).get("want") and _ == 0:
                    log(state["tick"], "stuck", rid, pos[rid], inv[rid], self.jobs[rid], sorted(c for j, c in pos.items() if j != rid))
                if act is None:
                    active.discard(rid)
                    continue
                actions.append(dict(bot=rid, **act))
                kind = act["action"]
                if kind in MOVES:
                    dx, dy = MOVES[kind]
                    pos[rid] = (pos[rid][0] + dx, pos[rid][1] + dy)
                elif kind == "pick_up":
                    inv[rid].append(act["_type"])
                    self.jobs[rid]["want"].remove(act["_type"])
                    del actions[-1]["_type"]
                elif kind == "load":
                    inv[rid] = []  # optimistic; the next state tells the truth
                    active.discard(rid)

    def pick_list(self, start, need):
        """Up to `cap` item types, greedily nearest shelf first."""
        avail = Counter({k: v for k, v in need.items() if v > 0})
        out = []
        cur = start
        while len(out) < self.cap and avail:
            best = None
            for it in avail:
                cells = self.shop.shelf.get(it)
                if not cells:
                    continue
                d = self.shop.dist_map(cells.keys()).get(cur, 1e9)
                if best is None or d < best[0]:
                    best = (d, it)
            if best is None:
                break
            it = best[1]
            out.append(it)
            avail[it] -= 1
            if avail[it] <= 0:
                del avail[it]
            cells = self.shop.shelf[it]
            cur = min(cells, key=lambda c: (self.shop.dist_map([cur]).get(c, 1e9), c))
        return out

    def robot_step(self, rid, pos, inv, trucks):
        job = self.jobs.get(rid)
        p = pos[rid]
        occupied = {c for j, c in pos.items() if j != rid and c != self.shop.spawn}
        if not job:
            # Idle: park in the bottom rows, away from bays and shelf aisles.
            if p not in self.shop.parking:
                mv = self.shop.step(p, self.shop.parking - occupied, occupied)
                return {"action": mv} if mv else self.unstick(rid, p, occupied)
            return None
        tid = job["truck"]
        if job["want"] and len(inv[rid]) < self.cap:
            it = job["want"][0]
            cells = self.shop.shelf[it]
            if p in cells:
                return {"action": "pick_up", "item_id": cells[p], "_type": it}
            mv = self.shop.step(p, set(cells) - occupied, occupied)
            return {"action": mv} if mv else self.unstick(rid, p, occupied)
        if inv[rid]:
            docked = trucks.get(tid, {}).get("status") == "docked"
            cells = set(self.shop.bays[tid])
            if p in cells and docked:
                return {"action": "load", "truck": tid}
            if not docked:
                # Wait out of the top corridors until the truck is back.
                if p[1] <= 2:
                    mv = self.shop.step(p, self.shop.waiting - occupied, occupied)
                    return {"action": mv} if mv else self.unstick(rid, p, occupied)
                return None
            mv = self.shop.step(p, cells - occupied, occupied)
            return {"action": mv} if mv else self.unstick(rid, p, occupied)
        return None

    def unstick(self, rid, p, occupied):
        """After a few blocked ticks, sidestep to a random free neighbour."""
        n = self.blocked_for.get(rid, 0)
        if n < 2:
            return None
        opts = [m for m, (dx, dy) in MOVES.items() if (p[0] + dx, p[1] + dy) in self.shop.floor and (p[0] + dx, p[1] + dy) not in occupied]
        return {"action": self.rng.choice(opts)} if opts else None

    # ---------- dispatch and routes ----------
    def truck_actions(self, state, trucks, orders, tick, actions):
        for tid in sorted(trucks):
            t = trucks[tid]
            if t["status"] == "docked" and t["queue"]:
                qs = [orders[o] for o in t["queue"] if o in orders]
                if qs and all(o.get("ready_at_tick") is not None and o["ready_at_tick"] <= tick for o in qs):
                    stops = self.stop_order(qs, tick)
                    actions.append({"type": "dispatch", "truck": tid, "stops": [o["id"] for o in stops]})
                    self.sent_route.pop(tid, None)
                    log(tick, "dispatch", tid, [o["id"] for o in stops])
            elif FAST_ROUTES and t["status"] != "docked":
                self.maybe_route(t, orders, tick, actions)

    def stop_order(self, qs, tick):
        best = None
        for p in permutations(qs):
            t, cur, val = tick * self.tick_s, self.home, 0.0
            for o in p:
                t += self.roads.secs(cur, o["node"]) + 10
                cur = o["node"]
                arr = t / self.tick_s
                dl = o.get("deadline_tick")
                late_steps = 0 if dl is None or arr <= dl else int((arr - dl) // self.rules.get("late_step_ticks", 8))
                val += o["reward"] * max(0.0, 1 - 0.05 * late_steps)
            back = self.roads.secs(cur, self.home)
            score = val - (t + back) / self.tick_s * 2
            if best is None or score > best[0]:
                best = (score, p)
        return list(best[1])

    def maybe_route(self, t, orders, tick, actions):
        tid = t["id"]
        edge = t.get("edge")
        start = edge[1] if edge else t.get("node")
        if start is None:
            return
        target = self.target_of(t, orders)
        if target is None or target == start:
            return
        prev = self.sent_route.get(tid)
        refresh = self.rules.get("traffic", {}).get("every", 20)
        if prev and prev[0] == target and tick - prev[1] < refresh:
            return
        path = self.roads.path(start, target)
        if path and len(path) >= 2:
            actions.append({"type": "route", "truck": tid, "path": path})
            self.sent_route[tid] = (target, tick)

    def target_of(self, t, orders):
        if t.get("returning"):
            return self.home
        stops = t.get("stops") or []
        if stops and stops[0] in orders:
            return orders[stops[0]]["node"]
        return None

    # ---------- main ----------
    def act(self, state):
        self.tick_t0 = time.perf_counter()
        tick = state["tick"]
        self.roads.update(state)
        orders = {o["id"]: o for o in state["orders"]}
        trucks = {t["id"]: t for t in state["trucks"] if t["owner"] == self.me}
        actions = []
        self.truck_actions(state, trucks, orders, tick, actions)
        self.plan_claims(state, trucks, orders, tick, actions)
        self.robot_actions(state, trucks, orders, actions)
        if DEBUG and tick % 15 == 0:
            for tid, t in sorted(trucks.items()):
                prog = [(oid, len(orders[oid]["items_delivered"]), len(orders[oid]["items_required"]), orders[oid].get("ready_at_tick")) for oid in t["queue"] if oid in orders]
                log(tick, tid, t["status"], prog)
            log(tick, "bots", [(b["id"], tuple(b["position"]), b["inventory"], self.jobs.get(b["id"])) for b in state["bots"]][:8])
        if DEBUG and tick % 15 == 0:
            log(tick, "acts", [a for a in actions if "bot" in a][:30])
            log(tick, "truckstatus", {k: (v["status"], v.get("returning")) for k, v in trucks.items()})
        if state.get("rejected"):
            log(tick, "rejected", state["rejected"][:5])
        return actions


def main():
    bot = None
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        kind = msg.get("type")
        if kind == "match_start":
            try:
                bot = Fleet(msg)
            except Exception as exc:
                print(f"match_start: {exc!r}", file=sys.stderr, flush=True)
                bot = None
        elif kind == "state" and bot is None:
            print(json.dumps({"tick": msg.get("tick"), "actions": []}), flush=True)
        elif kind == "state" and bot is not None:
            t0 = time.perf_counter()
            try:
                acts = bot.act(msg)
            except Exception as exc:  # never die mid-match: skip this tick, keep playing
                print(f"tick {msg.get('tick')}: {exc!r}", file=sys.stderr, flush=True)
                bot.errors = getattr(bot, "errors", 0) + 1
                acts = []
            dt = (time.perf_counter() - t0) * 1000
            bot.slowest = max(getattr(bot, "slowest", 0.0), dt)
            print(json.dumps({"tick": msg["tick"], "actions": acts}), flush=True)
        elif kind == "game_over":
            if bot is not None and os.environ.get("GB_TIMING") == "1":
                print(f"slowest tick {bot.slowest:.1f} ms", file=sys.stderr, flush=True)
            break


if __name__ == "__main__":
    main()
