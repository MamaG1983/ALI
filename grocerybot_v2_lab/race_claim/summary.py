"""Paired summary for measure.py output."""
import json, math, sys, statistics as s

R = [json.loads(l) for l in open(sys.argv[1])]
B = {(r["town"], r["seed"]): r for r in R if r["cand"] == "base"}
for c in sorted({r["cand"] for r in R} - {"base"}):
    P = [(r, B[(r["town"], r["seed"])]) for r in R if r["cand"] == c and (r["town"], r["seed"]) in B]
    if len(P) < 2:
        print(c, "pairs", len(P))
        continue
    d = [a["score"] - b["score"] for a, b in P]
    se = s.stdev(d) / math.sqrt(len(d))
    print(f"{c}: pairs {len(P)}  base {s.mean(b['score'] for _, b in P):.0f}  cand {s.mean(a['score'] for a, _ in P):.0f}")
    print(f"  score {s.mean(d):+.0f} ± {se:.0f}  better {sum(x > 0 for x in d)}/{len(d)}  worse {sum(x < 0 for x in d)}/{len(d)}")
    print(f"  rank {s.mean(a['rank'] for a, _ in P):.2f} vs {s.mean(b['rank'] for _, b in P):.2f}  "
          f"top3 {sum(a['top3'] for a, _ in P)}/{len(P)} vs {sum(b['top3'] for _, b in P)}/{len(P)}")
    print(f"  delivered {s.mean(a['delivered'] for a, _ in P):.1f} vs {s.mean(b['delivered'] for _, b in P):.1f}  "
          f"orders/trip {s.mean(a['orders_per_trip'] for a, _ in P):.2f} vs {s.mean(b['orders_per_trip'] for _, b in P):.2f}")
    print(f"  contested lost {s.mean(a['contested_lost'] for a, _ in P):.1f} vs {s.mean(b['contested_lost'] for _, b in P):.1f}  "
          f"contested {s.mean(a['contested'] for a, _ in P):.1f} vs {s.mean(b['contested'] for _, b in P):.1f}  "
          f"claims won {s.mean(a['claims_won'] for a, _ in P):.1f} vs {s.mean(b['claims_won'] for _, b in P):.1f}")
    print(f"  returning claims {s.mean(a['claim_returning'] for a, _ in P):.1f} vs {s.mean(b['claim_returning'] for _, b in P):.1f}  "
          f"undelivered {s.mean(a['undelivered'] for a, _ in P):.1f} vs {s.mean(b['undelivered'] for _, b in P):.1f}")
    for t in sorted({a["town"] for a, _ in P}):
        dt = [a["score"] - b["score"] for a, b in P if a["town"] == t]
        print(f"   {t:10} {s.mean(dt):+.0f}  better {sum(x > 0 for x in dt)}/{len(dt)}")
