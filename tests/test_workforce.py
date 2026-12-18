import copy
import unittest
from insurflow.workforce import Team,simulate,compare,teams,planned_coverage,generate,demand_from
from insurflow.evidence import fingerprint

def fixture():
    d={"contacts":480,"profile":"morning_peak","home_share":.6,"home_handle":12,"motor_handle":8,
       "patience":8,"target":2,"hourly_cost":20}
    base=[dict(skill=s,count=n,start=0,end=480,break_start=180,break_end=210) for s,n in (("home",4),("motor",4),("flex",2))]
    other=copy.deepcopy(base)
    other[1].update(break_start=210,break_end=240)
    other[2].update(break_start=240,break_end=270)
    gates={"min_service":.8,"max_abandonment":.1,"max_cost_change":0,"max_missed_break_minutes":30}
    return {"demand":d,"baseline":base,"proposal":other,"gates":gates}

class WorkforceTests(unittest.TestCase):
    def setUp(self):
        self.f=fixture()
        self.d=self.f["demand"]
    def test_skill_routing_and_tie_break(self):
        roster=[Team("flex",1,0,480,0,0),Team("home",1,0,480,0,0)]
        r=simulate([(0,0,"home",10,0),(0,1,"motor",10,0)],roster,self.d)
        self.assertEqual(r["overall"]["served"],2)
        self.assertEqual(r["overall"]["within"],2)
        r=simulate([(0,0,"motor",10,60)],roster[1:],self.d)
        self.assertEqual(r["skills"]["motor"]["abandoned"],1)
        self.assertIsNone(r["skills"]["home"]["service_level"])
    def test_break_and_overtime(self):
        roster=[Team("home",1,0,60,20,30)]
        r=simulate([(15,0,"home",10,0),(25,1,"home",5,5),(59,2,"home",6,0)],roster,self.d)["overall"]
        self.assertEqual(r["served"],3)
        self.assertEqual(r["within"],2)
        self.assertEqual(r["missed_break_minutes"],5)
        self.assertEqual(r["overtime_minutes"],5)
        self.assertEqual(r["scheduled_minutes"],50)
        self.assertEqual(r["paid_minutes"],60)
        self.assertEqual(r["staff_cost"],20)
        self.assertAlmostEqual(r["utilisation"],21/60)
    def test_no_new_calls_after_end(self):
        roster=[Team("flex",1,0,60,0,0)]
        r=simulate([(59,0,"motor",10,0),(59,1,"home",1,120),(61,2,"home",1,120)],roster,self.d)
        self.assertEqual(r["overall"]["served"],1)
        self.assertEqual(r["overall"]["abandoned"],2)
        self.assertEqual(r["overall"]["overtime_minutes"],9)
    def test_late_start_and_patience_boundary(self):
        roster=[Team("flex",1,30,60,30,30)]
        r=simulate([(20,0,"home",1,9),(20,1,"motor",1,10)],roster,self.d)
        self.assertEqual(r["overall"]["served"],1)
        self.assertEqual(r["overall"]["abandoned"],1)
        self.assertEqual(r["overall"]["mean_served_wait"],10)
    def test_interval_reconciliation(self):
        roster=teams(self.f["proposal"])
        r=simulate(generate(self.d,42),roster,self.d)
        for k in ("offered","served","abandoned","within"):
            self.assertEqual(sum(v[k] for v in r["skills"].values()),r["overall"][k])
            self.assertEqual(sum(v[k] for v in r["intervals"]),r["overall"][k])
        self.assertEqual(r["overall"]["served"]+r["overall"]["abandoned"],480)
        self.assertEqual(sum(t["served"] for t in r["teams"]),r["overall"]["served"])
        self.assertAlmostEqual(sum(t["paid_minutes"] for t in r["teams"]),r["overall"]["paid_minutes"])
        self.assertLessEqual(r["overall"]["utilisation"],1+1e-12)
    def test_staggered_coverage_conserves_scheduled_minutes(self):
        a,b=(planned_coverage(teams(self.f[k])) for k in ("baseline","proposal"))
        self.assertEqual(sum(sum(v[s] for s in ("home","motor","flex"))*30 for v in a),4500)
        self.assertEqual(sum(sum(v[s] for s in ("home","motor","flex"))*30 for v in b),4500)
        self.assertEqual(sum(a[6][s] for s in ("home","motor","flex")),0)
        self.assertEqual(sum(b[6][s] for s in ("home","motor","flex")),6)
    def test_identical_rosters_paired_zero(self):
        self.f["proposal"]=copy.deepcopy(self.f["baseline"])
        r=compare(**self.f,runs=3)
        self.assertEqual(r["options"]["baseline"],r["options"]["proposal"])
        self.assertEqual(r["paired_change"]["staff_cost"]["p95"],0)
        self.assertTrue(all(v["p95"]==0 and v["p05"]==0 for v in r["paired_change"].values()))
        self.assertEqual(r["report_id"],fingerprint({k:v for k,v in r.items() if k!="report_id"}))
        self.assertEqual(r,compare(**self.f,runs=3))
    def test_zero_demand_not_pass(self):
        self.d["contacts"]=0
        r=compare(**self.f,runs=2)
        self.assertEqual(r["checks"]["overall_service_level"]["status"],"insufficient")
        self.assertEqual(r["status"],"review_required")
    def test_missing_skill_demand_not_pass(self):
        self.d["home_share"]=1
        r=compare(**self.f,runs=2)
        self.assertEqual(r["checks"]["motor_service_level"]["status"],"insufficient")
    def test_bad_skill_cannot_hide_in_average(self):
        self.f["proposal"]=[dict(skill="home",count=20,start=0,end=480,break_start=0,break_end=0)]
        self.f["gates"].update(min_service=.1,max_abandonment=1,max_cost_change=1000000,max_missed_break_minutes=4800)
        r=compare(**self.f,runs=3)
        self.assertEqual(r["checks"]["overall_service_level"]["status"],"met")
        self.assertEqual(r["checks"]["motor_service_level"]["status"],"review")
        self.assertEqual(r["status"],"review_required")
    def test_strict_validations(self):
        for changes in ({"count":True},{"skill":"unknown"},{"start":480},{"break_end":481},{"break_start":0,"break_end":480}):
            with self.assertRaises(ValueError):teams([{**self.f["baseline"][0],**changes}])
        for changes in ({"contacts":1501},{"home_share":float("nan")},{"home_handle":True},{"profile":"unknown"}):
            with self.assertRaises(ValueError):demand_from({**self.d,**changes})
        self.f["gates"]["min_service"]=2
        with self.assertRaises(ValueError):compare(**self.f,runs=1)
    def test_shift_starts_and_ends_coverage_fraction(self):
        r=planned_coverage([Team("home",2,15,45,20,25)])
        self.assertAlmostEqual(r[0]["home"],2/3)
        self.assertEqual(r[1]["home"],1)
