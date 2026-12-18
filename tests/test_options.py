import unittest
from insurflow.options import compare_options
from insurflow.diagnosis import synthetic_records
from insurflow.scenario import Intervention

class OptionsTests(unittest.TestCase):
    def setUp(self):
        self.records=list(synthetic_records(1000))
    def test_baseline(self):
        r=compare_options(self.records,"address_lookup",{"repair":Intervention()},runs=2)
        base=r["options"][0]
        self.assertEqual(base["option"],"no_change")
        self.assertEqual(base["value"]["mean"],0)
        self.assertEqual(base["avoided_contacts"]["mean"],0)
        self.assertEqual(base["resolution_change_pp"]["all"]["mean"],0)
    def test_comparable_volume(self):
        with self.assertRaises(ValueError):
            compare_options(self.records,"address_lookup",{"a":Intervention(),"b":Intervention(monthly_cases=1)},runs=2)
    def test_comparable_cost(self):
        with self.assertRaises(ValueError):
            compare_options(self.records,"address_lookup",{"a":Intervention(),"b":Intervention(hourly_cost=1)},runs=2)
    def test_risky_option(self):
        r=compare_options(self.records,"address_lookup",{"risk":Intervention(reach=1,support_reach=1,success=1,extra_failure_risk=1)},runs=2,max_resolution_loss_pp=0)
        self.assertEqual(r["options"][1]["guardrail"],"review_required")
    def test_reproducible(self):
        options={"a":Intervention()}
        self.assertEqual(compare_options(self.records,"address_lookup",options,runs=2),compare_options(self.records,"address_lookup",options,runs=2))
    def test_baseline_override(self):
        with self.assertRaises(ValueError):
            compare_options(self.records,"address_lookup",{"no_change":Intervention()})
