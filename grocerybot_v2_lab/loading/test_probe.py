"""The lab-only instrumentation must not change robot actions or task mutations."""
import copy, unittest
from collections import Counter
from pathlib import Path
from measure import Probe, instrument, load
BASE=Path(__file__).resolve().parents[2]/'grocerybot_v2_town/town_ai.py'
mod=load(BASE,'probe_baseline')

class ProbeTest(unittest.TestCase):
    def test_instrumentation_preserves_actions_and_task_mutations(self):
        shop={'grid':{'width':9,'height':8,'walls':[]},'items':[{'id':'a','type':'A','position':[4,3]}],'bays':[{'truck':'t1','load_cells':[[2,1]]}],'spawn':[8,7]}
        def policy(cls):
            p=cls.__new__(cls);p.shop=mod.Shop(shop);p.rules={'bot_actions_per_tick':2};p.tasks={};p.dep_est={};p.progress={};p.stuck=Counter();p.park_set={(7,7)};p.park_cells=[(7,7)];p._probe=Probe();return p
        normal,measured=policy(mod.Policy),policy(instrument(mod))
        st={'tick':0,'bots':[{'id':0,'position':[2,3],'inventory':[]},{'id':1,'position':[2,2],'inventory':[]}]}
        trucks=[{'id':'t1','status':'docked','queue':['o']}];orders={'o':{'items_required':['A','A'],'items_delivered':[]}}
        self.assertEqual(normal.robots(copy.deepcopy(st),trucks,orders,set()),measured.robots(copy.deepcopy(st),trucks,orders,set()))
        self.assertEqual(normal.tasks,measured.tasks)
        self.assertEqual(len(measured._probe.slots),4)

if __name__=='__main__':unittest.main()
