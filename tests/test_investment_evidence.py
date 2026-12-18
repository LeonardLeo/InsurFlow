import copy
import unittest
from dataclasses import asdict, replace
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.staffing import Demand
from insurflow.options import illustrative_options
from insurflow.investment_evidence import build_investment_evidence, normalise_plan, assess_supplied_pilot, demo_csv, parse_observations
from insurflow.portfolio import joint_experiment

def example_plan():
    return dict(reason="address_lookup",strategy="combined",demand=asdict(Demand(contacts=100,profile="morning_peak")),
                intervention=asdict(replace(illustrative_options()["digital_repair"],reach=.55,investment=12345)),
                current_agents=10,alternative_agents=8,servicing_share=.4,annual_shifts=250,
                gates=dict(min_service_level=.8,max_abandonment=.1,max_annual_cost_change=0))

class InvestmentEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=generate_book(1000)
        cls.rows=generate_linked(cls.book,1000)
        cls.plan=example_plan()
        cls.evidence=build_investment_evidence(cls.book,cls.rows,cls.plan,runs=3)
    def test_exact_simulation(self):
        from insurflow.scenario import Intervention
        p=self.evidence["plan"]
        self.assertEqual(self.evidence["simulation"],joint_experiment(self.rows,p["reason"],Demand(**p["demand"]),
            p["current_agents"],p["alternative_agents"],p["servicing_share"],p["annual_shifts"],3,42,Intervention(**p["intervention"])))
        self.assertEqual(self.evidence["selected_strategy"]["option"],"combined")
        self.assertEqual(self.evidence["simulation"]["intervention"]["investment"],12345)
    def test_fingerprint_changes_with_assumptions(self):
        p=copy.deepcopy(self.plan);p["gates"]["min_service_level"]=.9
        self.assertNotEqual(self.evidence["plan_id"],build_investment_evidence(self.book,self.rows,p,runs=3)["plan_id"])
        self.assertEqual(self.evidence,build_investment_evidence(self.book,self.rows,self.plan,runs=3))
    def test_gates_use_bounds(self):
        r=self.evidence
        self.assertEqual(r["checks"]["service"]["value"],r["selected_strategy"]["metrics"]["service_level"]["p05"])
        self.assertEqual(r["checks"]["expenditure"]["value"],r["selected_strategy"]["metrics"]["annual_cost_change"]["p95"])
    def test_invalid_configuration(self):
        for key,value in (("current_agents",True),("servicing_share",float("nan")),("strategy","current"),("annual_shifts",0)):
            p=copy.deepcopy(self.plan);p[key]=value
            with self.assertRaises(ValueError):normalise_plan(p)
        p=copy.deepcopy(self.plan);p["intervention"]["success"]=1.1
        with self.assertRaises(ValueError):normalise_plan(p)
    def test_independent_benchmark_scenarios(self):
        for scenario,status in (("safe","supplied_benefit_screen_met"),("harm","customer_outcomes_review"),
                               ("small","insufficient_evidence"),("no_benefit","benefit_not_demonstrated")):
            with self.subTest(scenario=scenario):
                report=assess_supplied_pilot(self.evidence,demo_csv(self.evidence["plan_id"],scenario))
                self.assertEqual(report["status"],status)
                self.assertEqual(report["investment_evidence_id"],self.evidence["evidence_id"])
    def test_duplicate_and_cross_plan_rejected(self):
        csv=demo_csv(self.evidence["plan_id"],"small")
        with self.assertRaises(ValueError):assess_supplied_pilot(self.evidence,csv+csv.splitlines()[1]+"\n")
        with self.assertRaises(ValueError):assess_supplied_pilot(self.evidence,demo_csv("a"*64,"small"))
    def test_strict_csv(self):
        csv=demo_csv(self.evidence["plan_id"],"small")
        for invalid in (csv.replace("SYN-","REAL-",1),csv.replace(",1,12\n",",1,NaN\n",1),
                        csv.replace("plan_id,","name,",1),csv+"extra,columns\n"):
            with self.assertRaises(ValueError):parse_observations(invalid,self.evidence["plan_id"])
    def test_order_invariant_and_tampering(self):
        csv=demo_csv(self.evidence["plan_id"],"small")
        head,*rows=csv.splitlines()
        self.assertEqual(assess_supplied_pilot(self.evidence,csv),assess_supplied_pilot(self.evidence,"\n".join([head,*reversed(rows)])+"\n"))
        r=copy.deepcopy(self.evidence);r["status"]="altered"
        with self.assertRaises(ValueError):assess_supplied_pilot(r,csv)
    def test_supplied_benefit_does_not_clear_planning_failure(self):
        p=copy.deepcopy(self.plan)
        p["gates"]["max_annual_cost_change"]=-10000000
        r=build_investment_evidence(self.book,self.rows,p,runs=3)
        supplied=assess_supplied_pilot(r,demo_csv(r["plan_id"],"safe"))
        self.assertEqual(supplied["status"],"supplied_benefit_screen_met")
        self.assertEqual(supplied["decision_status"],"review_required")
        self.assertEqual(supplied["planning_checks"]["expenditure"]["status"],"review")
    def test_csv_limits_and_blank(self):
        for value in ("", "x"*600001):
            with self.assertRaises(ValueError):
                parse_observations(value,self.evidence["plan_id"])
    def test_zero_demand_insufficient_service(self):
        p=copy.deepcopy(self.plan)
        p["demand"]["contacts"]=0
        r=build_investment_evidence(self.book,self.rows,p,runs=3)
        self.assertEqual(r["checks"]["service"]["status"],"insufficient")
        self.assertEqual(r["checks"]["abandonment"]["status"],"insufficient")
        self.assertNotEqual(r["status"],"simulated_checks_met")
