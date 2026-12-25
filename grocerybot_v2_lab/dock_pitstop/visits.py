import json,sys,statistics as s
from collections import Counter
R=[json.loads(l) for l in open(sys.argv[1])]
V=[v for r in R for v in r["visits"] if v["arrive"]>5]
print("matches",len(R),"visits",len(V),"delivered",s.mean(r["delivered"] for r in R))
dw=[v["dep"]-v["arrive"] for v in V]
lr=[max(o["ready"] for o in v["o"])-v["arrive"] for v in V]
wt=[v["dep"]-max(o["ready"] for o in v["o"]) for v in V]
print("dwell %.1f = arrive->all ready %.1f + all ready->dep %.1f"%(s.mean(dw),s.mean(lr),s.mean(wt)))
kind=Counter()
for v in V:
    pre=[o for o in v["o"] if o["pre"]]; post=[o for o in v["o"] if not o["pre"]]
    kind["all_pre" if not post else "all_post" if not pre else "mixed"]+=1
print("visit kinds",dict(kind))
for k in ("all_pre","mixed","all_post"):
    W=[v for v in V if ("all_pre" if all(o["pre"] for o in v["o"]) else "all_post" if not any(o["pre"] for o in v["o"]) else "mixed")==k]
    if W: print(f" {k:8} n={len(W):3} dwell {s.mean(v['dep']-v['arrive'] for v in W):5.1f} ->ready {s.mean(max(o['ready'] for o in v['o'])-v['arrive'] for v in W):5.1f} wait {s.mean(v['dep']-max(o['ready'] for o in v['o']) for v in W):4.1f} orders {s.mean(len(v['o']) for v in W):.2f}")
pre=[o for v in V for o in v["o"] if o["pre"]]; post=[(o,v) for v in V for o in v["o"] if not o["pre"]]
print("pre-claimed orders %d: claimed %.1f ticks before arrival, ready %.1f after arrival"%(len(pre),s.mean(v["arrive"]-o["claim"] for v in V for o in v["o"] if o["pre"]),s.mean(o["ready"]-v["arrive"] for v in V for o in v["o"] if o["pre"])))
print("post-claimed orders %d: claimed %.1f after arrival, ready %.1f after claim"%(len(post),s.mean(o["claim"]-v["arrive"] for o,v in post),s.mean(o["ready"]-o["claim"] for o,v in post)))
# which order is last ready
last=Counter("pre" if max(v["o"],key=lambda o:o["ready"])["pre"] else "post" for v in V); print("last ready order is",dict(last))
w5=sum(1 for x in wt if x>=5); print("visits waiting >=5 ticks after ready: %d (%.0f%%), ticks lost there %.0f per match"%(w5,100*w5/len(V),sum(x for x in wt if x>=5)/len(R)))
A=[a for r in R for a in r["atarr"] if a["t"]>5 and a["need"]>0]
print("at arrival: queue %.1f, items needed %.1f, already carried by robots %.1f (%.0f%%)"%(s.mean(a["q"] for a in A),s.mean(a["need"] for a in A),s.mean(a["carried"] for a in A),100*sum(a["carried"] for a in A)/sum(a["need"] for a in A)))
