import json,sys,statistics as s,math
R=[json.loads(l) for l in open(sys.argv[1])]
B={(r["town"],r["seed"]):r for r in R if r["cand"]=="base"}
for c in sorted({r["cand"] for r in R}-{"base"}):
    P=[(r,B[(r["town"],r["seed"])]) for r in R if r["cand"]==c and (r["town"],r["seed"]) in B]
    if len(P)<2: continue
    d=[a["score"]-b["score"] for a,b in P]; dd=[a["delivered"]-b["delivered"] for a,b in P]
    print(f"{c}: pairs {len(P)} score {s.mean(d):+.0f} SE {s.stdev(d)/math.sqrt(len(d)):.0f} better {sum(x>0 for x in d)}/{len(d)} | delivered {s.mean(dd):+.1f} | rank {s.mean(a['rank'] for a,_ in P):.2f} vs {s.mean(b['rank'] for _,b in P):.2f}")
    for t in sorted({a["town"] for a,_ in P}): print("   ",t, round(s.mean(a["score"]-b["score"] for a,b in P if a["town"]==t)))
