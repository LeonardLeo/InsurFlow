import unittest
from insurflow.benchmark import benchmark,ROUTES

class BenchmarkTests(unittest.TestCase):
    def test_concurrent_response_consistency(self):
        r=benchmark(100,workers=2,repeats=2)
        self.assertTrue(r["consistent_responses"])
        self.assertEqual(r["requests"],12)
        self.assertEqual({v["route"] for v in r["routes"]},set(ROUTES))
        self.assertGreaterEqual(r["p95_ms"],r["median_ms"])
    def test_invalid_workload(self):
        for workers,repeats in ((0,4),(9,4),(2,1),(2,21)):
            with self.assertRaises(ValueError):benchmark(100,workers,repeats)
