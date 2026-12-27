"""Describe which orders pay, from the base matches in OUT.jsonl:  python3 orders.py OUT.jsonl"""
import json, sys, statistics as S
from collections import defaultdict
R = [r for r in map(json.loads, open(sys.argv[1])) if r["cand"] == "base"]
me, win = [], []
for r in R:
    top = max((v, p) for p, v in r["scores"].items() if p != "you")[1]
    me += [dict(o) for o in r["orders"]["you"]]; win += r["orders"][top]
def desc(n, O, k):
    d = [o for o in O if o["status"] == "delivered"]
    print(f"{n:10} orders/match {len(O)/k:5.0f}  points/order {S.mean(o['points'] for o in O):6.1f}  reward {S.mean(o['reward'] for o in O):6.1f}  rush bonus {S.mean(o['bonus'] for o in O):4.1f}  late cut {S.mean(o['reward']-(o['points']-o['bonus']) for o in d):4.1f}  items {S.mean(o['items'] for o in O):.2f}  drive s {S.mean(o['secs'] for o in O):.0f}  late {100*S.mean(o['late']>0 for o in d):.0f}%  undelivered {sum(o['status']!='delivered' for o in O)/k:.1f}")
print(len(R), "matches, mean score", round(S.mean(r["score"] for r in R)), "rank", round(S.mean(r["rank"] for r in R), 2))
desc("we", me, len(R)); desc("top rival", win, len(R))
def lstsq(X, y):
    n = len(X[0]); A = [[sum(a[i]*a[j] for a in X) for j in range(n)] + [sum(a[i]*b for a, b in zip(X, y))] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(A[k][i])); A[i], A[p] = A[p], A[i]
        for k in range(n):
            if k != i:
                f = A[k][i]/A[i][i]; A[k] = [x-f*z for x, z in zip(A[k], A[i])]
    return [A[i][n]/A[i][i] for i in range(n)]
X, dock, road, pts, tot = [], [], [], [], 0
bucket = defaultdict(list)
for r in R:
    O = {o["id"]: o for o in r["orders"]["you"]}
    byt = defaultdict(list)
    for p, tid, a, q, b, cargo in r["trips"]:
        if p == "you": byt[tid].append((a, q, b, cargo))
    for L in byt.values():
        L.sort(key=lambda t: t[0])
        for (a, q, b, c), nxt in zip(L, L[1:]):
            c = [O[x] for x in c if x in O]
            if a < 5 or not c: continue
            X.append([1, len(c), sum(o["items"] for o in c)]); dock.append(b-a); road.append(nxt[0]-b); pts.append(sum(o["points"] for o in c))
c = lstsq(X, dock)
print(f"\n{len(X)} trips: dock {S.mean(dock):.1f} ticks, road {S.mean(road):.1f}, points {S.mean(pts):.0f} -> {sum(pts)/(sum(dock)+sum(road)):.2f} points per truck-tick")
print("dock ticks = %.1f + %.2f x orders + %.2f x items" % tuple(c))
for n in range(1, 6):
    i = [k for k, x in enumerate(X) if x[1] == n]
    if i: print(f"  {n} orders: {len(i):4} trips  dock {S.mean(dock[k] for k in i):5.1f}  road {S.mean(road[k] for k in i):5.1f}  points/truck-tick {sum(pts[k] for k in i)/sum(dock[k]+road[k] for k in i):.2f}")
q = sorted(range(len(X)), key=lambda k: X[k][2]/X[k][1])
for a in range(4):
    i = q[a*len(q)//4:(a+1)*len(q)//4]
    print(f"  items/order {S.mean(X[k][2]/X[k][1] for k in i):.1f}: dock {S.mean(dock[k] for k in i):5.1f} road {S.mean(road[k] for k in i):5.1f} points/truck-tick {sum(pts[k] for k in i)/sum(dock[k]+road[k] for k in i):.2f}")
q = sorted(range(len(X)), key=lambda k: road[k])
for a in range(5):
    i = q[a*len(q)//5:(a+1)*len(q)//5]
    print(f"  road {S.mean(road[k] for k in i):5.1f}: orders {S.mean(X[k][1] for k in i):.2f} dock {S.mean(dock[k] for k in i):5.1f} points {S.mean(pts[k] for k in i):4.0f} points/truck-tick {sum(pts[k] for k in i)/sum(dock[k]+road[k] for k in i):.2f}")
