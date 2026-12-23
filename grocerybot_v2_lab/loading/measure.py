"""Offline loading profiler and paired runner. Only reads the candidate bot.
GROCERYBOT_ENGINE must point at an extracted official grocerybot.pyz.
Robot-slot categories are observations, not additive order-latency attributions.
"""
import argparse, ast, copy, hashlib, importlib.util, json, os, statistics, sys, textwrap, time
from collections import Counter
from pathlib import Path
ENGINE=Path(os.environ.get('GROCERYBOT_ENGINE','/workspace/client'))
sys.path.insert(0,str(ENGINE))
from engine.simulation import create_match, match_start, observe, step
from engine.bots import ReferenceBot

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

def instrument(mod):
    import inspect
    src=textwrap.dedent(inspect.getsource(mod.Policy.robots))
    needle='            task = self.tasks.get(bid)\n            p = pos[bid]'
    assert src.count(needle)==1
    src=src.replace(needle,needle+'\n            self._probe.slot(self, tick, rnd, bid, p, task, inv[bid], need, tmap, pos)')
    scope=dict(mod.__dict__);exec(compile(src,'<loading-probe>','exec'),scope)
    # Subclass so the baseline opponent methods are never changed.
    return type('MeasuredPolicy',(mod.Policy,),{'robots':scope['robots']})

class Probe:
    def __init__(self):
        self.counts={'all':Counter(),'first60':Counter()};self.slots=[];self.manhattan_gap=[];self.actual_d=[]
        self.truck={'all':Counter(),'first60':Counter()};self.estimates={};self.rows=[];self.trips=[];self.first_depart=None
    def bump(self,what,tick,key,value=1):
        what['all'][key]+=value
        if tick<60:what['first60'][key]+=value
    def slot(self,policy,tick,rnd,bid,p,task,inv,need,tmap,pos):
        sh=policy.shop;phase='idle_missing' if need else 'idle_no_demand';targets=None;tid=None
        if task:
            tid=task['truck']
            if task['picks'] and len(inv)<3:
                iid,tp=task['picks'][0];targets=next(c for i,c in sh.by_type[tp] if i==iid);phase='shelf'
                d=sh.dist_from(targets).get(p,999);md=min(abs(p[0]-c[0])+abs(p[1]-c[1]) for c in targets)
                self.manhattan_gap.append(d-md);self.actual_d.append(d)
            elif any(need.get(tid,{}).get(x,0) for x in inv):
                targets=sh.bays[tid];phase='bay'
                if p in targets and tmap[tid]['status']!='docked':phase='wait_return'
            else:phase='task_no_useful'
        self.slots.append((rnd,bid,phase,tid))
    def before(self,st,pol):
        self.slots=[];tick=st['tick'];orders={o['id']:o for o in st['orders']};invs=Counter(x for b in st['bots'] for x in b['inventory'])
        for t in st['trucks']:
            if t['owner']!=pol.me or t['status']!='docked':continue
            need=sum((Counter(orders[o]['items_required'])-Counter(orders[o]['items_delivered']) for o in t['queue']),Counter())
            cat='empty' if not t['queue'] else ('loading' if need else 'loaded')
            self.bump(self.truck,tick,cat)
            if need:
                if sum(need.values())==1:self.bump(self.truck,tick,'last_item')
                if not need-invs:self.bump(self.truck,tick,'all_missing_in_robot_inventory')
                if not any(v['truck']==t['id'] for v in pol.tasks.values()):self.bump(self.truck,tick,'no_assigned_robot')
    def after_actions(self,st,pol,reply):
        by={};tick=st['tick']
        for a in reply['actions']:
            if 'bot' in a:by.setdefault(a['bot'],[]).append(a)
            if a.get('type')=='dispatch':
                self.trips.append(len(a['stops']))
                if self.first_depart is None:self.first_depart=tick
        for rnd,bid,phase,tid in self.slots:
            acts=by.get(bid,[]);action=acts[rnd].get('action') if rnd<len(acts) else None
            if phase in ('shelf','bay'):
                suffix=('move' if action and action.startswith('move_') else 'pick' if action=='pick_up' else 'load' if action=='load' else 'stalled')
                cat=phase+'_'+suffix
            else:cat=phase
            self.bump(self.counts,tick,cat)
        # Same ready estimate as the unmodified policy, for first observed claims.
        avail={}
        for t in st['trucks']:
            if t['owner']!=pol.me:continue
            if t['status']=='docked':avail[t['id']]=tick
            elif t.get('returning'):
                anchor=t['edge'][1] if t.get('edge') else t['node']
                avail[t['id']]=tick+1+pol.to_home.get(anchor,600)*pol.mult(bool(st.get('rush_hour')))/pol.ts
        backlog=0;orders={o['id']:o for o in st['orders']}
        for t in sorted((t for t in st['trucks'] if t['owner']==pol.me and t['id'] in avail),key=lambda t:avail[t['id']]):
            for oid in t['queue']:
                o=orders[oid]
                if o.get('ready_at_tick') is not None:continue
                backlog+=len(o['items_required'])-len(o['items_delivered'])
                self.estimates.setdefault(oid,max(avail[t['id']],tick+5+backlog/pol.pick_rate)+2)
    def finish(self,st,pid):
        stages={k:[] for k in ('claim_first','first_ready','ready_dispatch','dispatch_deliver','claim_ready','estimate_error')}
        early={k:[] for k in stages}
        for o in st['orders'].values():
            if o.get('by')!=pid:continue
            c,f,r,d,end=o.get('claimed_tick'),o.get('first_load_tick'),o.get('ready_at_tick'),o.get('dispatched_tick'),o.get('delivered_at')
            vals={'claim_first':None if c is None or f is None else f-c,'first_ready':None if f is None or r is None else r-f,'ready_dispatch':None if r is None or d is None else d-r,'dispatch_deliver':None if d is None or end is None else end/st['rules']['tick_seconds']-d,'claim_ready':None if c is None or r is None else r-c,'estimate_error':None if r is None or o['id'] not in self.estimates else r-self.estimates[o['id']]}
            for k,v in vals.items():
                if v is not None:
                    stages[k].append(v)
                    if c is not None and c<60:early[k].append(v)
        summary=lambda x:{k:{'mean':statistics.mean(v) if v else None,'n':len(v)} for k,v in x.items()}
        return {'robot_slots':self.counts,'truck_ticks':self.truck,'stages':summary(stages),'early_claim_stages':summary(early),'trips':len(self.trips),'orders_per_trip':statistics.mean(self.trips) if self.trips else None,'first_depart_tick':self.first_depart,'shelf_distance_minus_manhattan':statistics.mean(self.manhattan_gap) if self.manhattan_gap else None,'shelf_target_observations':len(self.manhattan_gap)}

