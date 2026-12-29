"""Seconds per act() call with the real 0.35 s budget:  python3 timing.py VARIANT TOWN SEED LOBBY"""
import json, sys, time
import measure as M
n, town, seed, cfg = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
seats = [("you", n)] + [(f"r{i}", x) for i, x in enumerate(M.rivals(cfg, town))]
st = M.create_match(seed=seed, players=[{"id": p, "name": p} for p, _ in seats], difficulty="medium", town=town)
bots = {}
for i, (p, x) in enumerate(seats):
    s = M.match_start(st, p)
    bots[p] = M.ReferenceBot(s) if x == "ref" else M.load(x, i).Policy(json.loads(json.dumps(s)))
    if p != "you" and x != "ref":
        bots[p].budget = 1e9
T = []
while not st["finished"]:
    acts = {}
    for p, x in seats:
        if x == "ref":
            acts[p] = bots[p].actions(M.observe(st, p)); continue
        v = M.view(st, p); t0 = time.perf_counter(); r = bots[p].act(v) or {}
        if p == "you":
            T.append(time.perf_counter() - t0)
        acts[p] = {"tick": st["tick"], "actions": r.get("actions", [])}
    st = M.step(st, acts)
T.sort()
print(f"{n} {town} {seed} {cfg}: mean {sum(T)/len(T):.3f} p99 {T[int(len(T)*.99)]:.3f} max {T[-1]:.3f} over 0.35: {sum(t > .35 for t in T)} score {st['players']['you']['score']}")
