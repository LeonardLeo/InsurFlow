import unittest
from insurflow.model import generate
from insurflow.scenario import Intervention, experiment

class ScenarioTests(unittest.TestCase):
    def setUp(self): self.events=list(generate(500))
    def run_case(self, **kwargs): return experiment(self.events,Intervention(**kwargs),runs=5)['results']
    def test_zero_reach(self):
        a=self.run_case(reach=0,support_reach=0)['all']; self.assertEqual(a['hours_released']['mean'],0); self.assertEqual(a['resolution_change_pp']['mean'],0)
    def test_reproducible(self): self.assertEqual(experiment(self.events,runs=3),experiment(self.events,runs=3))
    def test_order_invariance(self): self.assertEqual(experiment(self.events,runs=3),experiment(reversed(self.events),runs=3))
    def test_failed_attempt_cost(self): self.assertLess(self.run_case(reach=1,support_reach=1,success=0)['all']['hours_released']['mean'],0)
    def test_no_extra_risk(self): self.assertEqual(self.run_case(extra_failure_risk=0)['all']['resolution_change_pp']['mean'],0)
    def test_full_risk(self): self.assertLess(self.run_case(reach=1,support_reach=1,success=1,extra_failure_risk=1)['all']['resolution_change_pp']['mean'],0)
    def test_cohort_accounting(self):
        a=self.run_case(); self.assertAlmostEqual(a['all']['avoided_contacts']['mean'],a['support']['avoided_contacts']['mean']+a['other']['avoided_contacts']['mean'])
    def test_invalid(self):
        for x in (-1,2,float('nan')): self.assertRaises(ValueError,Intervention,reach=x)
    def test_empty(self): self.assertRaises(ValueError,experiment,[])
    def test_duplicate(self): self.assertRaises(ValueError,experiment,self.events+self.events[:1])
    def test_range(self):
        a=self.run_case()['all']['annual_capacity_value']; self.assertLessEqual(a['p05'],a['p95'])
    def test_cost_identity(self):
        a=self.run_case(investment=100,monthly_cost=10)['all']; self.assertAlmostEqual(a['annual_capacity_value']['mean']-220,a['first_year_capacity_less_costs']['mean'])
