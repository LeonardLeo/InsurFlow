import unittest
from insurflow.routing_sensitivity import dispatch,compare,generated
from insurflow.workforce import Team,simulate
from insurflow.connected_workforce import example_inputs
from insurflow.evidence import fingerprint

class RoutingTests(unittest.TestCase):
    def test_patience_boundary_and_closing(self):
        t=[Team("flex",1,5,10,7,8)]
        d={"target":2,"hourly_cost":60}
        r=dispatch([(3,0,"home",3,2),(4,1,"motor",2,3),(8,2,"motor",5,0),(9,3,"home",1,60)],t,d)["overall"]
        self.assertEqual(r["served"],2);self.assertEqual(r["abandoned"],2)
        self.assertEqual(r["within"],2);self.assertEqual(r["missed_break_minutes"],1)
        self.assertEqual(r["overtime_minutes"],3);self.assertEqual(r["paid_minutes"],8)
    def test_product_priority_tradeoff(self):
        t=[Team("flex",1,5,20,5,5)]
        d={"target":10,"hourly_cost":20}
        e=[(0,0,"motor",10,5),(1,1,"home",10,4)]
        a=dispatch(e,t,d,"fcfs");b=dispatch(e,t,d,"home_priority")
        self.assertEqual(a["skills"]["motor"]["served"],1)
        self.assertEqual(b["skills"]["home"]["served"],1)
        self.assertEqual(a["overall"]["served"],b["overall"]["served"])
    def test_single_skill_reference(self):
        t=[Team("home",1,0,480,180,210)]
        d={"target":2,"hourly_cost":20}
        events=[(0,0,"home",5,10),(1,1,"home",5,10),(179,2,"home",4,0),(479,3,"home",5,0)]
        a=simulate(events,t,d);b=dispatch(events,t,d)
        self.assertEqual(a["overall"],b["overall"]);self.assertEqual(a["skills"],b["skills"])
    def test_common_arrivals(self):
        d=example_inputs()["demand"]
        a=generated(d,42,"exponential");b=generated(d,42,"lognormal")
        self.assertEqual([x[:3]+x[4:] for x in a],[x[:3]+x[4:] for x in b])
        self.assertNotEqual([x[3] for x in a],[x[3] for x in b])
    def test_six_options_and_paired_identity(self):
        x=example_inputs();x["demand"]["contacts"]=80
        r=compare(x["demand"],x["proposal"],runs=10)
        self.assertEqual(len(r["options"]),6)
        self.assertEqual(r["report_id"],fingerprint({k:v for k,v in r.items() if k!="report_id"}))
        self.assertTrue(all(v["mean"]==0 for v in r["options"][0]["paired_change"].values()))
        for o in r["options"]:
            m=o["metrics"]
            self.assertAlmostEqual(m["offered"]["mean"],m["served"]["mean"]+m["offered"]["mean"]-m["served"]["mean"])
            self.assertTrue(0<=m["service_level"]["mean"]<=1)
    def test_empty_demand(self):
        x=example_inputs();x["demand"]["contacts"]=0
        r=compare(x["demand"],x["proposal"],runs=10)
        self.assertTrue(all(o["metrics"]["service_level"] is None for o in r["options"]))
