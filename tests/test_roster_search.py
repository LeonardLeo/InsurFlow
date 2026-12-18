import copy
import unittest
from insurflow.roster_search import candidates,search
from insurflow.connected_workforce import example_inputs
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.evidence import fingerprint
from insurflow.workforce import teams

class RosterSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=generate_book(1000);cls.records=generate_linked(cls.book,1000)
    def test_neighbourhood_is_valid_and_immutable(self):
        x=example_inputs()["proposal"];original=copy.deepcopy(x)
        c=candidates(x)
        self.assertGreater(len(c),1)
        self.assertEqual(len({fingerprint(r) for _,r in c}),len(c))
        for _,r in c:teams(r)
        self.assertEqual(x,original)
    def test_no_feasible_candidate(self):
        x=example_inputs();x["demand"]["contacts"]=40;x["gates"]["max_annual_cost_change"]=-100000000
        r=search(self.book,self.records,x,budget=2)
        self.assertEqual(r["evaluated"],2)
        self.assertEqual(r["status"],"no_feasible_candidate")
        self.assertIsNone(r["selected"]);self.assertIsNone(r["holdout"])
        self.assertEqual(r["search_id"],fingerprint({k:v for k,v in r.items() if k!="search_id"}))
    def test_holdout_is_distinct(self):
        x=example_inputs();x["demand"]["contacts"]=60
        x["gates"].update(min_service=0,max_abandonment=1,max_annual_cost_change=10000000,max_missed_break_minutes=4800,max_resolution_loss_pp=2)
        r=search(self.book,self.records,x,budget=2)
        self.assertIsNotNone(r["selected"])
        self.assertEqual(r["holdout"]["seed"],r["seed"]+1000000)
        self.assertEqual(r["holdout"]["inputs"]["proposal"],r["selected"]["proposal"])
        self.assertEqual(r["holdout"]["runs"],20)
    def test_invalid_budget(self):
        with self.assertRaises(ValueError):search(self.book,self.records,example_inputs(),budget=13)
