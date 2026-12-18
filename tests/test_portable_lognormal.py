import math
from statistics import NormalDist
import unittest
from insurflow.numerics import PORTABLE,LOGNORMAL_PROFILE,portable_lognormal_factor,portable_lognormal_arrivals,portable_arrivals
from insurflow.connected_workforce import example_inputs
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.investigation import build
from insurflow.plan_sensitivity import assess_sensitivity
from insurflow.decision_record import sensitivity_refs
from insurflow.evidence import fingerprint

class PortableLognormalTests(unittest.TestCase):
    def test_approximation_against_independent_normaldist(self):
        for u in [1e-14,1e-9,.0001,.02425,.1,.25,.5,.75,.9,.97575,.9999,1-1e-9,1-1e-14]:
            with self.subTest(u=u):
                expected=math.exp(NormalDist().inv_cdf(u)-.5)
                self.assertLess(abs(portable_lognormal_factor(u)/expected-1),1e-7)
        self.assertEqual(portable_lognormal_factor(.5).hex(),math.exp(-.5).hex())
        for u in (-1,2,float("nan"),True):
            with self.assertRaises(ValueError):portable_lognormal_factor(u)
    def test_common_draws_and_repetition(self):
        d=example_inputs()["demand"]
        a=portable_arrivals(d,42);b=portable_lognormal_arrivals(d,42)
        self.assertEqual([v[:3]+v[4:] for v in a],[v[:3]+v[4:] for v in b])
        self.assertNotEqual([v[3] for v in a],[v[3] for v in b])
        self.assertEqual(b,portable_lognormal_arrivals(d,42))
    def test_versioned_evidence_and_review_binding(self):
        b=generate_book(1000);r=generate_linked(b,1000);x=example_inputs();x["demand"]["contacts"]=30
        p=build(b,r,x,"combined",runs=10,numerical_profile=PORTABLE)
        s=assess_sensitivity(b,r,p)
        self.assertEqual(s["schema"],"insurflow-plan-sensitivity-v2")
        self.assertEqual(s["lognormal_profile"],LOGNORMAL_PROFILE)
        self.assertEqual(s["report_id"],fingerprint({k:v for k,v in s.items() if k!="report_id"}))
        self.assertEqual(sensitivity_refs(p,[{"id":1,"result":s}])[0]["report_id"],s["report_id"])
        bad={**s,"lognormal_profile":"unknown"}
        bad["report_id"]=fingerprint({k:v for k,v in bad.items() if k!="report_id"})
        with self.assertRaises(ValueError):sensitivity_refs(p,[{"id":1,"result":bad}])
