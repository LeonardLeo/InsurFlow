import copy
import unittest
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.connected_workforce import example_inputs
from insurflow.investigation import build
from insurflow.plan_sensitivity import assess_sensitivity,lognormal_arrivals
from insurflow.workforce import generate
from insurflow.evidence import fingerprint

class PlanSensitivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=generate_book(1000)
        cls.records=generate_linked(cls.book,1000)
        x=example_inputs();x["demand"]["contacts"]=60
        cls.plan=build(cls.book,cls.records,x,"combined",runs=10)
    def test_original_replay_and_variants(self):
        before=copy.deepcopy(self.plan)
        r=assess_sensitivity(self.book,self.records,self.plan)
        self.assertEqual(self.plan,before)
        self.assertEqual(r["investment_evidence_id"],self.plan["evidence_id"])
        self.assertEqual(len(r["variants"]),6)
        ref=self.plan["scenarios"][0]["report"]
        self.assertEqual(r["variants"][0]["selected"],next(o for o in ref["options"] if o["option"]=="combined"))
        self.assertEqual(r["variants"][0]["changed_checks"],[])
        for v in r["variants"]:
            self.assertEqual(v["selected"]["metrics"]["diverted"],r["variants"][0]["selected"]["metrics"]["diverted"])
            self.assertEqual(v["selected"]["metrics"]["home_support_resolution_change_pp"],r["variants"][0]["selected"]["metrics"]["home_support_resolution_change_pp"])
            self.assertEqual(v["current"]["metrics"]["annual_cost_change"]["mean"],0)
        self.assertEqual(r["report_id"],fingerprint({k:v for k,v in r.items() if k!="report_id"}))
    def test_compound_inputs(self):
        r=assess_sensitivity(self.book,self.records,self.plan,"compound_pressure")
        self.assertEqual(r["inputs"]["demand"]["contacts"],72)
        self.assertEqual(r["reference_report_id"],self.plan["scenarios"][-1]["report"]["report_id"])
    def test_wrong_source_or_scenario_or_tampering(self):
        with self.assertRaises(ValueError):assess_sensitivity(self.book,self.records[:-1],self.plan)
        with self.assertRaises(ValueError):assess_sensitivity(self.book,self.records,self.plan,"other")
        p=copy.deepcopy(self.plan);p["inputs"]["annual_shifts"]=1
        with self.assertRaises(ValueError):assess_sensitivity(self.book,self.records,p)
    def test_arrivals_and_patience_identical(self):
        d=example_inputs()["demand"];a=generate(d,42);b=lognormal_arrivals(d,42)
        self.assertEqual([e[:3]+e[4:] for e in a],[e[:3]+e[4:] for e in b])
        self.assertNotEqual([e[3] for e in a],[e[3] for e in b])
