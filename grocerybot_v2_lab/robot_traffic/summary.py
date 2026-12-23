import json,sys,statistics as s
from collections import Counter,defaultdict
G=defaultdict(list)
for l in open(sys.argv[1]): r=json.loads(l); G[(r['cand'],r['cfg'])].append(r)
m=lambda x:s.mean(x) if x else float('nan')
for k,Q in G.items():
    print('\n##',k,'n',len(Q),'score %.0f rank %.2f delivered %.0f trips %.1f orders/trip %.2f late %.0f%%'%(m([r['score'] for r in Q]),m([r['rank'] for r in Q]),m([r['delivered'] for r in Q]),m([r['trips'] for r in Q]),sum(r['delivered'] for r in Q)/sum(r['trips'] for r in Q),100*sum(r['lateo'] for r in Q)/sum(r['delivered'] for r in Q)))
    print('  ticks: claim>first %.1f first>ready %.1f ready>dep %.1f dep>deliv %.1f'%tuple(m([x for r in Q for x in r[f]]) for f in('claim_first','first_ready','ready_disp','disp_del')))
    for ph in('early','rest'):
        for nm in('T','R'):
            c=Counter()
            for r in Q: c.update(r[nm].get(ph,{}))
            t=sum(c.values()); print('  ',ph,'truck' if nm=='T' else 'robot',', '.join(f"{a} {b/t:.1%}" for a,b in c.most_common()))
    print('  first departures',[round(m([r['firstdisp'][i] for r in Q]),1) for i in range(5)],'t60 you',round(m([r['t60']['you'] for r in Q])),'others',round(m([v for r in Q for p,v in r['t60'].items() if p!='you'])))
    h=Counter()
    for r in Q: h.update(r['hold'])
    print('   last robot share of covered wait',round(h['last_robot']/h['waiting'],2))
P=defaultdict(dict)
for k,Q in G.items():
    for r in Q: P[(r['cfg'],r['town'],r['seed'])][k[0]]=r['score']
for c in {k[0] for k in G if k[0]!='base'}:
    for cfg in sorted({k[0] for k in P}):
        d=[v[c]-v['base'] for k,v in P.items() if k[0]==cfg and c in v and 'base' in v]
        if len(d)>1: print(c,cfg,'pairs',len(d),'diff %.0f SE %.0f wins %d'%(m(d),s.stdev(d)/len(d)**.5,sum(x>0 for x in d)))
