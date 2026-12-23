"""Shop floor only, in seconds: the real shop engine and order contents, trucks on a seeded timetable.

  ENGINE=... python3 floor.py base,cand 3      trips per 600 ticks, dock time, first departure, longest deadlock
"""
import sys,pickle,random,statistics as s,time
from measure import load,create_match,match_start,step
from engine.shop import shop_actions
from collections import Counter
_pool={}
def pool(town):
    if town in _pool: return _pool[town]
    st=create_match(seed=77,players=[{"id":"you","name":"y"}],difficulty="medium",town=town); ms=match_start(st,"you"); seen={}
    while st["tick"]<400:
        for o in st["orders"].values(): seen[o["id"]]=o["items_required"]
        st=step(st,{})
    _pool[town]=(st["shop"],st["rules"],ms,list(seen.values())); return _pool[town]
def run(a,trace=None):
    cand,town,seed=a; shop,rules,ms,items=pool(town); R=random.Random(seed*1000+len(town))
    ms=pickle.loads(pickle.dumps(ms)); P=load(cand,0).Policy(ms)
    me={"id":"you","bots":[{"id":i,"position":shop["spawn"][:],"inventory":[],"last_action":"wait","last_actions":[]} for i in range(rules["bots_per_player"])],"trucks":[{"id":b["truck"],"status":"docked","queue":[],"cargo":[],"returning":False} for b in shop["bays"]]}
    st={"shop":shop,"rules":rules,"orders":{},"players":{"you":me},"tick":0}; n=0; vis=[]; first=[]; stuck=0; last={}; mx=0; tms=[]
    plan={t["id"]:{"claims":[0]*5,"arr":0} for t in me["trucks"]}; still=Counter(); worst=0
    for t in range(600):
        st["tick"]=t
        for tr in me["trucks"]:
            p=plan[tr["id"]]
            while p["claims"] and p["claims"][0]<=t:
                p["claims"].pop(0); n+=1; oid=f"o{n}"; st["orders"][oid]={"id":oid,"items_required":R.choice(items)[:],"items_delivered":[],"ready_at_tick":None}; tr["queue"].append(oid); p["last"]=t
            if tr["status"]!="docked" and t>=p["arr"]: tr["status"]="docked"
            tr["returning"]=tr["status"]!="docked"
            if tr["status"]=="docked" and not p["claims"] and tr["queue"] and all(st["orders"][o]["ready_at_tick"] is not None and st["orders"][o]["ready_at_tick"]<=t for o in tr["queue"]):
                vis.append((t-p["arr"],t-max(p["arr"],p["last"]))); 
                if p["arr"]==0: first.append(t)
                for o in tr["queue"]: del st["orders"][o]
                tr["queue"]=[]; tr["status"]="driving"; out=R.randint(16,30); back=R.randint(4,13); p["arr"]=t+out+back
                p["claims"]=sorted(t+out+(R.randint(0,back) if R.random()<.75 else back+R.randint(0,12)) for _ in range(5))
            P.dep_est[tr["id"]]=p["arr"]+10 if p["arr"]>t else t+10
        if hasattr(P,"arrive"): P.arrive={k["id"]:max(t,plan[k["id"]]["arr"]) for k in me["trucks"]}
        c=time.perf_counter(); acts=P.robots({"tick":t,"bots":pickle.loads(pickle.dumps(me["bots"]))},[x for x in me["trucks"] if x["status"]=="docked" or x["queue"]],st["orders"],set()); tms.append(time.perf_counter()-c)
        rej=[]; before=[tuple(b["position"]) for b in me["bots"]]
        shop_actions(st,me,list(enumerate(acts)),rej); stuck+=len(rej)
        for b,q in zip(me["bots"],before):
            tk=P.tasks.get(b["id"]); docked=tk and any(x["id"]==tk["truck"] and x["status"]=="docked" for x in me["trucks"])
            still[b["id"]]=still[b["id"]]+1 if docked and q==tuple(b["position"]) and b["last_action"]=="wait" else 0
        worst=max(worst,max(still.values()))
        if trace: trace(t,P,me,still)
    return dict(cand=cand,town=town,seed=seed,trips=len(vis),dock=s.mean(v[0] for v in vis) if vis else 99,after=s.mean(v[1] for v in vis) if vis else 99,first=sorted(first)[0] if first else 600,first5=s.mean(first) if first else 600,rej=stuck,stuck=worst,mx=max(tms))
if __name__=="__main__":
    from multiprocessing import Pool
    C=sys.argv[1].split(","); N=int(sys.argv[2]) if len(sys.argv)>2 else 3; T="bergen bodo grimstad molde oslo tromso trondheim".split()
    with Pool(4) as p:
        R=p.map(run,[(c,t,x) for c in C for t in T for x in range(N)],chunksize=1)
    base={}
    for c in C:
        Q=[r for r in R if r["cand"]==c]; d=[r["trips"]-b["trips"] for r,b in zip(Q,[r for r in R if r["cand"]==C[0]])]
        m=lambda k:s.mean(r[k] for r in Q)
        print(f"{c:14} trips {m('trips'):.1f} (diff {s.mean(d):+.2f} se {s.stdev(d)/len(d)**.5:.2f}, worst {min(r['trips'] for r in Q)}) dock {m('dock'):.1f} after {m('after'):.1f} first {m('first'):.1f} first5 {m('first5'):.1f} rej {m('rej'):.0f} longest-stuck {max(r['stuck'] for r in Q)} maxms {1000*max(r['mx'] for r in Q):.0f}")
