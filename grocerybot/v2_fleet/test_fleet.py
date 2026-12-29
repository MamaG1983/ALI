import unittest
from collections import Counter
from copy import deepcopy

import ai_fleet as bot

# Tiny town: home 1 <-> 2 <-> 3, and a far node 9.
EDGES = [[1, 2, 500, 50, "r"], [2, 1, 500, 50, "r"], [2, 3, 500, 50, "r"], [3, 2, 500, 50, "r"],
         [3, 9, 60000, 50, "r"], [9, 3, 60000, 50, "r"]]
SHOP = {
    "grid": {"width": 9, "height": 8, "walls": []},
    "spawn": [8, 7],
    "items": [{"id": "a", "type": "apple", "position": [3, 4]},
              {"id": "b", "type": "bread", "position": [5, 4]}],
    "bays": [{"truck": "t1", "load_cells": [[1, 1]]}, {"truck": "t2", "load_cells": [[7, 1]]}],
}
START = {
    "you": "me", "home": 1, "ticks": 600, "tick_seconds": 20, "seed": 3,
    "rules": {"bot_actions_per_tick": 2, "bot_capacity": 3, "max_claims_per_truck": 5, "late_step_ticks": 8,
              "traffic": {"every": 20}},
    "map": {"edges": EDGES, "town": {"calibration": {"car_calibration": 1.28}}},
    "shop": SHOP,
}


def order(oid, node=2, items=("apple", "bread"), **kw):
    o = {"id": oid, "node": node, "reward": 120, "status": "open", "released_tick": 0, "expires_tick": 45,
         "deadline_tick": None, "items_required": list(items), "items_delivered": [], "ready_at_tick": None}
    o.update(kw)
    return o


def truck(tid, **kw):
    t = {"id": tid, "owner": "me", "status": "docked", "node": 1, "edge": None, "queue": [], "stops": [],
         "returning": False}
    t.update(kw)
    return t


def state(tick=0, orders=(), trucks=None, bots=None):
    return {"type": "state", "tick": tick, "orders": list(orders),
            "trucks": trucks or [truck("t1"), truck("t2")],
            "bots": bots or [{"id": i, "position": [8, 7], "inventory": []} for i in range(4)],
            "traffic": {"slow_edges": []}, "events": []}


class FleetTests(unittest.TestCase):
    def act(self, st, fleet=None):
        fleet = fleet or bot.Fleet(deepcopy(START))
        return fleet, fleet.act(deepcopy(st))

    def test_claims_are_distinct_and_capped(self):
        orders = [order(f"O{i}", node=2 if i % 2 else 3) for i in range(14)]
        _, acts = self.act(state(orders=orders))
        claims = [(a["truck"], a["order"]) for a in acts if a.get("type") == "claim"]
        self.assertTrue(claims)
        self.assertEqual(len({o for _, o in claims}), len(claims))
        for tid, n in Counter(t for t, _ in claims).items():
            self.assertLessEqual(n, bot.BATCH)

    def test_no_claims_that_cannot_finish_before_the_end(self):
        _, acts = self.act(state(tick=598, orders=[order("O1")]))
        self.assertFalse([a for a in acts if a.get("type") == "claim"])

    def test_skips_unreachable_far_order_near_end(self):
        _, acts = self.act(state(tick=560, orders=[order("FAR", node=9)]))
        self.assertFalse([a for a in acts if a.get("type") == "claim"])

    def test_robots_pick_for_claimed_orders(self):
        o = order("O1", status="claimed")
        st = state(orders=[o], trucks=[truck("t1", queue=["O1"]), truck("t2")],
                   bots=[{"id": 0, "position": [3, 3], "inventory": []}])
        _, acts = self.act(st)
        picks = [a for a in acts if a.get("action") == "pick_up"]
        self.assertEqual(picks[0]["bot"], 0)
        self.assertEqual(picks[0]["item_id"], "a")

    def test_dispatch_when_all_ready(self):
        o1 = order("O1", status="claimed", items_delivered=["apple", "bread"], ready_at_tick=5)
        o2 = order("O2", node=3, status="claimed", items_delivered=["apple", "bread"], ready_at_tick=6)
        st = state(tick=6, orders=[o1, o2], trucks=[truck("t1", queue=["O1", "O2"]), truck("t2")])
        _, acts = self.act(st)
        d = [a for a in acts if a.get("type") == "dispatch"]
        self.assertEqual(len(d), 1)
        self.assertEqual(sorted(d[0]["stops"]), ["O1", "O2"])

    def test_no_dispatch_before_ready(self):
        o1 = order("O1", status="claimed", items_delivered=["apple", "bread"], ready_at_tick=9)
        st = state(tick=6, orders=[o1], trucks=[truck("t1", queue=["O1"]), truck("t2")])
        _, acts = self.act(st)
        self.assertFalse([a for a in acts if a.get("type") == "dispatch"])

    def test_loaded_robot_waits_off_the_top_rows_when_truck_is_away(self):
        o = order("O1", status="claimed")
        st = state(orders=[o], trucks=[truck("t1", status="driving", queue=["O1"]), truck("t2")],
                   bots=[{"id": 0, "position": [1, 2], "inventory": ["apple"]}])
        fleet = bot.Fleet(deepcopy(START))
        fleet.jobs[0] = {"truck": "t1", "want": []}
        _, acts = self.act(st, fleet)
        moves = [a["action"] for a in acts if a.get("bot") == 0]
        self.assertTrue(moves)
        self.assertNotIn("load", moves)
        self.assertEqual(moves[0], "move_down")

    def test_action_budget(self):
        orders = [order(f"O{i}") for i in range(10)]
        st = state(orders=orders, bots=[{"id": i, "position": [8, 7], "inventory": []} for i in range(20)])
        _, acts = self.act(st)
        per_bot = Counter(a["bot"] for a in acts if "bot" in a)
        self.assertTrue(all(n <= 2 for n in per_bot.values()))
        self.assertLessEqual(len(acts), 2 * 20 + 8 * 5)

    def test_route_starts_at_edge_end_and_reaches_stop(self):
        o = order("O1", node=3, status="claimed")
        t = truck("t1", status="driving", node=1, edge=[1, 2], stops=["O1"], queue=[])
        _, acts = self.act(state(tick=10, orders=[o], trucks=[t, truck("t2")]))
        r = [a for a in acts if a.get("type") == "route"]
        self.assertEqual(r[0]["path"], [2, 3])


if __name__ == "__main__":
    unittest.main()