def play(path,base,town,seed,players,league,seat,profile):
    m=load(path,'candidate');bm=load(base,'baseline')
    cls=instrument(m) if profile else m.Policy
    ids=[f'p{i}' for i in range(players)];pid=ids[seat]
    st=create_match(seed=seed,players=[{'id':p,'name':p} for p in ids],difficulty='medium',town=town)
    pol=cls(json.loads(json.dumps(match_start(st,pid))));probe=Probe();pol._probe=probe
    bots={};idx=0
    for p in ids:
        if p==pid:continue
        if league=='mixed' and idx%4==2:bots[p]=ReferenceBot(match_start(st,p))
        else:
            b=bm.Policy(json.loads(json.dumps(match_start(st,p))))
            if league=='mixed':
                lam,mg=[(7,0),(6,0),(7,0),(3,-40)][idx%4];b.lam=lam;b.min_gain=mg
            bots[p]=b
        idx+=1
    max_s=0.;slow=0;rejected=Counter();score60=None;full_start=time.perf_counter()
    while not st['finished']:
        ob=json.loads(json.dumps(observe(st,pid)))
        if profile:probe.before(ob,pol)
        ts=time.perf_counter();reply=pol.act(ob);dt=time.perf_counter()-ts;max_s=max(max_s,dt);slow+=dt>.75
        if profile:probe.after_actions(ob,pol,reply)
        acts={pid:reply}
        for p,b in bots.items():
            other=observe(st,p)
            acts[p]={'tick':st['tick'],'actions':b.actions(other)} if isinstance(b,ReferenceBot) else b.act(json.loads(json.dumps(other)))
        st=step(st,acts)
        rejected.update(r['reason'] for r in st['rejected'][pid])
        if st['tick']==60:score60=st['players'][pid]['score']
        if st['tick']%150==0:print(f'{Path(path).name} {town}/{seed}/{players}/{league} tick {st["tick"]}',file=sys.stderr,flush=True)
    p=st['players'][pid]
    return {'bot':str(path),'bot_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),'town':town,'seed':seed,'players':players,'league':league,'seat':seat,'home':p['home'],'score':p['score'],'delivered':p['delivered'],'on_time':p['on_time'],'rank':1+sum(x['score']>p['score'] for x in st['players'].values()),'score60':score60,'max_act_seconds':max_s,'act_over_750ms':slow,'runtime_seconds':time.perf_counter()-full_start,'rejected':rejected,'profile':probe.finish(st,pid) if profile else None}

def main():
    a=argparse.ArgumentParser();a.add_argument('--bot',required=True);a.add_argument('--base',required=True);a.add_argument('--town',default='trondheim');a.add_argument('--seed',type=int,required=True);a.add_argument('--players',type=int,default=5);a.add_argument('--seat',type=int,default=0);a.add_argument('--league',choices=['mixed','copies'],default='mixed');a.add_argument('--output',required=True);a.add_argument('--no-profile',action='store_true');args=a.parse_args()
    r=play(args.bot,args.base,args.town,args.seed,args.players,args.league,args.seat,not args.no_profile);Path(args.output).write_text(json.dumps(r,indent=2));print(json.dumps(r),flush=True)
if __name__=='__main__':main()
