"""Protocol and engine-selection tests for bot_v11 (stdlib only)."""
import json
import os
import subprocess
import sys
import unittest

import bot_v11

HERE = os.path.dirname(os.path.abspath(__file__))


def state(n_bots, rnd=0):
    walls = [[x, y] for x in range(8) for y in range(6) if x in (0, 7) or y in (0, 5)]
    return {
        "type": "game_state", "round": rnd, "max_rounds": 300, "action_status": "ok",
        "grid": {"width": 8, "height": 6, "walls": walls},
        "bots": [{"id": i, "position": [6, 4], "inventory": []} for i in range(n_bots)],
        "items": [{"id": "item_0", "type": "milk", "position": [3, 3]}],
        "trucks": [{"id": 0, "bay": [2, 0], "load_cells": [[1, 1], [2, 1], [3, 1]], "state": "docked",
                    "rounds_until_back": 0,
                    "order": {"id": "o1", "items_required": ["milk"], "items_delivered": [], "complete": False}}],
        "score": 0, "orders_completed": 0, "total_orders": 1,
    }


class V11Tests(unittest.TestCase):
    def setUp(self):
        bot_v11.reset()

    def test_small_store_uses_v10(self):
        actions = bot_v11.decide(state(3))
        self.assertEqual(bot_v11.ENGINE["name"], "v10")
        self.assertEqual(sorted(a["bot"] for a in actions), [0, 1, 2])

    def test_crowded_store_uses_v42(self):
        actions = bot_v11.decide(state(bot_v11.CROWDED_BOTS))
        self.assertEqual(bot_v11.ENGINE["name"], "v4.2")
        self.assertEqual(len(actions), bot_v11.CROWDED_BOTS)

    def test_engine_is_chosen_again_for_a_new_game(self):
        bot_v11.decide(state(20))
        bot_v11.decide(state(2))
        self.assertEqual(bot_v11.ENGINE["name"], "v10")

    def test_subprocess_protocol(self):
        lines = [json.dumps({"type": "hello", "protocol_version": 1}), "[1, 2]", "not json",
                 json.dumps(state(2)), json.dumps({"type": "game_over", "score": 0})]
        proc = subprocess.run([sys.executable, "-u", os.path.join(HERE, "bot_v11.py")],
                              input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=20)
        out = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual(out[0], {"type": "ready", "protocol_version": 1})
        self.assertEqual(out[1]["round"], 0)
        self.assertEqual(len(out[1]["actions"]), 2)
        self.assertNotIn("Traceback", proc.stderr)


if __name__ == "__main__":
    unittest.main()
