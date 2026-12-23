"""Regression: a robot must prefer a shorter walk around shelf/wall obstacles.
Run with BOT_UNDER_TEST=path/to/ai.py to check a policy snapshot.
"""
import importlib.util, os, unittest
from collections import Counter
from pathlib import Path
path=Path(os.environ.get('BOT_UNDER_TEST',Path(__file__).with_name('town_ai_walk_distance.py')))
spec=importlib.util.spec_from_file_location('bot_under_test',path);bot=importlib.util.module_from_spec(spec);spec.loader.exec_module(bot)

class WalkDistanceTest(unittest.TestCase):
    def test_picks_reachable_nearer_product_first(self):
        # Robot (3,3): blocked shelf A (5,3) looks 3 steps away but needs a
        # 7-step detour round x=4,y=1..5. Shelf B (1,6) is a 4-step walk.
        walls=[[x,y] for x in range(10) for y in range(9) if x in (0,9) or y in (0,8)]
        walls += [[4,y] for y in range(1,6)]
        shop={'grid':{'width':10,'height':9,'walls':walls},'items':[{'id':'a','type':'A','position':[5,3]},{'id':'b','type':'B','position':[1,6]}],'bays':[{'truck':'t1','load_cells':[[2,1]]}],'spawn':[8,7]}
        p=bot.Policy.__new__(bot.Policy);p.shop=bot.Shop(shop);p.rules={'bot_actions_per_tick':2};p.tasks={};p.dep_est={};p.progress={};p.stuck=Counter();p.park_set=set();p.park_cells=[(8,7)]
        st={'tick':0,'bots':[{'id':0,'position':[3,3],'inventory':[]}]}
        p.robots(st,[{'id':'t1','status':'docked','queue':['o']}],{'o':{'items_required':['A','B'],'items_delivered':[]}},set())
        self.assertEqual(p.tasks[0]['picks'][0][1],'B')

if __name__=='__main__':unittest.main()
