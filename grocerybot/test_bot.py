"""Offline regression tests for v4.1; stdlib only."""
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

bot = importlib.import_module(os.environ.get("BOT_MODULE", "bot"))


def state():
    return {
        "type": "game_state", "round": 0, "max_rounds": 300,
        "action_status": "ok",
        "grid": {"width": 8, "height": 7, "walls": []},
        "items": [{"id": "milk", "type": "milk", "position": [2, 2]}],
        "bots": [{"id": 0, "position": [1, 2], "inventory": []}],
        "trucks": [{"id": 0, "load_cells": [[6, 1]], "state": "docked",
                    "rounds_until_back": 0,
                    "order": {"id": "o0", "items_required": ["milk"],
                              "items_delivered": [], "complete": False}}],
    }


class BotTests(unittest.TestCase):
    def setUp(self):
        for name in ("STATIC_CACHE", "LAST_POS", "LAST_ACT", "STUCK_COUNT",
                     "PREV_TARGET", "PREV_COMMIT", "RIGHT_OF_WAY"):
            getattr(bot, name).clear()
        bot.STATS.update(not_ok=0, errors=0, slowest=0.0)

    def test_weighted_path_avoids_expensive_nearest_goal(self):
        # Down is two moves but costs five; right is three moves and costs three.
        blocked = {(x, y) for x in range(6) for y in range(5)
                   if (x, y) not in {(1, 1), (1, 2), (1, 3), (2, 1), (3, 1), (4, 1)}}
        dmap = bot.dijkstra({(1, 3), (4, 1)}, blocked, 6, 5, {(1, 2): 3})
        self.assertEqual(dmap[(1, 1)], 3)
        self.assertEqual(bot.nearest_spot((1, 1), dmap), (4, 1))

    def test_cache_detects_layout_change_with_same_counts(self):
        s = state()
        bot.get_static_data(s)
        s["items"][0]["position"] = [3, 2]
        self.assertIn((3, 2), bot.get_static_data(s)["blocked"])
        self.assertNotIn((2, 2), bot.get_static_data(s)["blocked"])

    def test_cache_detects_item_id_change(self):
        s = state()
        bot.get_static_data(s)
        s["items"][0]["id"] = "new_milk"
        self.assertEqual(bot.decide_actions(s)[0].get("item_id"), "new_milk")

    def test_round_zero_resets_movement_history(self):
        s = state()
        s["bots"][0]["position"] = [0, 3]
        bot.LAST_POS[0] = (0, 3)
        bot.LAST_ACT[0] = "move_up"
        bot.STUCK_COUNT[0] = 99
        bot.decide_actions(s)
        self.assertLess(bot.STUCK_COUNT.get(0, 0), 99)

    def test_complete_order_is_not_a_pickup_target(self):
        s = state()
        s["trucks"][0]["order"]["complete"] = True
        actions = bot.decide_actions(s)
        self.assertNotEqual(actions[0]["action"], "pick_up")

    def test_same_shelf_can_supply_two_bots(self):
        s = state()
        s["trucks"][0]["load_cells"] = [[2, 0]]
        s["bots"].append({"id": 1, "position": [3, 2], "inventory": []})
        s["trucks"][0]["order"]["items_required"] = ["milk", "milk"]
        self.assertEqual([a["action"] for a in bot.decide_actions(s)], ["pick_up", "pick_up"])

    def test_null_countdown_and_order(self):
        for null_order in (False, True):
            with self.subTest(null_order=null_order):
                self.setUp()
                s = state()
                s["trucks"][0]["rounds_until_back"] = None
                if null_order:
                    s["trucks"][0]["order"] = None
                self.assertEqual(len(bot.safe_actions(s)), 1)
                self.assertEqual(bot.STATS["errors"], 0)

    def test_stacked_spawn_does_not_block_incoming_carrier(self):
        s = state()
        s["trucks"][0]["load_cells"] = [[6, 5]]
        s["bots"] = [{"id": 0, "position": [5, 5], "inventory": ["milk"]},
                     {"id": 1, "position": [6, 5], "inventory": []},
                     {"id": 2, "position": [6, 5], "inventory": []}]
        self.assertEqual(bot.decide_actions(s)[0]["action"], "move_right")

    def test_endgame_delivers_carried_item_instead_of_impossible_pickup(self):
        s = state()
        s["round"] = 298
        s["bots"] = [{"id": 0, "position": [5, 1], "inventory": ["milk"]}]
        s["trucks"][0]["order"]["items_required"] = ["milk", "milk"]
        self.assertEqual(bot.decide_actions(s)[0]["action"], "move_right")

    def test_endgame_allows_pickup_that_fits_exactly(self):
        s = state()
        s["round"] = 297
        s["trucks"][0]["load_cells"] = [[1, 1]]
        self.assertEqual(bot.decide_actions(s)[0]["action"], "pick_up")

    def test_endgame_skips_truck_returning_after_last_load_opportunity(self):
        s = state()
        s["round"] = 297
        s["trucks"][0].update(state="away", rounds_until_back=3)
        self.assertNotEqual(bot.decide_actions(s)[0]["action"], "pick_up")

    def test_boxed_queue_allows_opposing_bot_to_retreat(self):
        fixture = Path(__file__).parent / "fixtures/hard-991-1991-round-99.json"
        s = json.loads(fixture.read_text())
        actions = {a["bot"]: a["action"] for a in bot.decide_actions(s)}
        # Bot 3 cannot retreat because bot 4 queues behind it. Bot 2 must
        # retreat north, allowing the two loaded carriers to follow in ID order.
        self.assertEqual(actions[2], "move_up")
        self.assertEqual(actions[3], "move_up")
        self.assertEqual(actions[4], "move_up")

    def test_stdin_stdout_protocol(self):
        payload = "\n".join(json.dumps(m) for m in [
            {"type": "hello", "protocol_version": 1}, state(),
            {"type": "game_over", "score": 0}]) + "\n"
        result = subprocess.run([sys.executable, "-u", bot.__file__], input=payload,
                                text=True, capture_output=True, timeout=5, check=True)
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(replies), 2)
        self.assertEqual(replies[0], {"type": "ready", "protocol_version": 1})
        self.assertEqual(replies[1]["round"], 0)
        self.assertEqual(len(replies[1]["actions"]), 1)
        self.assertNotIn("Traceback", result.stderr)

    def test_non_object_json_does_not_crash_protocol_process(self):
        payload = 'null\n[]\n42\n' + json.dumps({"type": "hello", "protocol_version": 1}) + '\n'
        result = subprocess.run([sys.executable, "-u", bot.__file__], input=payload,
                                text=True, capture_output=True, timeout=5, check=True)
        self.assertEqual(json.loads(result.stdout), {"type": "ready", "protocol_version": 1})
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()

