import unittest
from insurflow.diverse_workload import measure
from insurflow.evidence import fingerprint

class DiverseWorkloadTests(unittest.TestCase):
    def test_limits(self):
        for w,c in ((1,20),(9,20),(2,401),(True,20)):
            with self.assertRaises(ValueError):measure(w,c)
    def test_repeated_distinct_bursts(self):
        r=measure(2,20)
        self.assertEqual(r["distinct_plans"],8)
        self.assertEqual(r["verified_audit_entries"],4)
        self.assertEqual(r["initial_rejections"],r["successful_retries"])
        self.assertEqual(r["cache"]["active"],0)
        self.assertEqual(r["report_id"],fingerprint({k:v for k,v in r.items() if k!="report_id"}))
