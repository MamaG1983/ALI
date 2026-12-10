"""Deterministic offline regression tests. No external service or account required."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

import bot_candidate as candidate
import minisim_protocol as sim


def small_state():
    walls = [[x, 0] for x in range(7)] + [[x, 5] for x in range(7)]
    walls += [[0, y] for y in range(1, 5)] + [[6, y] for y in range(1, 5)]
    return {
        "type": "game_state", "round": 0, "max_rounds": 300,
        "action_status": "ok", "grid": {"width": 7, "height": 6, "walls": walls},
        "bots": [
            {"id": 0, "position": [2, 1], "inventory": []},
            {"id": 1, "position": [2, 3], "inventory": []},
        ],
        "items": [{"id": "milk_0", "type": "milk", "position": [2, 2],
                   "department": "dairy", "fixture": "fridge"}],
        "trucks": [{"id": 0, "bay": [4, 0], "load_cells": [[4, 1]],
                    "state": "docked", "rounds_until_back": 0,
                    "order": {"id": "order_0", "items_required": ["milk", "milk"],
                              "items_delivered": [], "complete": False}}],
        "score": 0, "orders_completed": 0, "total_orders": 1,
    }


class CandidateTests(unittest.TestCase):
    def setUp(self):
        candidate.STATIC_CACHE.clear()
        candidate.LAST_POS.clear()
        candidate.LAST_ACT.clear()
        candidate.STUCK_COUNT.clear()
        candidate.PREV2_POS.clear()
        candidate.BOUNCE_COUNT.clear()
        candidate.FORCE_DELIVERY.clear()
        candidate.STATS.update({"not_ok": 0, "errors": 0, "slowest": 0.0})

    def test_repeated_pickups_from_same_infinite_shelf(self):
        actions = candidate.safe_actions(small_state())
        self.assertEqual([a["action"] for a in actions], ["pick_up", "pick_up"])
        self.assertEqual([a.get("item_id") for a in actions], ["milk_0", "milk_0"])
        self.assertEqual(candidate.STATS["errors"], 0)

    def test_static_cache_rebuilt_when_item_moves_but_count_stays_same(self):
        first = small_state()
        cache1 = candidate.get_static_data(first)
        self.assertIn((2, 2), cache1["blocked"])
        second = copy.deepcopy(first)
        second["items"][0]["position"] = [3, 2]
        cache2 = candidate.get_static_data(second)
        self.assertIn((3, 2), cache2["blocked"])
        self.assertNotIn((2, 2), cache2["blocked"])

    def test_null_countdown_is_handled_defensively(self):
        state = small_state()
        state["trucks"][0]["rounds_until_back"] = None
        actions = candidate.safe_actions(state)
        self.assertEqual(len(actions), 2)
        self.assertEqual(candidate.STATS["errors"], 0)

    def test_null_order_is_valid(self):
        state = small_state()
        state["trucks"][0]["order"] = None
        actions = candidate.safe_actions(state)
        self.assertEqual(len(actions), 2)
        self.assertEqual(candidate.STATS["errors"], 0)

    def test_two_cell_oscillation_triggers_delivery_rescue(self):
        state = small_state()
        state["bots"] = [{"id": 0, "position": [2, 1], "inventory": ["milk"]}]
        for rnd, pos in enumerate(([2, 1], [3, 1], [2, 1], [3, 1],
                                   [2, 1], [3, 1])):
            state["round"] = rnd
            state["bots"][0]["position"] = pos
            candidate.safe_actions(state)
        self.assertTrue(candidate.FORCE_DELIVERY.get(0))
        self.assertEqual(candidate.STATS["errors"], 0)

    def test_seed_11_easy_is_no_longer_permanent_zero(self):
        score, _, errors = sim.run(candidate, "easy", 11)
        self.assertGreater(score, 0)
        self.assertEqual(errors, 0)

    def test_stdin_stdout_wire_protocol(self):
        state = small_state()
        payload = "\n".join(map(json.dumps, [
            {"type": "hello", "protocol_version": 1},
            state,
            {"type": "game_over", "score": 0, "rounds_used": 1,
             "items_delivered": 0, "orders_completed": 0, "end_reason": "completed"},
        ])) + "\n"
        result = subprocess.run([sys.executable, "-u", str(Path(__file__).with_name("bot_candidate.py"))],
                                input=payload, text=True, capture_output=True, timeout=5, check=True)
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(replies[0], {"type": "ready", "protocol_version": 1})
        self.assertEqual(replies[1]["round"], 0)
        self.assertEqual(len(replies[1]["actions"]), 2)
        self.assertEqual(len(replies), 2)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
