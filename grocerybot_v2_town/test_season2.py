"""Fast stdlib regression checks for Season 2 claim planning."""
from copy import deepcopy
import unittest
from unittest.mock import Mock

import town_ai


def fixture(limit=10, queued=0):
    rules = dict(allowance_kmh=16, clock_start=21600, day_end=82800,
                 rush_hours=[[25200, 32400], [54000, 61200]], accept_grace_ticks=8,
                 prep_base_ticks=30, prep_ticks_per_item=3, late_step_ticks=8,
                 bot_actions_per_tick=2, max_claims_per_tick=limit)
    start = dict(you='me', home=1, ticks=600, tick_seconds=20, rules=rules,
                 map=dict(nodes=[[1,59.9,10.7],[2,59.91,10.71]],
                          edges=[[1,2,100,50,'r'],[2,1,100,50,'r']], addresses=[]),
                 shop=dict(grid=dict(width=9,height=8,walls=[]),spawn=[7,6],
                           items=[dict(id='shelf',type='apple',position=[3,4])],
                           bays=[dict(truck=f't{i}',load_cells=[[i,1]]) for i in range(1,6)]))
    policy = town_ai.Policy(start)
    policy.budget = 1e9  # These unit tests measure planning, not CI machine speed.
    trucks = [dict(id=f't{i}', owner='me', status='docked', node=1, edge=None,
                   queue=[], cargo=[], stops=[], returning=False) for i in range(1,6)]
    orders = [dict(id=f'O{i:02}', node=2, reward=120, status='open', released_tick=0,
                   expires_tick=45, deadline_tick=None, items_required=['apple']*4,
                   items_delivered=[], ready_at_tick=None, distance=100,drive_metres=100)
              for i in range(30)]
    for order in orders[:queued]:
        order.update(status='claimed',by='me',truck='t1')
        trucks[0]['queue'].append(order['id'])
    state = dict(type='state',tick=0,orders=orders,trucks=trucks,
                 bots=[dict(id=0,position=[7,6],inventory=[])],traffic=dict(slow_edges=[]),events=[])
    # Make every extra item profitable, so capacity rather than scoring ends a batch.
    policy.value = Mock(side_effect=lambda seq, dep, orders: 100*len(seq))
    policy.insert_best = Mock(side_effect=lambda seq, oid, dep, orders: (100*(len(seq)+1),seq+[oid]))
    policy.best_order = Mock(side_effect=lambda seq, dep, orders: (list(seq),(100*len(seq),1,[dep+1]*len(seq))))
    policy.robots = Mock(return_value=[{'bot':0,'action':'wait'}])
    policy.routes = Mock(return_value=[])
    return policy,state


def claims(reply):
    return [a for a in reply['actions'] if a.get('type')=='claim']


class ClaimPlanningTests(unittest.TestCase):
    def test_global_cap_stops_later_truck_planning(self):
        policy,state=fixture()
        result=policy.act(state)
        self.assertEqual(len(claims(result)),10)
        self.assertEqual({a['truck'] for a in claims(result)},{'t1','t2'})
        # A third seed search would show that the budget was only trimmed at output.
        self.assertEqual(policy.value.call_count,30+25)
        policy.robots.assert_called_once()
        self.assertIn({'bot':0,'action':'wait'},result['actions'])

    def test_remaining_budget_limits_batch_growth(self):
        policy,state=fixture(limit=7)
        result=policy.act(state)
        self.assertEqual([a['truck'] for a in claims(result)],['t1']*5+['t2']*2)
        # The acceptance check must see the two-item batch, not a larger plan
        # that is clipped only when the actions are serialized.
        self.assertEqual(len(policy.best_order.call_args_list[-1].args[0]),2)

    def test_queue_slots_and_claim_budget_are_both_respected(self):
        policy,state=fixture(limit=7,queued=4)
        # Put the docked truck with one slot ahead of the returning trucks.
        policy.to_home[2]=600
        for truck in state['trucks'][1:]:
            truck.update(status='returning',returning=True,node=2)
        result=policy.act(state)
        self.assertEqual(len(claims(result)),7)
        self.assertEqual(sum(a['truck']=='t1' for a in claims(result)),1)
        self.assertEqual(sum(a['truck']=='t2' for a in claims(result)),5)
        self.assertEqual(sum(a['truck']=='t3' for a in claims(result)),1)

    def test_budget_resets_each_tick_and_does_not_mutate_state(self):
        policy,state=fixture();before=deepcopy(state)
        self.assertEqual(len(claims(policy.act(state))),10)
        self.assertEqual(state,before)
        state['tick']=1
        self.assertEqual(len(claims(policy.act(state))),10)

    def test_zero_budget_still_runs_robots_for_existing_orders(self):
        policy,state=fixture(limit=0,queued=1)
        self.assertEqual(claims(policy.act(state)),[])
        policy.value.assert_not_called()
        policy.robots.assert_called_once()
        self.assertEqual(state['trucks'][0]['queue'],['O00'])

    def test_unaccepted_batches_do_not_spend_the_budget(self):
        policy,state=fixture(limit=1)
        policy.min_trip=1e6
        self.assertEqual(claims(policy.act(state)),[])
        self.assertEqual(policy.value.call_count,30*5)

    def test_legacy_rules_keep_the_original_fleet_capacity(self):
        policy,state=fixture();policy.rules.pop('max_claims_per_tick')
        self.assertEqual(len(claims(policy.act(state))),25)

    def test_open_claims_do_not_create_robot_pick_tasks(self):
        policy,state=fixture()
        policy.robots=town_ai.Policy.robots.__get__(policy)
        reply=policy.act(state)
        self.assertEqual(len(claims(reply)),10)
        self.assertEqual(policy.tasks,{})
        self.assertFalse(any(a.get('action')=='pick_up' for a in reply['actions']))


if __name__=='__main__':
    unittest.main()
