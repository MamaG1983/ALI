import unittest
from town_ai import Policy


def fixture():
    # Three road nodes: home 0, customer 1, rival 2. Customer is 2km
    # from our docked truck but the returning truck is already there.
    nodes = [[0, 59.90, 10.70], [1, 59.91, 10.70], [2, 59.912, 10.70]]
    edges = [[0, 1, 2000, 50, 'road'], [1, 0, 2000, 50, 'road'],
             [1, 2, 200, 50, 'road'], [2, 1, 200, 50, 'road']]
    start = {'you':'me','ticks':600,'tick_seconds':20,'home':0,
             'rules':{'allowance_kmh':16,'clock_start':21600,'day_end':82800,
                      'rush_hours':[], 'accept_grace_ticks':8,'prep_base_ticks':30,
                      'prep_ticks_per_item':3,'late_step_ticks':8,'traffic':{}},
             'map':{'nodes':nodes,'edges':edges,'addresses':[{'node':1}]},
             'shop':{'grid':{'width':6,'height':6,'walls':[]},'items':[],
                     'bays':[{'truck':'t1','load_cells':[[1,1]]}, {'truck':'t2','load_cells':[[2,1]]}],
                     'spawn':[3,3]}}
    order = {'id':'o1','status':'open','expires_tick':145,'released_tick':100,'node':1,
             'items_required':['a','b','c','d'],'items_delivered':[],'ready_at_tick':None,
             'reward':200,'drive_seconds':212,'drive_metres':2000,'distance':2000,'deadline_tick':None}
    def truck(id,node,status,owner='me'):
        return dict(id=id,node=node,status=status,owner=owner,edge=None,progress=0,
                    queue=[],cargo=[],returning=status=='returning',route=[])
    state={'type':'state','tick':100,'orders':[order],'bots':[],
           'trucks':[truck('t1',0,'docked'),truck('t2',1,'returning'),truck('t1',2,'docked','rival')],
           'traffic':{'slow_edges':[]},'events':[],'rush_hour':False}
    return Policy(start), state


class ClaimTests(unittest.TestCase):
    def test_returning_truck_wins_contest_instead_of_docked_truck(self):
        policy,state=fixture()
        claims=[a for a in policy.act(state)['actions'] if a.get('type')=='claim']
        self.assertEqual(claims,[{'type':'claim','order':'o1','truck':'t2'}])

    def test_do_not_defer_to_truck_that_cannot_deliver_before_end(self):
        policy, state = fixture()
        state['tick'] = 578
        state['orders'][0].update(released_tick=578, expires_tick=623, deadline_tick=650)
        claims = [a for a in policy.act(state)['actions'] if a.get('type') == 'claim']
        self.assertEqual(claims, [{'type':'claim','order':'o1','truck':'t1'}])

    def test_new_claims_reserve_picking_work(self):
        policy,state=fixture()
        policy.act(state)
        self.assertEqual(policy.backlog,4)

    def test_open_order_without_rivals_still_claimed(self):
        policy,state=fixture()
        state['trucks']=state['trucks'][:1]
        claims=[a for a in policy.act(state)['actions'] if a.get('type')=='claim']
        self.assertEqual(claims,[{'type':'claim','order':'o1','truck':'t1'}])

if __name__=='__main__': unittest.main()
