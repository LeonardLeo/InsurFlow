import copy
import unittest
from insurflow.investigation import build,assess,template
from insurflow.connected_workforce import example_inputs
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.evidence import fingerprint

class InvestigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=generate_book(1000)
        cls.records=generate_linked(cls.book,1000)
        cls.inputs=example_inputs()
        cls.inputs["demand"]["contacts"]=40
        cls.inputs["gates"].update(min_service=0,max_abandonment=1,max_annual_cost_change=10000000,max_missed_break_minutes=4800,max_resolution_loss_pp=2)
        cls.plan=build(cls.book,cls.records,cls.inputs,"combined",runs=10)
    def test_chain_and_stress(self):
        p=self.plan
        self.assertEqual(p["status"],"planning_checks_met")
        self.assertEqual(p["evidence_id"],fingerprint({k:v for k,v in p.items() if k!="evidence_id"}))
        s={x["name"]:x["report"] for x in p["scenarios"]}
        self.assertEqual(s["compound_pressure"]["demand"],s["demand_pressure"]["demand"])
        self.assertEqual(s["compound_pressure"]["intervention"],s["technology_underperformance"]["intervention"])
        self.assertTrue(all(r["dataset_id"]==p["dataset_id"] for r in s.values()))
    def test_pilot_outcomes_and_nonoverride(self):
        p=self.plan
        self.assertEqual(assess(p,template(p,"safe"))["decision_status"],"candidate_for_further_review")
        for name in ("harm","small","no_benefit"):
            self.assertEqual(assess(p,template(p,name))["decision_status"],"review_required")
        failed=copy.deepcopy(p)
        failed["status"]="planning_review_required"
        failed["evidence_id"]=fingerprint({k:v for k,v in failed.items() if k!="evidence_id"})
        self.assertEqual(assess(failed,template(failed,"safe"))["decision_status"],"review_required")
    def test_pilot_tampering_wrong_plan_and_duplicate(self):
        p=self.plan
        raw=template(p,"small")
        with self.assertRaises(ValueError):assess(p,raw.replace(p["plan_id"],"0"*64))
        with self.assertRaises(ValueError):assess(p,raw+raw.splitlines()[1]+"\n")
        wrong=copy.deepcopy(p);wrong["status"]="tampered"
        with self.assertRaises(ValueError):assess(wrong,raw)
    def test_stress_outside_limits(self):
        x=copy.deepcopy(self.inputs);x["demand"]["contacts"]=1500
        with self.assertRaises(ValueError):build(self.book,self.records,x,"combined",stress=.5,runs=10)
    def test_roster_only_pilot_rejected(self):
        p=build(self.book,self.records,self.inputs,"roster_only",runs=10)
        with self.assertRaises(ValueError):template(p)
