"""python3 -m unittest discover -s .github/scripts   (offline, uses a fake client)"""
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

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
EARLY = (0, "Next ranked slot: 2026-12-20T19:00+01:00 · Check-in opens 18:45 CET.\n"
            "Run grocerybot ranked when check-in opens.")
EARLY_TOMORROW = (0, "Next ranked slot: 2026-12-21T19:00+01:00 · Check-in opens 18:45 CET.\n"
                     "Run grocerybot ranked when check-in opens.")
NETWORK = (1, "Could not load the ranked schedule. Check https://grocerybot.no/#next-game-title and retry.")
DROPPED = (1, CHECKED + "Could not reconnect for 120 seconds. Run this command again to rejoin your seat.")


def no_seat(slot, before=""):
    """The log of 29.12 15:11: the 15:00 slot was still open for other lobbies after our match."""
    return (1, f"Ranked lobby: https://grocerybot.no/lobby?slot=scheduled-{int(slot.timestamp() * 1000)}\n" + MOVED + before
            + "Connection closed (4003): You do not have an open seat in this ranked slot.")


def outside_window(slot):
    """The log of 30.12 11:11: same situation after the 11:00 match, but another text."""
    return (1, no_seat(slot)[1].replace("You do not have an open seat in this ranked slot.",
                                        "Outside the ranked check-in window. See /api/ranked for the next slot."))


def inactive_room(slot):
    """The log of 30.12 19:10: same situation after the 19:00 match, with 4001 and a third text."""
    return (1, no_seat(slot)[1].replace("(4003): You do not have an open seat in this ranked slot.",
                                        "(4001): Use the command from Connect your AI in an active room."))


OSLO = ZoneInfo("Europe/Oslo")
SLOT_15 = datetime(2026, 12, 20, 15, 0, tzinfo=OSLO)


