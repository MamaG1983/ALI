"""Exercise the ranked planner without a map, network or game client."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock

path = Path(__file__).resolve().parents[2] / "grocerybot_v2_town" / "town_ai.py"
spec = importlib.util.spec_from_file_location("ranked_town", path)
bot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bot)


class ClaimLimitTest(unittest.TestCase):
    def test_limit_during_planning(self):
        for limit, expected in [(None, 10), (0, 0), (1, 1), (7, 7), (10, 10), (15, 10)]:
            with self.subTest(limit=limit):
                p = bot.Policy.__new__(bot.Policy)
                p.rules = {} if limit is None else {"max_claims_per_tick": limit}
                p.me, p.dep_est, p.max_cands = "me", {}, 40
                p.budget, p.pick_rate, p.min_gain = float("inf"), 3, 0
                p.lam, p.idle_relief, p.min_trip = 7, 1, -80
                p.roads = Mock(addr=[])
                p.update_traffic = Mock()
                p.robots, p.routes = Mock(return_value=[]), Mock(return_value=[])
                p.value = lambda seq, *_: len(seq)
                batches = []

                def evaluate(seq, *_):
                    batches.append(len(seq))
                    return seq, (0, 1, [])

                def insert(seq, oid, *_):
                    self.assertLess(sum(batches) + len(seq), expected)
                    return len(seq) + 1, seq + [oid]

                p.best_order = evaluate
                p.insert_best = insert
                state = dict(type="state", tick=0, bots=[],
                             trucks=[dict(id=i, owner="me", status="docked", queue=[], cargo=[])
                                     for i in range(5)],
                             orders=[dict(id=i, status="open", expires_tick=45, items_required=["x"])
                                     for i in range(30)])
                for _ in range(2):
                    batches.clear()
                    claims = p.act(state)["actions"]
                    self.assertEqual(len(claims), expected)
                    self.assertEqual(len({a["order"] for a in claims}), expected)
                    # Check the planner itself, not just the outgoing action count.
                    self.assertEqual(sum(batches), expected)
                    state["tick"] += 1


if __name__ == "__main__":
    unittest.main()
