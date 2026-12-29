"""In-process harness for grocerybot v2. Usage: h2.py BOTFILE [seeds=1-3] [difficulty=medium] [opp=none|reference|starter]"""
import sys, os, json, time, importlib.util, statistics
PYZ = "/tmp/claude-0/s/169285317887/scratchpad/pyz"
sys.path.insert(0, PYZ)
from multiprocessing import Pool
from engine.simulation import create_match, match_start, observe, step
from engine.bots import ReferenceBot, StarterBot

def load(path):
    spec = importlib.util.spec_from_file_location("botmod", path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def play(args):
    path, seed, diff, opp, ticks, town, params = args
    players = [{"id": "you", "name": "You"}]
    if opp != "none": players.append({"id": "opp", "name": "Opp"})
    st = create_match(seed=seed, players=players, difficulty=diff, ticks=ticks, town=town)
    if path == "reference": bot = ReferenceBot(match_start(st, "you"))
    elif path == "starter": bot = StarterBot(match_start(st, "you"))
    else: bot = load(path).Bot(json.loads(json.dumps(match_start(st, "you"))), params)
    ob = None
    if opp != "none": ob = (ReferenceBot if opp == "reference" else StarterBot)(match_start(st, "opp"))
    slow = 0.0; tot = 0.0; n = 0
    while not st["finished"]:
        obs = json.loads(json.dumps(observe(st, "you")))
        t = time.perf_counter(); a = bot.actions(obs); dt = time.perf_counter() - t
        slow = max(slow, dt); tot += dt; n += 1
        acts = {"you": {"tick": st["tick"], "actions": a}}
        if ob: acts["opp"] = ob.actions(observe(st, "opp"))
        st = step(st, acts)
    p = st["players"]["you"]
    return dict(seed=seed, score=p["score"], delivered=p["delivered"], on_time=p["on_time"], opp=(st["players"]["opp"]["score"] if ob else None), slow=slow, avg=tot / max(1, n))

def parse(s):
    out = []
    for part in s.split(","):
        if "-" in part: a, b = part.split("-"); out += range(int(a), int(b) + 1)
        else: out.append(int(part))
    return out

if __name__ == "__main__":
    path = sys.argv[1]; kv = dict(a.split("=") for a in sys.argv[2:])
    seeds = parse(kv.get("seeds", "1-3")); diff = kv.get("difficulty", "medium"); opp = kv.get("opp", "none")
    ticks = int(kv["ticks"]) if "ticks" in kv else None; town = kv.get("town")
    with Pool(int(kv.get("procs", 4))) as pool:
        params = json.loads(kv.get("params", "{}")) or None
        res = pool.map(play, [(path, s, diff, opp, ticks, town, params) for s in seeds])
    sc = [r["score"] for r in res]
    print(f"{path.split('/')[-1]} {diff} n={len(sc)} mean={statistics.mean(sc):.0f} min={min(sc)} max={max(sc)} delivered={statistics.mean(r['delivered'] for r in res):.1f} on_time={statistics.mean(r['on_time'] for r in res):.1f} slowest={max(r['slow'] for r in res)*1000:.0f}ms avg={statistics.mean(r['avg'] for r in res)*1000:.1f}ms" + (f" opp_mean={statistics.mean(r['opp'] for r in res):.0f}" if opp != "none" else ""))
    if "v" in kv: print([r["score"] for r in res])
