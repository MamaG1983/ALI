"""Full matches with the real engine: score plus where the time from claim to loaded truck goes.

  python3 measure.py OUT.jsonl SEEDS TOWNS BOTS LOBBIES     e.g.  out.jsonl 961,962 all base,cand 5,9,mixed
  python3 summary.py OUT.jsonl

ENGINE: folder with grocerybot.pyz unpacked and the seven town maps in public/data/towns.
Bots: base = the ranked bot, cand = town_ai.py in this folder, lam6 / aggr = base with other
constants, ref = ReferenceBot. Mixed league: 8 seats, 5 in Grimstad and Molde.
No wall-clock cutoffs, so results are repeatable.
"""
import os,sys,json,types,gc
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,os.environ.get("ENGINE",""))
from engine.simulation import create_match,match_start,observe,step
from engine.bots import ReferenceBot
from engine import simulation as sim
RANKED=HERE.parents[1]/"grocerybot_v2_town"/"town_ai.py"
EDITS={"lam6":[("self.lam = 7.0","self.lam = 6.0")],"aggr":[("self.lam = 7.0","self.lam = 3.0"),("self.min_gain = 0.0","self.min_gain = -40.0")]}
RIV=["base","base","lam6","ref","lam6","aggr","aggr"]
def load(name,i):
    src=(HERE/"town_ai.py" if name=="cand" else RANKED).read_text()
    for a,b in EDITS.get(name,[]):
        assert a in src; src=src.replace(a,b)
    m=types.ModuleType(f"{name}_{i}"); exec(compile(src,name,"exec"),m.__dict__); return m
_c={}
def view(st,p):
    o=observe(st,p,copy=False); slow=o["traffic"].pop("slow_edges"); k=(st["seed"],st["tick"])
    if _c.get("k")!=k: _c["k"]=k; _c["v"]=json.loads(json.dumps(slow))
    o=json.loads(json.dumps(o)); o["traffic"]["slow_edges"]=_c["v"]; return o
real_shop=sim.shop_actions
GHOST=False
def shop(state,player,actions,rejected):
    if GHOST and player["id"]=="you":
        bots=player["bots"]; sp=state["shop"]["spawn"]; tk=[0]*len(bots); lim=state["rules"]["bot_actions_per_tick"]
        real=[b["position"] for b in bots]; new=[]
        for b in bots:   # everyone else is parked on the spawn cell, which never blocks
            for o,r in zip(bots,real): o["position"]=r if o is b else sp[:]
            real_shop(state,player,[(k,x) for k,x in actions if x.get("bot")==b["id"]],rejected)
            new.append((b["position"],b["last_action"],b["last_actions"]))
        for b,(p,l,ls) in zip(bots,new): b["position"],b["last_action"],b["last_actions"]=p,l,ls
        return
    return real_shop(state,player,actions,rejected)
sim.shop_actions=shop
def seats_for(cfg,town,cand):
    if cfg=="mixed": riv=RIV if town not in("grimstad","molde") else ["base","lam6","ref","aggr"]
    else: riv=["base"]*(int(cfg)-1)
    return [("you",cand)]+[(f"r{i}",n) for i,n in enumerate(riv)]
