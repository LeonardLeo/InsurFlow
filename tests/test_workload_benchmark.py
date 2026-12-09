import unittest
from insurflow.workload_benchmark import measure

class WorkloadBenchmarkTests(unittest.TestCase):
    def test_invalid_inputs(self):
        for args in ((99,480,4),(1000,801,4),(1000,480,5),(True,480,4)):
            with self.assertRaises(ValueError):measure(*args)
    def test_authenticated_mixed_workload(self):
        r=measure(1000,20,2)
        self.assertTrue(r["consistent_previews"])
        self.assertTrue(r["duplicate_record_prevention"])
        self.assertEqual(r["requests"],8)
        self.assertEqual(r["unique_investigations"],1)
        self.assertEqual(r["unique_incidents"],4)
        self.assertEqual(r["verified_chain_entries"],5)
        self.assertEqual(r["warm_cache_stats"]["computations"],1)
        self.assertEqual(r["cache_stats"]["computations"],2)
        self.assertEqual(r["cold_burst"]["requests"],2)
