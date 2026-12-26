"""python3 summary.py OUT.jsonl... : every variant paired with base, per lobby."""
import json, statistics as T, sys
R = {}
for f in sys.argv[1:]:
    for r in map(json.loads, open(f)):
        R[r["cand"], r["cfg"], r["town"], r["seed"]] = r
def row(v, keys):
    d = [R[(v, *k)]["score"] - R[("base", *k)]["score"] for k in keys]
    se = T.stdev(d) / len(d) ** .5 if len(d) > 1 else 0
    def m(f):
        return "%6.1f>%-6.1f" % tuple(T.mean(f(R[(c, *k)]) for k in keys) for c in ("base", v))
    tr = lambda r: [t for t in r["trips"] if t[0] == "you" and t[5]]
    return (f"{len(d):3} {T.mean(d):+7.0f} SE {se:4.0f} better {sum(x > 0 for x in d):2} worst {min(d):+6} | rank {m(lambda r: r['rank'])} trips {m(lambda r: len(tr(r)))} "
            f"o/trip {m(lambda r: T.mean(len(t[5]) for t in tr(r)))} dock {m(lambda r: T.mean(t[4] - t[2] for t in tr(r)))} "
            f"deliv {m(lambda r: sum(o['status'] == 'delivered' for o in r['orders']['you']))} late% {m(lambda r: 100 * T.mean(o['late'] > 0 for o in r['orders']['you']))} "
            f"lost {m(lambda r: r['lost']['you'])} undel {m(lambda r: sum(o['status'] != 'delivered' for o in r['orders']['you']))}")
for v in sorted({k[0] for k in R} - {"base"}):
    for cfg in sorted({k[1] for k in R}) + [None]:
        keys = [k[1:] for k in R if k[0] == v and (cfg is None or k[1] == cfg) and ("base", *k[1:]) in R]
        if keys:
            print(f"{v:16} {cfg or 'ALL':6}", row(v, keys))
