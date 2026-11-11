"""MamaG Grocery Bot v11: picks the stronger engine for the store.

Stdout is JSON; logs go to stderr.

bot_v10 scores higher in stores with up to 10 robots, but stalls in some
Nightmare games. bot_v42 has no stalls with 20 robots. Stores are fixed per
difficulty, so the engine is chosen once per game from the number of robots.
Needs bot_v10.py and bot_v42.py next to this file.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bot_v10  # noqa: E402
import bot_v42  # noqa: E402

CROWDED_BOTS = 12   # at or above this many robots, use the v4.2 planner
STATS = {"errors": 0, "slowest": 0.0, "not_ok": 0}
ENGINE = {}


def log(*args):
    print(*args, file=sys.stderr, flush=True)


def reset():
    ENGINE.clear()
    bot_v10.reset()
    for name in ("STATIC_CACHE", "LAST_POS", "LAST_ACT", "STUCK_COUNT",
                 "PREV_TARGET", "PREV_COMMIT", "RIGHT_OF_WAY"):
        getattr(bot_v42, name).clear()
    for stats in (STATS, bot_v10.STATS, bot_v42.STATS):
        stats.update(errors=0, slowest=0.0, not_ok=0)


def decide(state):
    if "name" not in ENGINE or state.get("round") == 0:
        crowded = len(state.get("bots", [])) >= CROWDED_BOTS
        ENGINE["name"] = "v4.2" if crowded else "v10"
        ENGINE["decide"] = bot_v42.safe_actions if crowded else bot_v10.decide
        ENGINE["stats"] = bot_v42.STATS if crowded else bot_v10.STATS
    actions = ENGINE["decide"](state)
    STATS.update(ENGINE["stats"])
    return actions


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            log("invalid JSON from CLI:", line[:200])
            continue
        if not isinstance(message, dict):
            log("expected a JSON object from CLI")
            continue
        kind = message.get("type")
        if kind == "hello":
            reset()
            print(json.dumps({"type": "ready", "protocol_version": 1}), flush=True)
        elif kind == "game_state":
            print(json.dumps({"round": message["round"], "actions": decide(message)}), flush=True)
        elif kind in ("game_over", "game_end"):
            log(f"end: {json.dumps(message)} | engine={ENGINE.get('name')} errors={STATS['errors']} "
                f"not_ok={STATS['not_ok']} slowest={STATS['slowest']:.3f}s")
            break


if __name__ == "__main__":
    main()
