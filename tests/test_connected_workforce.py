import copy
import unittest
from insurflow.connected_workforce import experiment,example_inputs
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.evidence import fingerprint
from insurflow.audit import dataset_identity

class ConnectedWorkforceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=generate_book(1000)
        cls.records=generate_linked(cls.book,1000)
    def run_model(self,inputs):
        return experiment(self.book,self.records,**inputs,runs=10)
    def test_zero_reach_isolates_cost(self):
        x=example_inputs()
        x["intervention"].update(reach=0,support_reach=0,investment=1000,monthly_cost=0)
        r=self.run_model(x)
        m={o["option"]:o["metrics"] for o in r["options"]}
        for a,b in (("current","digital_only"),("roster_only","combined")):
            self.assertEqual(m[a]["service_level"],m[b]["service_level"])
            self.assertEqual(m[b]["diverted"]["mean"],0)
            self.assertEqual(m[b]["annual_review_cost"]["mean"],0)
            self.assertAlmostEqual(m[b]["annual_cost"]["mean"]-m[a]["annual_cost"]["mean"],1000)
    def test_product_transfer_and_reconciliation(self):
        x=example_inputs()
        x["servicing_share"]={"home":1,"motor":0}
        x["intervention"].update(reach=1,support_reach=1,success=1,extra_failure_risk=0)
        r=self.run_model(x)
        self.assertEqual(r["transfer_rates"]["motor"]["mean"],0)
        m=r["options"][2]["metrics"]
        self.assertGreater(m["home_diverted"]["mean"],0)
        self.assertEqual(m["motor_diverted"]["mean"],0)
        self.assertAlmostEqual(m["original_offered"]["mean"],m["queue_offered"]["mean"]+m["diverted"]["mean"])
        self.assertEqual(m["home_all_resolution_change_pp"]["mean"],0)
        self.assertGreater(m["annual_review_cost"]["mean"],0)
    def test_reproducibility_and_provenance(self):
        x=example_inputs()
        r=self.run_model(x)
        self.assertEqual(r,self.run_model(x))
        self.assertEqual(r["dataset_id"],dataset_identity(self.book,self.records))
        self.assertEqual(r["report_id"],fingerprint({k:v for k,v in r.items() if k!="report_id"}))
    def test_gate_failure(self):
        x=example_inputs();x["proposal"]=[dict(skill="home",count=20,start=0,end=480,break_start=0,break_end=0)]
        r=self.run_model(x)
        o=r["options"][1]
        self.assertEqual(o["checks"]["motor_service"]["status"],"review")
        self.assertEqual(o["status"],"review_required")
    def test_missing_denominator_blocks(self):
        x=example_inputs();x["demand"]["home_share"]=1
        r=self.run_model(x)
        self.assertTrue(all(o["checks"]["motor_service"]["status"]=="insufficient" for o in r["options"]))
    def test_validation(self):
        for k,v in (("servicing_share",{"home":1}),("annual_shifts",True),("reason","unknown"),("proposal",[])):
            x=example_inputs();x[k]=v
            with self.assertRaises(ValueError):self.run_model(x)
    def test_no_double_counting_of_review_cost(self):
        x=example_inputs();x["proposal"]=copy.deepcopy(x["baseline"])
        x["intervention"].update(investment=0,monthly_cost=0,reach=1,support_reach=1,success=0)
        r=self.run_model(x)
        m=r["options"][2]["metrics"]
        self.assertEqual(m["diverted"]["mean"],0)
        self.assertAlmostEqual(m["annual_cost_change"]["mean"],m["annual_review_cost"]["mean"])
