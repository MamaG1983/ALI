import unittest

import town_ai


START = {
    "you": "me",
    "home": 1,
    "ticks": 600,
    "tick_seconds": 20,
    "rules": {
        "allowance_kmh": 30,
        "clock_start": 6,
        "day_end": 23,
        "rush_hours": [[6.7, 9.54], [16.6, 18.93]],
        "accept_grace_ticks": 20,
        "prep_base_ticks": 10,
        "prep_ticks_per_item": 2,
        "late_step_ticks": 8,
        "bot_actions_per_tick": 2,
        "traffic": {"jam": 4, "slow": 12, "jam_speed": 0.45,
                    "rush_jam": 10, "rush_slow": 22, "rush_speed": 0.78},
    },
    "map": {
        "nodes": [[1, 0, 0], [2, 100, 0], [3, 200, 0]],
        "edges": [[1, 2, 1000, 50, "r"], [2, 1, 1000, 50, "r"],
                  [2, 3, 1000, 50, "r"], [3, 2, 1000, 50, "r"]],
        "town": {"calibration": {"car_calibration": 1.28}},
        "addresses": [],
        "signals": [], "crossings": [], "stops": [],
    },
    "shop": {
        "grid": {"width": 9, "height": 8, "walls": []},
        "spawn": [8, 7],
        "items": [{"id": "a", "type": "apple", "position": [3, 4]}],
        "bays": [{"truck": "t1", "load_cells": [[1, 1]]}],
    },
}


def order(oid="O1", **values):
    o = {
        "id": oid,
        "node": 2,
        "reward": 120,
        "status": "open",
        "released_tick": 0,
        "expires_tick": 45,
        "deadline_tick": None,
        "items_required": ["apple"],
        "items_delivered": [],
        "ready_at_tick": None,
        "drive_metres": 1000,
        "distance": 1000,
    }
    o.update(values)
    return o


class TownAiClaimTests(unittest.TestCase):
    def setUp(self):
        self.policy = town_ai.Policy(START)

    def test_state_rush_hint_is_authoritative_for_current_tick(self):
        state = {
            "type": "state",
            "tick": 50,
            "rush_hour": True,
            "orders": [],
            "trucks": [],
            "bots": [],
            "traffic": {"slow_edges": []},
            "events": [],
        }
        self.policy.act(state)
        self.assertTrue(self.policy.rush_at(50))

    def test_unassign_requires_loss_above_threshold(self):
        o = order(deadline_tick=40)
        self.assertEqual(self.policy.unassign_loss(o, 40), 0)
        self.assertGreater(self.policy.unassign_loss(o, 80), 5)

    def test_claim_efficiency_penalizes_claim_that_reaches_endgame(self):
        o = order(expires_tick=1000)
        eff = self.policy.claim_efficiency(["O1"], 590, {"O1": o})
        self.assertLess(eff, 0)

    def test_claim_block_rejects_endgame_order(self):
        trucks = [{
            "id": "t1", "owner": "me", "status": "docked", "node": 1,
            "edge": None, "queue": [], "stops": [], "returning": False,
            "cargo": [],
        }]
        state = {
            "type": "state",
            "tick": 598,
            "rush_hour": False,
            "orders": [order(expires_tick=1000)],
            "trucks": trucks,
            "bots": [{"id": 0, "position": [8, 7], "inventory": []}],
            "traffic": {"slow_edges": []},
            "events": [],
        }
        reply = self.policy.act(state)
        claims = [a for a in reply["actions"] if a.get("type") == "claim"]
        self.assertEqual(claims, [])


if __name__ == "__main__":
    unittest.main()
