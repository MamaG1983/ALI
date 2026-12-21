import unittest
from town_ai import Policy

def policy():
    return Policy(dict(you=0, ticks=600, tick_seconds=60, home=0,
        rules=dict(allowance_kmh=40, clock_start=0, day_end=600,
                   late_step_ticks=5, rush_hours=[[100,180]]),
        map=dict(nodes=[[0,0,0],[1,1,1]], edges=[[0,1,100,40],[1,0,100,40]]),
        shop=dict(grid=dict(width=5,height=5,walls=[]), spawn=[1,1],items=[],bays=[])))

def state(tick, ready=False):
    return dict(type='state',tick=tick,bots=[],orders=[
        dict(id=i,node=1,reward=110,deadline_tick=595,items_required=['a'],
             items_delivered=['a'] if ready else [],status='claimed' if ready else 'open',
             expires_tick=600,ready_at_tick=10 if ready else None) for i in range(2)],
        trucks=[dict(id=0,status='docked',owner=0,cargo=[],queue=[0,1] if ready else [])])

class Tests(unittest.TestCase):
    def test_depart(self):
        self.assertEqual(policy().act(state(13,True))['actions'][0]['type'],'dispatch')
    def test_no_premature_departure(self):
        self.assertEqual(policy().act(state(11,True))['actions'],[])
    def test_end(self):
        self.assertEqual(policy().act(state(596))['actions'],[])
    def test_picking(self):
        p=policy()
        self.assertEqual(len(p.act(state(10))['actions']),2)
        self.assertEqual(p.backlog,2)
    def test_rush(self):
        p=policy()
        flags=[]
        def leg(a,b,rush):
            flags.append(rush)
            return 2
        p.leg=leg
        p.simulate([0,1],99,state(99)['orders'])
        self.assertEqual(flags,[False,True,True])

if __name__ == '__main__':
    unittest.main()
