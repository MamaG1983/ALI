"""Where does the dock time go? One label per truck and tick at the dock, our seat, standard lobby. Reads state only."""
import os,sys,collections,json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'next_trip'))
import run as W; M=W.M
v,cfg,town,seed=sys.argv[1:5]; pol=[]; _l=M.load
def load(n,i):
    m=_l(n,i); P=m.Policy
    class Q(P):
        def __init__(s,ms): P.__init__(s,ms); s._n=n; pol.append(s)
    m.Policy=Q; return m
M.load=load; _step=M.step; L=[collections.Counter() for _ in range(4)]; I=[[0,0] for _ in range(4)]
def step(st,a):
    P=pol[0]; me=st["players"]["you"]; B0={b["id"]:tuple(b["position"]) for b in me["bots"]}; T0={b:(t["truck"],len(t["picks"])) for b,t in P.tasks.items()}
    t0=st["tick"]; n=_step(st,a); q=min(3,t0//150); B1={b["id"]:b for b in n["players"]["you"]["bots"]}
    free=sum(b not in T0 for b in B0)
    for t in me["trucks"]:
        if t["status"]!="docked" or t0<5: continue
        need=collections.Counter()
        for o in t["queue"]:
            O=st["orders"][o]; need+=collections.Counter(O["items_required"])-collections.Counter(O["items_delivered"])
        mine=[b for b,x in T0.items() if x[0]==t["id"]]
        if not t["queue"]: k="no orders"
        elif not +need: k="all loaded, waiting" if all((st["orders"][o]["ready_at_tick"] or 1e9)<=t0 for o in t["queue"]) else "packing (fixed delay)"
        elif not mine: k="needs goods, no robot on it"
        else:
            # The robot nearest to finishing decides what this tick was spent on.
            car=[b for b in mine if T0[b][1]==0]
            if len(car)==len(mine): 
                mv=[b for b in car if tuple(B1[b]["position"])!=B0[b] or B1[b]["last_action"]=="load"]
                k="last goods on the way to the bay" if mv else "last goods stand still"
            else: k="still walking to shelves / picking"
        L[q][k]+=1
        if +need: I[q][0]+=1; I[q][1]+=free
    return n
M.step=step
r=M.play((v,cfg,town,int(seed))); print(json.dumps({"v":v,"cfg":cfg,"town":town,"seed":seed,"score":r["score"],"L":L,"I":I}))
