"""Exact profile identity and backwards-compatible recorded plan replay."""
import copy
import random
import unittest
from insurflow.numerics import LEGACY,PORTABLE,exponential,portable_arrivals
from insurflow.workforce import generate
from insurflow.connected_workforce import example_inputs
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.investigation import build,check_integrity
from insurflow.plan_sensitivity import assess_sensitivity
from insurflow.evidence import fingerprint

class NumericsTests(unittest.TestCase):
    def test_exact_exponential_fixture(self):
        # u=1/2, rate=1: nearest binary64 representation of ln(2).
        class Half:
            def random(self):return .5
        self.assertEqual(exponential(Half(),1).hex(),"0x1.62e42fefa39efp-1")
    def test_preserve_uniform_stream_and_order(self):
        d=example_inputs()["demand"]
        a=generate(d,42);b=portable_arrivals(d,42)
        self.assertEqual([v[:3] for v in a],[v[:3] for v in b])
        for x,y in zip(a,b):
            self.assertAlmostEqual(x[3],y[3],places=11)
            self.assertAlmostEqual(x[4],y[4],places=11)
        self.assertEqual(b,portable_arrivals(d,42))
    def test_legacy_and_portable_identity(self):
        b=generate_book(1000);r=generate_linked(b,1000);x=example_inputs();x["demand"]["contacts"]=30
        old=build(b,r,x,"combined",runs=10)
        self.assertEqual(old,build(b,r,x,"combined",runs=10,numerical_profile=LEGACY))
        self.assertNotIn("numerical_profile",old);check_integrity(old)
        new=build(b,r,x,"combined",runs=10,numerical_profile=PORTABLE)
        check_integrity(new)
        self.assertNotEqual(old["plan_id"],new["plan_id"])
        self.assertEqual(new["numerical_profile"],PORTABLE)
        self.assertTrue(assess_sensitivity(b,r,new)["reference_replayed"])
        bad=copy.deepcopy(new);bad["numerical_profile"]=LEGACY
        bad["evidence_id"]=fingerprint({k:v for k,v in bad.items() if k!="evidence_id"})
        with self.assertRaises(ValueError):check_integrity(bad)
