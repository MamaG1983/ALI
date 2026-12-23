"""Paired test in the mixed league.

  python3 league.py CAND.py [BASE.py] seeds=31,32 [n=8] [towns=all] [j=4]

Plays every town x seed with the candidate in seat 'you' (and the same for BASE, default the
ranked bot) against the same league opponents, then prints the paired score difference.
"""
import os, statistics, sys, time
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C


def play(a):
    path, town, seed, n = a
    st, pols, _ = C.make_match(path, town, seed, n)
    while not st["finished"]:
        st = C.step(st, C.actions_for(st, pols))
    sc = {i: p["score"] for i, p in st["players"].items()}
    return town, seed, sc["you"], 1 + sum(v > sc["you"] for v in sc.values()), len(sc)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if "=" not in a]
    kv = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
    cand, base = os.path.abspath(args[0]), os.path.abspath(args[1] if len(args) > 1 else C.RANKED)
    seeds = [int(s) for s in kv.get("seeds", "31,32").split(",")]
    towns = C.TOWNS if kv.get("towns", "all") == "all" else kv["towns"].split(",")
    n = int(kv.get("n", 8))
    jobs = [(p, t, s, n) for p in (base, cand) for t in towns for s in seeds]
    t0 = time.time()
    with Pool(int(kv.get("j", 4))) as pool:
        res = pool.map(play, jobs)
    k = len(res) // 2
    b, c = res[:k], res[k:]
    diff = [y[2] - x[2] for x, y in zip(b, c)]
    se = statistics.stdev(diff) / len(diff) ** 0.5 if len(diff) > 1 else 0.0
    for x, y in zip(b, c):
        print(f"{x[0]:10s} seed {x[1]:3d}  base {x[2]:6d} #{x[3]}/{x[4]}  cand {y[2]:6d} #{y[3]}/{y[4]}  diff {y[2] - x[2]:+6d}")
    print(f"pairs {len(diff)}  diff {statistics.mean(diff):+.0f} ± {se:.0f}  better in {sum(d > 0 for d in diff)}/{len(diff)}"
          f"  place {statistics.mean(x[3] for x in b):.2f} -> {statistics.mean(y[3] for y in c):.2f}  ({time.time() - t0:.0f}s)")