def play(a):
    global GHOST
    cand,cfg,town,seed=a; name=cand.replace("ghost:",""); GHOST=cand.startswith("ghost:")
    seats=seats_for(cfg,town,name)
    st=create_match(seed=seed,players=[{"id":p,"name":p} for p,_ in seats],difficulty="medium",town=town)
    J=lambda x:json.loads(json.dumps(x)); bots={}
    for i,(p,n) in enumerate(seats):
        ms=match_start(st,p); bots[p]=ReferenceBot(ms) if n=="ref" else load(n,i).Policy(J(ms))
        if n!="ref" and hasattr(bots[p],"budget"): bots[p].budget=1e9
    if GHOST:   # only for the old navigation of the ranked bot
        S=bots["you"].shop; f=S.step_toward; g=S.field
        S.step_toward=lambda pos,t,occ,salt=0,field=None,stuck=0:f(pos,t,(),salt,field,0)
        S.field=lambda t,crowd,penalty=4:g(t,())
    gc.collect(); gc.freeze(); gc.disable()
    T={"early":Counter(),"rest":Counter()}; acts2={"early":Counter(),"rest":Counter()}; hold=Counter()
    t60=None; first=None; arr={}; prev={}; atarr=[]
    while not st["finished"]:
        t=st["tick"]; ph="early" if t<60 else "rest"; me=st["players"]["you"]
        if t==60: t60={p:v["score"] for p,v in st["players"].items()}
        acts={}
        for p,n in seats:
            if n=="ref": acts[p]=bots[p].actions(observe(st,p));continue
            acts[p]={"tick":t,"actions":(bots[p].act(view(st,p)) or {}).get("actions",[])}
        P=bots["you"]; before={b["id"]:tuple(b["position"]) for b in me["bots"]}
        st=step(st,acts); me=st["players"]["you"]
        for tr in me["trucks"]:
            if tr["status"]=="docked" and prev.get(tr["id"])!="docked":
                arr.setdefault(tr["id"],[]).append(st["tick"])
                q=[st["orders"][o] for o in tr["queue"]]
                need=Counter()
                for o in q: need+=Counter(o["items_required"])-Counter(o["items_delivered"])
                carry=Counter()
                for b in me["bots"]:
                    tk=P.tasks.get(b["id"])
                    if tk and tk["truck"]==tr["id"]: carry.update(b["inventory"])
                atarr.append(dict(t=st["tick"],q=len(q),need=sum(need.values()),carried=sum((need&carry).values())))
            prev[tr["id"]]=tr["status"]
        by={}
        for b in me["bots"]:
            tk=P.tasks.get(b["id"]); L=b["last_actions"]; moved=sum(x.startswith("move") for x in L)
            if not tk: k="idle" if not L else "parking_or_done"
            else:
                k=("shelf_" if tk["picks"] else "bay_")+("move" if moved or "pick_up" in L or "load" in L else "blocked")
                if not tk["picks"] and tuple(b["position"]) in P.shop.bays.get(tk["truck"],()) and not moved: k="at_bay_wait"
                by.setdefault(tk["truck"],[]).append((b,tk,k))
            acts2[ph][k]+=1
        for tr in me["trucks"]:
            if tr["status"]!="docked": T[ph]["away"]+=1; continue
            q=[st["orders"][o] for o in tr["queue"]]
            if first is None and not q and t>5: pass
            if not q: T[ph]["no_orders"]+=1; continue
            need=Counter()
            for o in q: need+=Counter(o["items_required"])-Counter(o["items_delivered"])
            if not +need:
                T[ph]["loading_30s" if any(o["ready_at_tick"]>st["tick"] for o in q) else "ready_waiting"]+=1; continue
            R=by.get(tr["id"],[]); cov=Counter(); 
            for b,tk,_ in R: cov.update(b["inventory"]); cov.update(x for _,x in tk["picks"])
            if +(need-cov): c="unassigned_idle_robots" if any(b["id"] not in P.tasks and not b["inventory"] for b in me["bots"]) else "unassigned_all_busy"
            else:
                sh=[k for _,tk,k in R if tk["picks"]]; ba=[k for _,tk,k in R if not tk["picks"]]
                c=("to_shelf" if any(k=="shelf_move" for k in sh) else "to_shelf_blocked") if sh else ("to_bay" if any(k!="bay_blocked" for k in ba) else "to_bay_blocked")
                if len(R)==1: hold["last_robot"]+=1
                hold["waiting"]+=1
            T[ph][c]+=1
    gc.enable()
    O=[o for o in st["orders"].values() if o.get("by")=="you" and o["status"]=="delivered"]
    f=lambda a,b:[o[b]-o[a] for o in O if o.get(a) is not None and o.get(b) is not None]
    sc={p:v["score"] for p,v in st["players"].items()}
    disp=sorted({(o["truck"],o["dispatched_tick"]) for o in O},key=lambda x:x[1])
    return dict(cand=cand,cfg=cfg,town=town,seed=seed,score=sc["you"],rank=1+sum(v>sc["you"] for v in sc.values()),scores=sc,t60=t60,delivered=len(O),trips=len(disp),items=sum(len(o["items_required"]) for o in O),
      firstdisp=[d for _,d in disp[:5]],claim_first=f("claimed_tick","first_load_tick"),first_ready=f("first_load_tick","ready_at_tick"),ready_disp=f("ready_at_tick","dispatched_tick"),disp_del=[round(o["delivered_at"]/20-o["dispatched_tick"],1) for o in O],reward=[o["points"] for o in O],lateo=sum(o["late_seconds"]>0 for o in O),T={k:dict(v) for k,v in T.items()},R={k:dict(v) for k,v in acts2.items()},hold=dict(hold),visits=visits(O,arr),atarr=atarr)
def visits(O,arr):
    V={}
    for o in O:
        a=[x for x in arr.get(o["truck"],[]) if x<=o["dispatched_tick"]]
        if not a: continue
        k=(o["truck"],o["dispatched_tick"]); v=V.setdefault(k,dict(arrive=a[-1],dep=o["dispatched_tick"],o=[]))
        v["o"].append(dict(pre=o["claimed_tick"]<a[-1],claim=o["claimed_tick"],first=o.get("first_load_tick"),ready=o["ready_at_tick"],n=len(o["items_required"])))
    return list(V.values())
if __name__=="__main__":
    from multiprocessing import Pool
    out,seeds,towns,modes,cfg=sys.argv[1:6]
    TW="bergen bodo grimstad molde oslo tromso trondheim".split() if towns=="all" else towns.split(",")
    jobs=[(m,g,t,int(s)) for s in seeds.split(",") for t in TW for g in cfg.split(",") for m in modes.split(",")]
    with Pool(int(os.environ.get("PROCS","2"))) as p, open(out,"a") as f:
        for r in p.imap_unordered(play,jobs,chunksize=1): f.write(json.dumps(r)+"\n");f.flush();print(r["cand"],r["cfg"],r["town"],r["seed"],r["score"],r["rank"],flush=True)
