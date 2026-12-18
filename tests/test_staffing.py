import unittest
from insurflow.staffing import Demand, arrivals, simulate, compare_staffing, arrival_minute

class StaffingTests(unittest.TestCase):
    def test_contact_accounting(self):
        d=Demand()
        r=simulate(arrivals(d,42),8,d)
        self.assertEqual(r["offered"],r["served"]+r["abandoned"])
        self.assertLessEqual(r["answered_within_target"],r["served"])
        self.assertTrue(0<=r["shift_utilisation"]<=1)
    def test_exact_queue(self):
        d=Demand(contacts=3,shift_minutes=60,target_minutes=2,hourly_cost=60)
        r=simulate([(0,10,20),(1,10,2),(2,5,20)],1,d)
        self.assertEqual(r["served"],2)
        self.assertEqual(r["abandoned"],1)
        self.assertEqual(r["mean_served_wait_minutes"],4)
        self.assertAlmostEqual(r["shift_utilisation"],.25)
        self.assertEqual(r["staff_cost"],60)
    def test_overtime(self):
        d=Demand(contacts=1,shift_minutes=60,hourly_cost=60)
        r=simulate([(55,10,5)],1,d)
        self.assertEqual(r["overtime_minutes"],5)
        self.assertEqual(r["staff_cost"],65)
    def test_empty(self):
        d=Demand(contacts=0)
        r=compare_staffing(d,(8,),runs=2)["options"][0]["metrics"]
        self.assertIsNone(r["service_level"])
        self.assertEqual(r["staff_cost"]["mean"],1280)
    def test_reproducibility(self):
        d=Demand(contacts=100)
        self.assertEqual(compare_staffing(d,runs=3),compare_staffing(d,runs=3))
    def test_invalid(self):
        for kwargs in ({"contacts":-1},{"handle_minutes":float("nan")},{"patience_minutes":0}):
            with self.assertRaises(ValueError):
                Demand(**kwargs)
        for agents in ((0,), (8,8), (201,)):
            with self.assertRaises(ValueError):
                compare_staffing(Demand(contacts=10),agents,runs=1)
    def test_uncongested(self):
        d=Demand(contacts=2,shift_minutes=60)
        r=simulate([(0,10,1),(0,10,1)],2,d)
        self.assertEqual(r["service_level"],1)
        self.assertEqual(r["abandonment_rate"],0)
    def test_peak_profiles(self):
        uniform=Demand(profile="uniform")
        peak=Demand(profile="morning_peak")
        self.assertEqual(arrival_minute(.25,uniform),120)
        self.assertAlmostEqual(arrival_minute(.45,peak),120)
        self.assertLess(arrival_minute(.25,peak),120)
        events=arrivals(Demand(contacts=4000,profile="morning_peak"),42)
        self.assertTrue(all(0<=a<480 for a,_,_ in events))
        self.assertGreater(sum(a<120 for a,_,_ in events),1600)
