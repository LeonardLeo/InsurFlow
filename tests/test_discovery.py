import unittest
from dataclasses import replace
from insurflow.model import generate
from insurflow.discovery import discover, interval

class DiscoveryTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(discover([])["signals"], [])
    def test_duplicate(self):
        e = next(generate(1))
        with self.assertRaises(ValueError):
            discover([e,e])
    def test_order(self):
        events = list(generate(100))
        self.assertEqual(discover(events), discover(reversed(events)))
    def test_paths(self):
        self.assertEqual(sum(p["cases"] for p in discover(generate(100))["paths"]),100)
    def test_signal(self):
        r = discover(generate(10000))
        self.assertIn("digital_incomplete", [s["metric"] for s in r["signals"]])
    def test_small_sample(self):
        self.assertEqual(discover(generate(100),min_cases=1000)["signals"],[])
    def test_denominator(self):
        r = discover(generate(100))
        row = next(x for x in r["comparisons"] if x["metric"]=="digital_incomplete")
        self.assertEqual(sum(g["eligible"] for g in row["groups"].values()),sum(e.activity=="request_received" and e.channel=="web" for e in generate(100)))
    def test_invalid_threshold(self):
        with self.assertRaises(ValueError):
            discover([],min_gap=2)
    def test_interval(self):
        self.assertAlmostEqual(interval(0,100)[0],0)
        self.assertAlmostEqual(interval(100,100)[1],1)
    def test_inconsistent_cohort(self):
        events = list(generate(1))
        events[1] = replace(events[1],support_required=not events[0].support_required)
        with self.assertRaises(ValueError):
            discover(events)
