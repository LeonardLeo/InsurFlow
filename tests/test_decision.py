import unittest
from insurflow.decision import evaluate
from insurflow.diagnosis import synthetic_records
from insurflow.scenario import Intervention

class DecisionTests(unittest.TestCase):
    def test_target_scope(self):
        config=Intervention(reach=1,support_reach=1,success=1,extra_failure_risk=0)
        r=evaluate(synthetic_records(1000),"address_lookup",config,runs=2)
        self.assertEqual(r["scenario"]["results"]["all"]["avoided_contacts"]["mean"],r["eligible_cases"])
        self.assertEqual(r["scenario"]["results"]["all"]["cases"]["mean"],1000)
        self.assertEqual(r["scenario"]["results"]["all"]["resolution_change_pp"]["mean"],0)
    def test_unknown_rejected(self):
        with self.assertRaises(ValueError):
            evaluate(synthetic_records(100),"unknown")
    def test_missing_target(self):
        rows=list(synthetic_records(100))
        for r in rows:
            r["failure_reason"]=None
        with self.assertRaises(ValueError):
            evaluate(rows,"payment")
    def test_zero_reach(self):
        r=evaluate(synthetic_records(1000),"payment",Intervention(reach=0,support_reach=0),runs=2)
        self.assertEqual(r["scenario"]["results"]["all"]["avoided_contacts"]["mean"],0)
    def test_reconcile_target(self):
        r=evaluate(synthetic_records(1000),"payment",runs=2)
        expected=next(x["cases"] for x in r["diagnosis"]["reasons"] if x["reason"]=="payment")
        self.assertEqual(r["eligible_cases"],expected)
