"""What is each bottleneck worth? Our seat gets one unfair advantage at a time. For analysis only."""
import json,os,sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'next_trip'))
import run as W; M=W.M
import engine.simulation as E
_step,_play,_ct=M.step,M.play,E._claim_time
CH=[None]
def ct(state,truck,order):
    t=_ct(state,truck,order); k=CH[0]
    if k and k[0]=="win" and any(truck is x for x in state["players"]["you"]["trucks"]): t*=1-k[1]/100
    return t
E._claim_time=ct
def step(st,a):
    n=_step(st,a); k=CH[0]
    if k and k[0]=="load":
        for t in n["players"]["you"]["trucks"]:
            if t["status"]!="docked": continue
            for oid in t["queue"]:
                o=n["orders"][oid]
                if o["ready_at_tick"] is None and n["tick"]-max(o["claimed_tick"],t.get("_dock",0))>=k[1]:
                    o["items_delivered"]=list(o["items_required"]); o["ready_at_tick"]=n["tick"]
                    if o.get("first_load_tick") is None: o["first_load_tick"]=n["tick"]
    return n
M.step=step
def play(a):
    name=a[0]; b=name.split("@"); CH[0]=None
    if len(b)>1:
        import re; x,y=re.fullmatch(r"([a-z]+)(\d+)",b[1]).groups(); CH[0]=(x,float(y))
    r=_play((b[0],*a[1:])); r["cand"]=name; return r
if __name__=="__main__":
    from multiprocessing import Pool
    out,seeds,towns,names,cfg=sys.argv[1:6]
    done={(r["cand"],r["cfg"],r["town"],r["seed"]) for r in map(json.loads,open(out))} if os.path.exists(out) else set()
    J=[(n,cfg,t,int(s)) for s in seeds.split(",") for t in towns.split(",") for n in names.split(",")]
    with Pool(4) as p, open(out,"a") as f:
        for r in p.imap_unordered(play,[j for j in J if j not in done],chunksize=1):
            f.write(json.dumps(r)+"\n"); f.flush()
