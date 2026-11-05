"""Inspect three low-score cases using the unmodified official engine and transport.

Run with the Python environment where the official grocerybot wheel is installed.
This is local play only; no service requests, credentials, or ranked attempts.
"""
import argparse
import asyncio
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import time

from game.session import GameSession, RESPONSE_TIMEOUT, WALL_CLOCK_LIMIT, WALL_CLOCK_LIMITS
from game.version import RULESET_ID
from grocerybot.runner import BotProcess


async def inspect(root, filename, store, map_seed, order_seed):
    session = GameSession(store, map_seed, order_seed)
    stationary = Counter()
    longest_stationary = Counter()
    actions_count = Counter()
    response_ms = []
    last_score_round = 0
    all_wait_streak = longest_all_wait = 0
    snapshots = []
    deadline = time.monotonic() + WALL_CLOCK_LIMITS.get(store, WALL_CLOCK_LIMIT)
    async with BotProcess([sys.executable, "-u", str(root / filename)], root) as bot:
        while session.engine.round_num < session.engine.max_rounds:
            state = json.loads(json.dumps(session.observe()))
            before = {b["id"]: tuple(b["position"]) for b in state["bots"]}
            start = time.monotonic()
            remaining = deadline - start
            if remaining <= 0:
                raise RuntimeError("Official game wall-clock limit exceeded")
            reply = await bot.respond(state, min(RESPONSE_TIMEOUT, remaining))
            response_ms.append(1000 * (time.monotonic() - start))
            actions_count.update(a.get("action", "missing") for a in reply["actions"])
            all_wait = all(a.get("action") == "wait" for a in reply["actions"])
            all_wait_streak = all_wait_streak + 1 if all_wait else 0
            longest_all_wait = max(longest_all_wait, all_wait_streak)
            score = session.engine.score
            session.advance(reply)
            if session.engine.score != score:
                last_score_round = session.engine.round_num
            for b in session.engine.bots:
                stationary[b.id] = stationary[b.id] + 1 if (b.x, b.y) == before[b.id] else 0
                longest_stationary[b.id] = max(longest_stationary[b.id], stationary[b.id])
            if session.engine.round_num % 50 == 0:
                snapshots.append({"round": session.engine.round_num, "score": session.engine.score,
                                  "bots": [{"id": b.id, "pos": [b.x, b.y], "inventory": list(b.inventory)}
                                           for b in session.engine.bots]})
        result = session.result("completed")
        await bot.finish(result, status="completed")
        logs = "".join(bot.lines)
    result.update(store=store, map_seed=map_seed, order_seed=order_seed,
                  bot=filename, source_sha256=hashlib.sha256((root / filename).read_bytes()).hexdigest(),
                  failed_actions=session.engine.wasted, action_counts=dict(actions_count),
                  last_score_round=last_score_round,
                  final_score_stagnation_rounds=session.engine.round_num - last_score_round,
                  longest_all_wait_streak=longest_all_wait,
                  longest_stationary_by_bot=dict(longest_stationary),
                  response_p95_ms=sorted(response_ms)[min(len(response_ms) - 1, int(len(response_ms) * .95))],
                  response_max_ms=max(response_ms), bot_stderr=logs, snapshots=snapshots)
    if "Traceback" in logs:
        raise RuntimeError("Caught bot exception in diagnostic run")
    return result


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    rows = []
    for store, map_seed, order_seed in (("hard", 991, 1991), ("expert", 317, 1317),
                                        ("nightmare", 101, 1101)):
        for filename in ("bot_v40.py", "bot.py", "bot_v41_no_endgame.py"):
            row = await inspect(root, filename, store, map_seed, order_seed)
            rows.append(row)
            print(json.dumps({k: row[k] for k in ("store", "bot", "score", "last_score_round",
                "final_score_stagnation_rounds", "longest_all_wait_streak", "failed_actions")}), flush=True)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps({"ruleset": RULESET_ID, "cases": rows}, indent=2) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
