import copy
import unittest
from insurflow.lifecycle import generate_book
from insurflow.incidents import investigate, FAULTS

class IncidentTests(unittest.TestCase):
    def setUp(self):
        self.book=generate_book(300)
    def test_healthy(self):
        report=investigate(self.book)
        self.assertEqual(report["status"],"reconciled")
        self.assertTrue(report["analytics_released"])
        self.assertEqual(report["manifest"]["policies"]["received"],len(self.book["policies"]))
    def test_faults(self):
        for fault in FAULTS[1:]:
            with self.subTest(fault=fault):
                report=investigate(self.book,fault)
                self.assertEqual(report["status"],"blocked")
                self.assertFalse(report["analytics_released"])
                self.assertIsNone(report["manifest"])
                self.assertGreater(report["requests"],0)
    def test_recovery_and_immutability(self):
        original=copy.deepcopy(self.book)
        investigate(self.book,"orphan")
        self.assertEqual(original,self.book)
        self.assertEqual(investigate(self.book),investigate(original))
    def test_invalid_fault(self):
        with self.assertRaises(ValueError):
            investigate(self.book,"invalid")
