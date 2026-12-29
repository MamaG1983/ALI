import json,sys,statistics as st
R={}
for l in open(sys.argv[1]):
    r=json.loads(l); R.setdefault((r['cfg'],r['town'],r['seed']),{})[r['cand']]=r
names=sorted({c for v in R.values() for c in v}-{'base'})
def m(r,i): return sum(x[i] for x in r['load'])/len(r['load'])
for c in names:
    P=[(k,v['base'],v[c]) for k,v in sorted(R.items()) if c in v and 'base' in v]
    d=[b['score']-a['score'] for _,a,b in P]; n=len(d)
    print(f"{c}: {n} par  diff {st.mean(d):+.0f} ± {st.stdev(d)/n**.5:.0f}  bedre {sum(x>0 for x in d)}/{n}")
    for lab,f in [('levert',lambda r:r['delivered']),('kai',lambda r:r['dock']),('turer',lambda r:r['trips']),('faktisk',lambda r:m(r,2)),('near',lambda r:m(r,3)),('shelf',lambda r:m(r,4)),('ledige',lambda r:m(r,5)),('uleverte',lambda r:r['undelivered'])]:
        print(f"   {lab:9s} {st.mean(f(a) for _,a,_ in P):7.2f} -> {st.mean(f(b) for _,_,b in P):7.2f}")
    print('  ',' '.join(f"{k[1][:4]}{k[2]}:{x:+d}" for (k,_,_),x in zip(P,d)))
