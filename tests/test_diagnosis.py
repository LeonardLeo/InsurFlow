import unittest
from insurflow.diagnosis import diagnose, synthetic_records

class DiagnosisTests(unittest.TestCase):
    def test_reproducible(self):
        self.assertEqual(diagnose(synthetic_records(1000)), diagnose(synthetic_records(1000)))
    def test_reconcile(self):
        rows = list(synthetic_records(1000))
        report = diagnose(rows)
        failed = {r["case_id"] for r in rows if r["activity"] == "digital_incomplete"}
        self.assertEqual(report["failed_cases"], len(failed))
        self.assertEqual(sum(r["cases"] for r in report["reasons"]), len(failed))
        self.assertEqual(sum(r["contact_minutes"] for r in report["reasons"]), sum(r["duration_minutes"] for r in rows if r["activity"] == "contact_received" and r["case_id"] in failed))
    def test_unknown(self):
        rows = list(synthetic_records(1000))
        for r in rows:
            r["failure_reason"] = None
        report = diagnose(rows)
        self.assertEqual(len(report["reasons"]), 1)
        self.assertEqual(report["reasons"][0]["reason"], "unknown")
    def test_empty(self):
        self.assertEqual(diagnose([])["failed_cases"], 0)
    def test_duplicate(self):
        row = next(synthetic_records(1))
        with self.assertRaises(ValueError):
            diagnose([row,row])
    def test_reorder(self):
        rows = list(synthetic_records(100))
        self.assertEqual(diagnose(rows), diagnose(reversed(rows)))
