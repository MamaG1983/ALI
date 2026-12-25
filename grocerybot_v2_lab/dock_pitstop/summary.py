"""Paired mixed-league summary: score, SE, rank, top-3, deliveries."""
import json, sys, math, statistics as s
R = [json.loads(l) for l in open(sys.argv[1])]
B = {(r["town"], r["seed"]): r for r in R if r["cand"] == "base"}
print("matches", len(R), "base", len(B))
for c in sorted({r["cand"] for r in R} - {"base"}):
    P = [(r, B[(r["town"], r["seed"])]) for r in R if r["cand"] == c and (r["town"], r["seed"]) in B]
    if len(P) < 2:
        continue
    d = [a["score"] - b["score"] for a, b in P]
    dd = [a["delivered"] - b["delivered"] for a, b in P]
    se = s.stdev(d) / math.sqrt(len(d))
    top_c = sum(a["rank"] <= 3 for a, _ in P)
    top_b = sum(b["rank"] <= 3 for _, b in P)
    print(f"{c}: pairs {len(P)} score {s.mean(d):+.0f} SE {se:.0f} better {sum(x>0 for x in d)}/{len(d)}")
    print(f"   delivered {s.mean(dd):+.1f}  rank {s.mean(a['rank'] for a,_ in P):.2f} vs {s.mean(b['rank'] for _,b in P):.2f}  top3 {top_c}/{len(P)} vs {top_b}/{len(P)}")
    print(f"   mean score {s.mean(a['score'] for a,_ in P):.0f} vs {s.mean(b['score'] for _,b in P):.0f}  delivered {s.mean(a['delivered'] for a,_ in P):.1f} vs {s.mean(b['delivered'] for _,b in P):.1f}")
    for t in sorted({a["town"] for a, _ in P}):
        dt = [a["score"] - b["score"] for a, b in P if a["town"] == t]
        print(f"   {t:10} {s.mean(dt):+.0f}  n={len(dt)}")
