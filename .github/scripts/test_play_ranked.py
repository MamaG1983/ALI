"""python3 -m unittest discover -s .github/scripts   (offline, uses a fake client)"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import play_ranked as pr

FAKE = """import pathlib, sys
state = pathlib.Path(sys.argv[1]); n = int(state.read_text()); state.write_text(str(n + 1))
code, text = {script!r}[min(n, {last})]
print(text, file=sys.stderr); sys.exit(code)
"""
MOVED = "Connection closed (1012): Checking in through another game server. Reconnecting… Retrying…\n"
CHECKED = "Checked in · Starts 2026-12-21T19:00+01:00 · Keep this terminal open.\n"
PLAYED = (0, MOVED + CHECKED + "Game over: 18656 points, 152 delivered.")
TOKEN = (1, "Connection closed (4001): Invalid or revoked API token. Create a new one on your account page.")
EARLY = (0, "Next ranked slot: 19:00\nRun grocerybot ranked when check-in opens.")
NETWORK = (1, "Could not load the ranked schedule. Check https://grocerybot.no/#next-game-title and retry.")
DROPPED = (1, CHECKED + "Could not reconnect for 120 seconds. Run this command again to rejoin your seat.")


class PlayRanked(unittest.TestCase):
    def run_script(self, *script):
        """Return (exit code, number of client starts)."""
        with tempfile.TemporaryDirectory() as tmp:
            state, client = Path(tmp, "n"), Path(tmp, "client.py")
            state.write_text("0")
            client.write_text(FAKE.format(script=script, last=len(script) - 1), encoding="utf-8")
            now = [0.0]
            env = {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}
            with patch.dict(os.environ, {**env, "PYTHONIOENCODING": "utf-8"}, clear=True):
                code = pr.play([sys.executable, str(client), str(state)],
                               sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0])
            return code, int(state.read_text())

    def test_played(self):
        self.assertEqual(self.run_script(PLAYED), (0, 1))

    def test_temporary_error_is_retried(self):
        self.assertEqual(self.run_script(NETWORK, NETWORK, PLAYED), (0, 3))

    def test_lost_connection_rejoins(self):
        self.assertEqual(self.run_script(DROPPED, PLAYED), (0, 2))

    def test_bad_token_stops_at_once(self):
        self.assertEqual(self.run_script(TOKEN, PLAYED), (1, 1))

    def test_final_refusal_is_not_retried(self):
        for code in (1000, 4003):
            self.assertEqual(self.run_script((0, f"Connection closed ({code}): Seat taken."), PLAYED), (1, 1))

    def test_exit_zero_without_a_match_is_a_failure(self):
        self.assertEqual(self.run_script((0, "Ranked is disabled or no slot is scheduled.")), (1, 1))

    def test_too_early_waits_then_plays(self):
        self.assertEqual(self.run_script(EARLY, EARLY, PLAYED), (0, 3))

    def test_too_early_gives_up_after_15_minutes(self):
        self.assertEqual(self.run_script(EARLY), (1, 16))

    def test_match_missed_does_not_wait_for_the_next_one(self):
        self.assertEqual(self.run_script(DROPPED, EARLY, PLAYED), (1, 2))

    def test_permanent_network_error_ends(self):
        code, starts = self.run_script(NETWORK)
        self.assertEqual(code, 1)
        self.assertLess(starts, 100)

    def test_key_check_never_raises(self):
        pr.check_key("x", "http://127.0.0.1:9/")


if __name__ == "__main__":
    unittest.main()
