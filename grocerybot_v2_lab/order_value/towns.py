"""Per-town paired table with lost order races and trips:  python3 towns.py OUT.jsonl VARIANT"""
import json, sys, statistics as T
D = {}
for r in map(json.loads, open(sys.argv[1])):
    D[r["cand"], r["town"], r["seed"]] = r
V = sys.argv[2]
K = sorted(k[1:] for k in D if k[0] == V and ("base",) + k[1:] in D)
trips = lambda r: [t for t in r["trips"] if t[0] == "you" and t[5]]
for n, S in [(t, [k for k in K if k[0] == t]) for t in sorted({k[0] for k in K})] + [("ALL", K)]:
    b, m = [D[("base",) + k] for k in S], [D[(V,) + k] for k in S]
    d = [x["score"] - y["score"] for x, y in zip(m, b)]
    g = lambda f: "%.2f -> %.2f" % (T.mean(map(f, b)), T.mean(map(f, m)))
    print(f"{n:10} pairs {len(d)} diff {T.mean(d):+.0f} SE {T.stdev(d)/len(d)**.5:.0f} better {sum(x>0 for x in d)} min {min(d)} max {max(d)} | score {g(lambda r: r['score'])}"
          f" | rank {g(lambda r: r['rank'])} | last {sum(r['rank']==len(r['scores']) for r in b)} -> {sum(r['rank']==len(r['scores']) for r in m)} | lost {g(lambda r: r['lost']['you'])}"
          f" | delivered {g(lambda r: sum(o['status']=='delivered' for o in r['orders']['you']))} | trips {g(lambda r: len(trips(r)))} | orders/trip {g(lambda r: T.mean(len(t[5]) for t in trips(r)))}")
