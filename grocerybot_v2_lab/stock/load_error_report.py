import json,sys,numpy as np
R=[json.loads(l) for l in open(sys.argv[1])]
A,B=[r for r in R if r["seed"]==3601],[r for r in R if r["seed"]==3602]
E=("now","eta1","walk"); y=lambda Q:np.array([r["ready"] for r in Q],float); g=lambda Q,k:np.array([r[k] for r in Q],float)
def feat(Q):
    F=[g(Q,k) for k in E+("home","mine","before","free","n","docked","tick")]; Z=np.array(F).T
    Z=(Z-MU)/SD; return np.c_[np.ones(len(Q)),Z]+0 if False else np.c_[np.ones(len(Q)),Z,np.array([Z[:,i]*Z[:,j] for i in range(Z.shape[1]) for j in range(i,Z.shape[1])]).T]
Z=np.array([g(A,k) for k in E+("home","mine","before","free","n","docked","tick")]).T; MU,SD=Z.mean(0),Z.std(0)+1e-9
f=feat(A); w=np.linalg.solve(f.T@f+10*np.eye(f.shape[1]),f.T@y(A))
bias={k:float(np.mean(y(A)-g(A,k))) for k in E}
P={k:g(B,k)+bias[k] for k in E}; P["regresjon"]=feat(B)@w
Y=y(B); print("fit",len(A),"test",len(B),"bias",{k:round(v,2) for k,v in bias.items()},"mean ready %.1f sd %.1f"%(Y.mean(),Y.std()))
def show(lab,m):
    b=np.abs(P["now"]-Y)[m].mean()
    print(f"{lab:12} n{m.sum():6}",*(f"{k} {np.abs(p-Y)[m].mean():.2f} ({100*(np.abs(p-Y)[m].mean()/b-1):+.0f}%)" for k,p in P.items()),"| raw now %.2f"%np.abs(g(B,"now")-Y)[m].mean())
show("all",Y>-9); d=g(B,"docked")>0; show("docked",d); show("returning",~d); show("last claim",g(B,"last")>0)
T=np.array([r["town"] for r in B])
for t in sorted(set(T)): show(t,T==t)
sh=np.array([r["town"]+r["shop"] for r in B]); dd=np.array([(np.abs(P["walk"]-Y)-np.abs(P["now"]-Y))[sh==s].mean() for s in sorted(set(sh))])
print("walk-now per shop %.2f SE %.2f better in %d/%d"%(dd.mean(),dd.std(ddof=1)/len(dd)**.5,(dd<0).sum(),len(dd)))
