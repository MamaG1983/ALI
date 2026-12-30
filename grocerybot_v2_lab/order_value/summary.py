"""Paired difference against base:  python3 summary.py OUT.jsonl"""
import json, sys, statistics as S
from collections import defaultdict
D = defaultdict(dict)
for r in map(json.loads, open(sys.argv[1])): D[r["cand"], r["cfg"]][r["town"], r["seed"]] = r
for (n, g), m in sorted(D.items()):
    b = D["base", g]; k = [x for x in m if x in b]
    if not k: continue
    d = [m[x]["score"]-b[x]["score"] for x in k]; O = [m[x]["orders"]["you"] for x in k]
    print(f"{n:12} {g:5} pairs {len(k):3} score {S.mean(m[x]['score'] for x in k):6.0f} diff {S.mean(d):+6.0f} SE {S.stdev(d)/len(d)**.5 if len(d)>1 else 0:4.0f} better {sum(v>0 for v in d):2} rank {S.mean(m[x]['rank'] for x in k):.2f} orders {S.mean(len(o) for o in O):.0f} p/order {S.mean(S.mean(q['points'] for q in o) for o in O):.1f} items {S.mean(S.mean(q['items'] for q in o) for o in O):.2f} drive {S.mean(S.mean(q['secs'] for q in o) for o in O):.0f}")
