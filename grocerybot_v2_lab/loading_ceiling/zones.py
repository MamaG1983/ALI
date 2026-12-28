import sys,pickle,statistics as st
sys.path.insert(0,'grocerybot_v2_lab/loading_ceiling')
import bench as B, engine.shop as ES, types
from pathlib import Path
from multiprocessing import Pool
A=pickle.load(open(sys.argv[1],'rb')); lab='grocerybot_v2_lab/loading_ceiling/town_ai.py'
sh=B.START['shop']; bay={tuple(c) for b in sh['bays'] for c in b['load_cells']}
W=set(map(tuple,sh['grid']['walls']))|{tuple(i['position']) for i in sh['items']}
pick={(x+dx,y+dy) for x,y in [i['position'] for i in sh['items']] for dx,dy in ES.MOVES.values()}-W
allc={(x,y) for x in range(1,22) for y in range(1,11)}-W
Z={'none':set(),'bay':bay,'pick':pick,'other':allc-bay-pick,'all':allc}
FREE=[set()]; act=B.C._act
def a2(state,player,bot,index,action,*r):
    m=ES.MOVES.get(action.get('action'))
    if m:
        d=(bot['position'][0]+m[0],bot['position'][1]+m[1])
        if d in FREE[0]: player={**player,'bots':[bot]}
    return act(state,player,bot,index,action,*r)
ES._act=a2
def f(a):
    z,i=a; FREE[0]=Z[z]
    P,_=B.make(lab); P.shop.stack=Z[z]|{P.shop.spawn}
    # stacking cells behave like the spawn cell
    src=Path(lab).read_text()
    src=src.replace("if c != spawn:\n                    if nxt.get(c):","if c not in shop.stack:\n                    if nxt.get(c):").replace("if cell != spawn and any(o < bid","if cell not in shop.stack and any(o < bid")
    assert src.count('shop.stack')==2
    m=types.ModuleType('b'); exec(compile(src,'l','exec'),m.__dict__)
    P.walk=types.MethodType(m.Policy.walk,P)
    out=[B.finish(P,False,s) for s in A[i:i+50]]
    return z,[st.mean(x[0]) for x in out],sum(x[1] for x in out)
A=A[::2]
with Pool(4) as p: res=p.map(f,[(z,i) for z in Z for i in range(0,len(A),50)],chunksize=1)
R={z:[] for z in Z}; J=dict.fromkeys(Z,0)
for z,r,j in res: R[z]+=r; J[z]+=j
for z in Z:
    d=[y-x for x,y in zip(R['none'],R[z])]; print(f"{z:6s} {st.mean(R[z]):.3f} {st.mean(d):+.3f} ± {st.stdev(d)/len(d)**.5:.3f} rej {J[z]}")
