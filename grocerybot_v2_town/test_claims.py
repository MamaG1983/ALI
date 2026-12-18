import math
import time
import unittest

from town_ai import Policy, Roads

class ClaimTests(unittest.TestCase):
    def setUp(self):
        self.policy = Policy.__new__(Policy)
        p = self.policy
        p.me = "me"
        p.backlog = 0
        p.pick_rate = 1.0
        p.max_cands = 40
        p.budget = 100
        p.lam = 1
        p.min_gain = 0
        p.min_trip = 0
        p.idle_relief = 1
        p.claim_risk_weight = 18
        p.factor = {}
        self.calls = []
        def value(seq, dep, orders):
            return 100 * len(seq) - dep
        def insert(seq, oid, dep, orders):
            self.calls.append((tuple(seq), oid, dep))
            result = seq + [oid]
            return value(result, dep, orders), result
        p.value = value
        p.insert_best = insert
        p.best_order = lambda seq, dep, orders: (seq, (100, 0, []))
        self.trucks = [
            dict(id="t1", owner="me", status="docked", queue=[], node=1),
            dict(id="t2", owner="me", status="returning", queue=[], node=2)]
        self.plans = {t["id"]: {"seq":[],"dep":0,"slots":1} for t in self.trucks}
        self.orders = {oid: dict(id=oid, node=node, status="open", expires_tick=50,
                               items_required=["x"] * 4, drive_seconds=1)
                       for oid,node in [("O1",3),("O2",4)]}
        self.state = dict(tick=0, trucks=self.trucks)

    def test_joint_choice_prefers_better_competitor_position(self):
        p = self.policy
        p.claim_penalties = lambda *a: {("t1","O1"):18.0}
        self.orders.pop("O2")
        result = p.claims(self.state, self.plans, self.trucks, self.orders, time.time())
        self.assertEqual(result, [{"type":"claim","order":"O1","truck":"t2"}])

    def test_reservations_are_unique_and_backlog_updates(self):
        p = self.policy
        p.claim_penalties = lambda *a: {}
        result = p.claims(self.state, self.plans, self.trucks, self.orders, time.time())
        self.assertEqual(len(result), 2)
        self.assertEqual(len({a["order"] for a in result}), 2)
        self.assertEqual(len({a["truck"] for a in result}), 2)
        self.assertIn(15, [dep for _,_,dep in self.calls])
        self.assertEqual(p.backlog, 0, "provisional work must not persist to the next state")

    def test_full_truck_not_considered(self):
        self.plans["t2"]["slots"] = 0
        self.policy.claim_penalties = lambda *a: {("t1","O1"):18.0}
        result = self.policy.claims(self.state,self.plans,self.trucks,self.orders,time.time())
        self.assertTrue(result)
        self.assertTrue(all(a["truck"] == "t1" for a in result))

    def test_claim_tree_directed_traffic_closures_and_remaining_edge(self):
        roads = Roads.__new__(Roads)
        roads.fwd = {1:[(2,10),(3,40)],2:[(3,10)],4:[(3,6)]}
        roads.wait = {2:2}
        roads.base = {(1,2):10,(2,3):10}
        self.assertEqual(roads.claim_tree([(1,0)],{3},{(1,2):0.5},set()),{3:32})
        self.assertEqual(roads.claim_tree([(1,0)],{3},{(1,2):0.5},{(2,3)}),{3:40})
        self.assertEqual(roads.claim_tree([(1,0),(4,3)],{3},{},set()),{3:9})
        self.assertEqual(roads.claim_tree([(3,0)],{1},{},set()),{})
        self.policy.roads = roads
        self.policy.factor = {(1,2):0.5}
        self.assertEqual(self.policy.claim_source({"node":1,"edge":[1,2],"progress":0.25}),(2,15))

    def test_no_eligible_rival_means_no_penalty(self):
        self.state["trucks"] = self.trucks + [dict(owner="r",status="driving",node=3)]
        self.assertEqual(self.policy.claim_penalties(self.state,self.plans,self.trucks,list(self.orders.values())),{})

    def test_eligible_rival_imposes_soft_risk(self):
        roads = Roads.__new__(Roads)
        roads.fwd = {1:[(3,80)],2:[(3,20)],4:[(3,40)]}
        roads.wait = {}
        self.policy.roads = roads
        self.state["trucks"] = self.trucks + [dict(owner="r",status="returning",node=4)]
        penalties = self.policy.claim_penalties(self.state,self.plans,self.trucks,[self.orders["O1"]])
        self.assertGreater(penalties["t1","O1"], penalties["t2","O1"])
        self.assertEqual(penalties["t2","O1"],0)
        self.assertLessEqual(penalties["t1","O1"],self.policy.claim_risk_weight)

if __name__ == "__main__":
    unittest.main()
