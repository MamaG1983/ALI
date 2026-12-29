"""python3 -m unittest discover -s .github/scripts   (offline, uses fake responses)"""
import io
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import leaderboard as lb

KEY = "gb2_test-not-a-real-key"
ME = {"signedIn": True, "id": "p7", "name": "Real Person", "email": "someone@example.com", "rating": 1003, "rankedGames": 16}
BOARD = {"season": "s1", "rows": [
    {"id": "p1", "name": "A", "rating": 1250, "games": 20},
    {"id": "p2", "name": "B", "rating": 1190, "games": 18},
    {"id": "p3", "name": "C", "rating": 1120, "games": 22},
    {"id": "p4", "name": "D", "rating": 1050, "games": 15},
    {"id": "p7", "name": "Real Person", "rating": 1003, "games": 16},
]}


def run(responses):
    def fake(path, key):
        assert key == KEY
        return responses.get(path, (401, None))
    buf = io.StringIO()
    with patch.object(lb, "fetch", fake), patch.dict(os.environ, {"GROCERYBOT_API_KEY": KEY}, clear=False), redirect_stdout(buf):
        os.environ.pop("GITHUB_STEP_SUMMARY", None)
        code = lb.main()
    return code, buf.getvalue()


class Leaderboard(unittest.TestCase):
    def test_finds_own_row_and_gap(self):
        code, out = run({"/api/me": (200, ME), "/api/leaderboard": (200, BOARD)})
        self.assertEqual(code, 0)
        self.assertIn("Vår plass: 5, rating 1003", out)
        self.assertIn("Rating for 3. plass: 1120", out)
        self.assertIn("Avstand til 3. plass: +117", out)

    def test_prints_no_names_mail_or_key(self):
        _, out = run({"/api/me": (200, ME), "/api/leaderboard": (200, BOARD)})
        for secret in ("Real Person", "someone@example.com", KEY, "p7"):
            self.assertNotIn(secret, out)

    def test_name_keyed_dict_shows_count_only(self):
        _, out = run({"/api/leaderboard": (200, {"someone@example.com": {"rating": 1}})})
        self.assertNotIn("someone@example.com", out)

    def test_all_refused_exits_1(self):
        code, out = run({})
        self.assertEqual(code, 1)
        self.assertIn("HTTP 401", out)


if __name__ == "__main__":
    unittest.main()