class PlayRanked(unittest.TestCase):
    def run_script(self, *script, start_wall=None, waits=None, clock_scale=1):
        """Return (exit code, number of client starts)."""
        with tempfile.TemporaryDirectory() as tmp:
            state, client = Path(tmp, "n"), Path(tmp, "client.py")
            state.write_text("0")
            client.write_text(FAKE.format(script=script, last=len(script) - 1), encoding="utf-8")
            now = [0.0]
            wall = [(start_wall or datetime(2026, 12, 20, 15, 25,
                                             tzinfo=ZoneInfo("Europe/Oslo"))).timestamp()]
            env = {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}
            with patch.dict(os.environ, {**env, "PYTHONIOENCODING": "utf-8"}, clear=True):
                def fake_sleep(seconds):
                    now[0] += seconds * clock_scale
                    wall[0] += seconds * clock_scale
                    if waits is not None:
                        waits.append(seconds)

                code = pr.play([sys.executable, str(client), str(state)],
                               sleep=fake_sleep, clock=lambda: now[0], wall_clock=lambda: wall[0])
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

    def test_previous_slot_still_running_waits_for_the_next(self):
        waits = []
        self.assertEqual(self.run_script(no_seat(SLOT_15), no_seat(SLOT_15), EARLY, PLAYED, waits=waits,
                                         start_wall=datetime(2026, 12, 20, 15, 11, tzinfo=OSLO)), (0, 4))
        self.assertEqual(waits, [60, 60, 3 * 60 * 60 + 32 * 60 + 2])

    def test_outside_window_in_a_started_slot_waits_for_the_next(self):
        waits = []
        self.assertEqual(self.run_script(outside_window(SLOT_15), no_seat(SLOT_15), EARLY, PLAYED, waits=waits,
                                         start_wall=datetime(2026, 12, 20, 15, 11, tzinfo=OSLO)), (0, 4))
        self.assertEqual(waits, [60, 60, 3 * 60 * 60 + 32 * 60 + 2])

    def test_inactive_room_in_a_started_slot_waits_for_the_next(self):
        waits = []
        self.assertEqual(self.run_script(inactive_room(SLOT_15), no_seat(SLOT_15), EARLY, PLAYED, waits=waits,
                                         start_wall=datetime(2026, 12, 20, 15, 11, tzinfo=OSLO)), (0, 4))
        self.assertEqual(waits, [60, 60, 3 * 60 * 60 + 32 * 60 + 2])

    def test_inactive_room_before_the_slot_starts_is_final(self):
        self.assertEqual(self.run_script(inactive_room(SLOT_15), PLAYED,
                                         start_wall=datetime(2026, 12, 20, 14, 50, tzinfo=OSLO)), (1, 1))

    def test_inactive_room_after_our_own_checkin_is_final(self):
        checked = (1, inactive_room(SLOT_15)[1].replace(MOVED, MOVED + CHECKED))
        self.assertEqual(self.run_script(checked, PLAYED,
                                         start_wall=datetime(2026, 12, 20, 15, 1, tzinfo=OSLO)), (1, 1))

    def test_bad_token_or_closed_on_purpose_in_a_started_slot_is_final(self):
        lobby = no_seat(SLOT_15)[1].split("Connection closed (4003)")[0]
        for text in (TOKEN[1], "Connection closed (1000): Closed on purpose."):
            self.assertEqual(self.run_script((1, lobby + text), PLAYED,
                                             start_wall=datetime(2026, 12, 20, 15, 11, tzinfo=OSLO)), (1, 1))

    def test_outside_window_before_the_slot_starts_is_final(self):
        self.assertEqual(self.run_script(outside_window(SLOT_15), PLAYED,
                                         start_wall=datetime(2026, 12, 20, 14, 50, tzinfo=OSLO)), (1, 1))

    def test_seat_held_by_another_client_in_a_started_slot_is_final(self):
        taken = (1, no_seat(SLOT_15)[1].replace("You do not have an open seat in this ranked slot.",
                                                "This seat's AI is already connected."))
        self.assertEqual(self.run_script(taken, PLAYED,
                                         start_wall=datetime(2026, 12, 20, 15, 11, tzinfo=OSLO)), (1, 1))

    def test_no_seat_in_a_slot_that_has_not_started_is_final(self):
        self.assertEqual(self.run_script(no_seat(SLOT_15), PLAYED,
                                         start_wall=datetime(2026, 12, 20, 14, 50, tzinfo=OSLO)), (1, 1))

    def test_no_seat_after_our_own_checkin_is_final(self):
        start = datetime(2026, 12, 20, 15, 1, tzinfo=OSLO)
        self.assertEqual(self.run_script(no_seat(SLOT_15, CHECKED), PLAYED, start_wall=start), (1, 1))
        self.assertEqual(self.run_script(DROPPED, no_seat(SLOT_15), PLAYED, start_wall=start), (1, 2))

    def test_slot_that_never_closes_ends(self):
        code, starts = self.run_script(no_seat(SLOT_15), start_wall=datetime(2026, 12, 20, 15, 11, tzinfo=OSLO))
        self.assertEqual((code, starts), (1, 50))

    def test_exit_zero_without_a_match_is_a_failure(self):
        self.assertEqual(self.run_script((0, "Ranked is disabled or no slot is scheduled.")), (1, 1))

    def test_too_early_waits_then_plays(self):
        self.assertEqual(self.run_script(EARLY, EARLY, PLAYED), (0, 3))

    def test_delayed_start_waits_until_next_checkin_then_plays(self):
        waits = []
        self.assertEqual(self.run_script(EARLY, PLAYED, waits=waits), (0, 2))
        self.assertEqual(waits, [3 * 60 * 60 + 20 * 60 + 2])

    def test_next_day_checkin_is_too_far_and_fails_without_waiting(self):
        waits = []
        self.assertEqual(self.run_script(EARLY_TOMORROW, waits=waits), (1, 1))
        self.assertEqual(waits, [])

    def test_match_missed_does_not_wait_for_the_next_one(self):
        self.assertEqual(self.run_script(DROPPED, EARLY, PLAYED), (1, 2))

    def test_permanent_network_error_ends(self):
        code, starts = self.run_script(NETWORK, clock_scale=60)
        self.assertEqual(code, 1)
        self.assertLess(starts, 100)

    def test_key_check_never_raises(self):
        pr.check_key("x", "http://127.0.0.1:9/")


if __name__ == "__main__":
    unittest.main()
