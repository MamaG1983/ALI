"""Offline lobby with many bots: N in-process bots play one engine Match.

The official CLI only offers practice against one built-in rival. Ranked has up to
10 players, and contested claims only show up when many bots want the same orders.
This runs any number of seats with the official engine (from the installed CLI).

usage:
  python3 lobby.py TOWN SEED SEAT [SEAT ...]
  SEAT = label=path/to/bot.py[:ENV=VALUE,ENV=VALUE]

A bot file must define Policy(match_start) with .act(state) -> {"tick", "actions"},
like grocerybot_v2_town/town_ai.py. Environment values are set while that seat's module
loads, so module-level switches can differ per seat. Prints one JSON line.

Not every town fits 9 shops (Grimstad and Molde do not); those raise an error.
"""
import importlib.util
import json
import os
import sys
import time

PYZ = os.environ.get("GROCERYBOT_PYZ", os.path.expanduser("~/.local/share/grocerybot/cli/grocerybot.pyz"))
sys.path.insert(0, PYZ)
import engine.towns as _towns  # noqa: E402

_towns.CACHE_DIR = os.environ.get("GROCERYBOT_TOWNS", os.path.expanduser("~/.cache/grocerybot/towns"))
from engine.match import Match  # noqa: E402


def load(path, tag, env):
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        spec = importlib.util.spec_from_file_location(f"seat_{tag}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return mod


def run(town, seed, seats, difficulty="medium"):
    players, mods = [], {}
    for i, spec in enumerate(seats):
        label, rest = spec.split("=", 1)
        path, _, envs = rest.partition(":")
        env = dict(kv.split("=", 1) for kv in envs.split(",") if kv)
        pid = f"p{i}"
        players.append({"id": pid, "name": label})
        mods[pid] = (label, load(path, pid, env))
    match = Match(difficulty, seed, players, match_id=f"lobby-{town}-{seed}", town=town)
    policies = {pid: mod.Policy(match.start(pid)) for pid, (_, mod) in mods.items()}
    slowest = dict.fromkeys(policies, 0.0)
    lost = dict.fromkeys(policies, 0)
    crashes = dict.fromkeys(policies, 0)
    while not match.finished:
        actions = {}
        for pid, policy in policies.items():
            t0 = time.time()
            try:
                actions[pid] = policy.act(match.observation(pid))
            except Exception as exc:  # like the real client: a crash is an empty tick
                crashes[pid] += 1
                print(f"crash {pid} tick {match.round}: {exc!r}", file=sys.stderr)
                actions[pid] = {"tick": match.round, "actions": []}
            slowest[pid] = max(slowest[pid], time.time() - t0)
        match.step(actions, {})
        for pid in policies:
            lost[pid] += sum(r["reason"].startswith("Contested") for r in match.state["rejected"].get(pid, []))
    return {"town": town, "seed": seed, "seats": [
        {"seat": pid, "label": mods[pid][0], "score": p["score"], "delivered": p["delivered"],
         "on_time": p["on_time"], "contested_lost": lost[pid], "crashes": crashes[pid],
         "slowest_ms": round(slowest[pid] * 1000), "summary": match.report(pid)["summary"]}
        for pid, p in match.state["players"].items()]}


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1], int(sys.argv[2]), sys.argv[3:])))
