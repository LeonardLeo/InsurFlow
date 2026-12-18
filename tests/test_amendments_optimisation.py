import copy
import unittest
from fractions import Fraction
from insurflow.amendments import baseline,version_contract,projected_contract,portfolio_projection,state_on,rounded_pence
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.optimisation import search
from insurflow.evidence import fingerprint
from test_investment_evidence import example_plan

class AmendmentTests(unittest.TestCase):
    def setUp(self):
        self.policy={"id":"P1","product":"home","annual_premium_pence":36500,
                     "start":"2024-01-01","end":"2024-12-31","scheduled_end":"2024-12-31"}
        self.initial=baseline(self.policy)
    def change(self,id,day,**changes):
        return {"id":id,"date":day,"changes":changes}
    def test_exact_debit_credit_and_date_boundary(self):
        changes=[self.change("A","2024-04-10",annual_premium_pence=73000),
                 self.change("B","2024-07-19",annual_premium_pence=18250)]
        r=version_contract(self.policy,self.initial,changes)
        self.assertEqual([v["covered_days"] for v in r["versions"]],[100,100,165])
        self.assertEqual(r["base_earned_pence"],36500)
        self.assertEqual(r["amended_earned_pence"],38250)
        self.assertEqual(r["net_adjustment_pence"],1750)
        self.assertEqual([a["adjustment_pence"] for a in r["adjustments"]],[26500,-24750])
        self.assertEqual(state_on(r,"2024-04-09")["annual_premium_pence"],36500)
        self.assertEqual(state_on(r,"2024-04-10")["annual_premium_pence"],73000)
        with self.assertRaises(ValueError):state_on(r,"2024-12-31")
    def test_cancelled_term_no_premium_beyond_end(self):
        p={**self.policy,"end":"2024-01-31"}
        r=version_contract(p,self.initial,[self.change("A","2024-01-11",annual_premium_pence=73000)])
        self.assertEqual(r["base_earned_pence"],3000)
        self.assertEqual(r["amended_earned_pence"],5000)
        self.assertEqual(r["adjustments"][0]["remaining_covered_days"],20)
    def test_rounding_and_telescope(self):
        self.assertEqual(rounded_pence(Fraction(1,2)),1)
        self.assertEqual(rounded_pence(Fraction(-1,2)),-1)
        r=version_contract(self.policy,self.initial,[self.change("A","2024-01-02",annual_premium_pence=36501),
             self.change("B","2024-03-02",annual_premium_pence=36503),self.change("C","2024-03-03",annual_premium_pence=36499)])
        self.assertEqual(r["base_earned_pence"]+sum(a["adjustment_pence"] for a in r["adjustments"]),r["amended_earned_pence"])
    def test_same_day_disjoint_and_conflicting_changes(self):
        a=self.change("A","2024-01-01",contact_channel="phone")
        b=self.change("B","2024-01-01",risk_zone="C")
        r=version_contract(self.policy,self.initial,[b,a])
        self.assertEqual(len(r["versions"]),1)
        self.assertEqual(r["versions"][0]["amendment_ids"],["A","B"])
        self.assertEqual(r["net_adjustment_pence"],0)
        with self.assertRaises(ValueError):
            version_contract(self.policy,self.initial,[a,self.change("C","2024-01-01",contact_channel="post")])
    def test_invalid_contract_inputs(self):
        for changes in ([self.change("A","2024-12-31",annual_premium_pence=0)],
                        [self.change("A","2024-01-01",annual_premium_pence=True)],
                        [self.change("A","2024-01-01",excess_pence=100000000000)],
                        [self.change("A","2024-01-01",unknown="value")],
                        [self.change("A","2024-01-01",risk_zone="D")]):
            with self.assertRaises(ValueError):version_contract(self.policy,self.initial,changes)
    def test_referred_adjustment_does_not_change_cover(self):
        a={"id":"A","policy_id":"P1","date":"2024-06-01","kind":"cover_change","status":"referred"}
        r=projected_contract(self.policy,[a])
        self.assertEqual(r["versions"][0]["state"],self.initial)
        self.assertEqual(r["net_adjustment_pence"],0)
        self.assertEqual(r["adjustments"],[])
    def test_portfolio_reconciliation_and_immutability(self):
        book=generate_book(1000)
        original=copy.deepcopy(book)
        r=portfolio_projection(book)
        t=r["totals"]
        self.assertEqual(book,original)
        self.assertEqual(t["policies"],len(book["policies"]))
        self.assertEqual(t["amended_policies"],sum(a["status"]=="completed" for a in book["adjustments"]))
        self.assertEqual(t["amended_earned_pence"]-t["base_earned_pence"],t["net_adjustment_pence"])
        self.assertEqual(t["net_adjustment_pence"],sum(a["adjustment_pence"] for p in r["reports"] for a in p["adjustments"]))
    def test_empty_projection(self):
        self.assertEqual(portfolio_projection(generate_book(0))["totals"]["policies"],0)

class OptimisationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        book=generate_book(1000)
        cls.records=generate_linked(book,1000)
    def plan(self):
        p=example_plan()
        p["demand"]["contacts"]=20
        p["intervention"]["reach"]=p["intervention"]["support_reach"]=0
        p["gates"]={"min_service_level":0,"max_abandonment":1,"max_annual_cost_change":10000000}
        return p
    def test_feasible_candidate_minimises_worst_cost(self):
        r=search(self.records,self.plan(),[8,10,12],runs=10)
        self.assertEqual(len(r["candidates"]),6)
        self.assertEqual(r["feasible_count"],6)
        self.assertEqual(r["selected"],{"strategy":"staffing_only","agents":8})
        for c in r["candidates"]:
            self.assertEqual(len(c["scenarios"]),4)
            self.assertTrue(all(v=="met" for s in c["scenarios"] for v in s["checks"].values()))
    def test_no_feasible_and_zero_demand(self):
        p=self.plan();p["gates"]["max_annual_cost_change"]=-10000000
        r=search(self.records,p,[8,10],runs=10)
        self.assertIsNone(r["selected"])
        self.assertEqual(r["status"],"no_feasible_candidate")
        p=self.plan();p["demand"]["contacts"]=0
        r=search(self.records,p,[8],runs=10)
        self.assertEqual(r["feasible_count"],0)
        self.assertIsNone(r["candidates"][0]["worst_service_p05"])
    def test_scenarios_and_fingerprint(self):
        p=self.plan()
        r=search(self.records,p,[10,8],runs=10)
        self.assertEqual(r,search(self.records,p,[8,10],runs=10))
        body=copy.deepcopy(r);identifier=body.pop("search_id")
        self.assertEqual(identifier,fingerprint(body))
        self.assertNotEqual(identifier,search(self.records,p,[8,10],runs=10,stress=.1)["search_id"])
        for c in r["candidates"]:
            self.assertEqual(c["worst_cost_change_p95"],max(s["cost_change_p95"] for s in c["scenarios"]))
    def test_invalid_search(self):
        for agents in ([],[True],[0],[8,8],[201],list(range(1,8))):
            with self.assertRaises(ValueError):search(self.records,self.plan(),agents,runs=10)
        with self.assertRaises(ValueError):search(self.records,self.plan(),[8],stress=float("nan"))
        p=self.plan();p["demand"]["contacts"]=5000
        with self.assertRaises(ValueError):search(self.records,p,[8],stress=.5)
    def test_staffing_only_independent_of_technology(self):
        r=search(self.records,self.plan(),[10],runs=10)
        c=next(x for x in r["candidates"] if x["strategy"]=="staffing_only")
        a,b,cstress,compound=c["scenarios"]
        self.assertEqual(a["service_p05"],cstress["service_p05"])
        self.assertEqual(a["cost_change_p95"],0)
        self.assertEqual(b["cost_change_p95"],0)
        self.assertEqual(cstress["cost_change_p95"],0)
        self.assertEqual(b["service_p05"],compound["service_p05"])
        self.assertEqual(compound["cost_change_p95"],0)
    def test_source_provenance_and_compound_assumptions(self):
        p=self.plan()
        r=search(self.records,p,[8],runs=10,dataset_id="a"*64)
        self.assertEqual(r["dataset_id"],"a"*64)
        self.assertEqual(r["servicing_records_id"],fingerprint(self.records))
        inputs={x["scenario"]:x for x in r["scenario_inputs"]}
        self.assertEqual(inputs["compound_pressure"]["demand"],inputs["demand_pressure"]["demand"])
        self.assertEqual(inputs["compound_pressure"]["intervention"],inputs["technology_underperformance"]["intervention"])
        self.assertNotEqual(r["search_id"],search(self.records,p,[8],runs=10,dataset_id="b"*64)["search_id"])
