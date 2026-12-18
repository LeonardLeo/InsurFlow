from concurrent.futures import ThreadPoolExecutor
from threading import Event
import time
import unittest
from insurflow.computation import CalculationCache,CalculationBusy

class CalculationTests(unittest.TestCase):
    def test_canonical_order_and_defensive_copies(self):
        c=CalculationCache()
        def compute(x):return {"result":[x["a"],x["b"]]}
        r=c.calculate("plan",{"a":1,"b":2},compute);r["result"].append(3)
        self.assertEqual(c.calculate("plan",{"b":2,"a":1},compute),{"result":[1,2]})
        self.assertEqual(c.stats()["computations"],1)
        self.assertEqual(c.stats()["hits"],1)
        c.calculate("other",{"a":1,"b":2},compute)
        c.calculate("plan",{"a":True,"b":2},compute)
        self.assertEqual(c.stats()["computations"],3)
    def test_single_flight_and_admission(self):
        c=CalculationCache(active_limit=1,waiter_limit=1)
        started=Event();release=Event()
        def slow(x):
            started.set()
            if not release.wait(5):raise RuntimeError("test deadline")
            return x
        with ThreadPoolExecutor(max_workers=2) as pool:
            first=pool.submit(c.calculate,"plan",{"x":1},slow)
            try:
                self.assertTrue(started.wait(5))
                second=pool.submit(c.calculate,"plan",{"x":1},slow)
                deadline=time.monotonic()+5
                while c.stats()["joined"]<1 and time.monotonic()<deadline:time.sleep(.001)
                self.assertEqual(c.stats()["joined"],1)
                with self.assertRaises(CalculationBusy):c.calculate("plan",{"x":2},slow)
                with self.assertRaises(CalculationBusy):c.calculate("plan",{"x":1},slow)
            finally:release.set()
            self.assertEqual(first.result(5),second.result(5))
        self.assertEqual(c.stats()["computations"],1)
        self.assertEqual(c.stats()["rejected"],2)
        self.assertEqual(c.stats()["active"],0)
    def test_failure_not_cached(self):
        c=CalculationCache()
        def bad(x):raise ValueError("invalid")
        with self.assertRaises(ValueError):c.calculate("plan",{},bad)
        self.assertEqual(c.stats()["entries"],0)
        self.assertEqual(c.calculate("plan",{},lambda x:{"ok":True}),{"ok":True})
        self.assertEqual(c.stats()["computations"],2)
    def test_lru_and_byte_budget(self):
        c=CalculationCache(entries=2,byte_limit=100)
        f=lambda x:{"v":x}
        for x in (1,2,1,3,2):c.calculate("test",x,f)
        self.assertEqual(c.stats()["computations"],4)
        self.assertEqual(c.stats()["evictions"],2)
        c.calculate("test",4,lambda x:{"v":"x"*200})
        self.assertLessEqual(c.stats()["bytes"],100)
        self.assertEqual(c.stats()["entries"],2)
    def test_disabled_and_nonfinite(self):
        c=CalculationCache(enabled=False)
        for _ in range(2):c.calculate("test",1,lambda x:x)
        self.assertEqual(c.stats()["computations"],2)
        self.assertEqual(c.stats()["entries"],0)
        with self.assertRaises(ValueError):c.calculate("test",float("nan"),lambda x:x)
