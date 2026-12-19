"""Offline paired multiplayer benchmark using the pinned Grocery Bot v2 engine."""
import argparse
from collections import Counter
import importlib
import json
from pathlib import Path
import sys
import time

def run(client, town, seed, module, opponents, ticks):
    sys.path.insert(0, str(Path(client).resolve()))
    from engine import towns
    from engine.simulation import create_match, match_start, observe, step
    from engine.bots import ReferenceBot
    towns.CACHE_DIR = Path.home() / ".cache/grocerybot/towns"
    players = [{"id": "you", "name": module}] + [
        {"id": f"r{i}", "name": f"Rival {i}"} for i in range(4)]
    state = create_match(seed=seed, players=players, difficulty="medium",
                         town=town, ticks=ticks)
    assert state["version"] == "grocerybot-v2.11", state["version"]
    player = importlib.import_module(module).Policy(match_start(state, "you"))
    bots = {pid: (ReferenceBot if opponents == "reference" else
            importlib.import_module("town_ai_base").Policy)(match_start(state, pid))
            for pid in state["players"] if pid != "you"}
    rejected = Counter()
    attempted, max_ms, over_budget = 0, 0, 0
    start = time.monotonic()
    for _ in range(ticks):
        st = observe(state, "you", copy=False)
        begin = time.monotonic()
        reply = player.act(st)
        ms = (time.monotonic() - begin) * 1000
        max_ms = max(ms, max_ms)
        over_budget += ms >= 750
        attempted += sum(a.get("type") == "claim" for a in reply["actions"])
        actions = {"you": reply}
        for pid, bot in bots.items():
            s = observe(state, pid, traffic=opponents != "reference", copy=False)
            actions[pid] = bot.actions(s) if opponents == "reference" else bot.act(s)
        state = step(state, actions)
        rejected.update(x["reason"] for x in state["rejected"].get("you", []))
    p = state["players"]["you"]
    return dict(town=town, seed=seed, module=module, opponents=opponents,
                score=p["score"], delivered=p["delivered"], on_time=p["on_time"],
                claims=attempted, contested=rejected["Contested claim won by another action"],
                rejected=dict(rejected), max_ms=round(max_ms, 1), over_750ms=over_budget,
                seconds=round(time.monotonic()-start,1))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--client", default="grocerybot.pyz")
    p.add_argument("--town", default="molde")
    p.add_argument("--seed", type=int, default=41)
    p.add_argument("--ticks", type=int, default=600)
    p.add_argument("--module", choices=("town_ai_base", "town_ai_risk", "town_ai_backlog", "town_ai_joint", "town_ai_combined"), required=True)
    p.add_argument("--opponents", choices=("reference", "base"), default="reference")
    a = p.parse_args()
    print(json.dumps(run(a.client,a.town,a.seed,a.module,a.opponents,a.ticks)),flush=True)
