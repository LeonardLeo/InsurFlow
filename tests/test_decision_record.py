import copy
import unittest
from insurflow.decision_record import review,bundle,html_brief
from insurflow.investigation import build,assess,template
from insurflow.connected_workforce import example_inputs
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.evidence import fingerprint
from insurflow.audit import AuditStore
from insurflow.sealed_audit import SealedAudit

class DecisionRecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        b=generate_book(1000);r=generate_linked(b,1000)
        x=example_inputs();x["demand"]["contacts"]=40
        x["gates"].update(min_service=0,max_abandonment=1,max_annual_cost_change=10000000,max_missed_break_minutes=4800,max_resolution_loss_pp=2)
        cls.plan=build(b,r,x,"combined",runs=10)
        from insurflow.plan_sensitivity import assess_sensitivity
        cls.sens=[{"id":i+10,"actor":"analyst","recorded_at":"2026-01-01T00:00:00Z","result":assess_sensitivity(b,r,cls.plan,name)} for i,name in enumerate(("base","compound_pressure"))]
        cls.safe={"id":2,"actor":"analyst","recorded_at":"2026-01-01T00:00:00Z","result":assess(cls.plan,template(cls.plan,"safe"))}
        cls.harm={"id":3,"actor":"analyst","recorded_at":"2026-01-01T00:01:00Z","result":assess(cls.plan,template(cls.plan,"harm"))}
    def test_positive_review_and_later_pilot(self):
        r=review(self.plan,1,[self.safe],2,"candidate_for_further_review","Review only.","reviewer","analyst",self.sens)
        entry={"id":4,"recorded_at":"2026-01-01T00:02:00Z","result":r}
        b=bundle(self.plan,1,[self.safe],[entry],"analyst",self.sens)
        self.assertEqual(b["status"],"candidate_for_further_review")
        self.assertTrue(b["review_current"])
        self.assertEqual(b["bundle_id"],fingerprint({k:v for k,v in b.items() if k!="bundle_id"}))
        b=bundle(self.plan,1,[self.safe,self.harm],[entry],"analyst",self.sens)
        self.assertEqual(b["status"],"review_outdated")
    def test_conflicting_pilot_and_author_blocks(self):
        for pilots,actor,author,pilot_id in (([self.safe,self.harm],"reviewer","analyst",2),([self.safe],"analyst","analyst",2),([self.safe],"analyst","other",2),([self.safe],"reviewer","analyst",3),([],"reviewer","analyst",None)):
            with self.assertRaises(ValueError):review(self.plan,1,pilots,pilot_id,"candidate_for_further_review","Review only.",actor,author,self.sens)
    def test_html_escapes_review_note(self):
        r=review(self.plan,1,[self.harm],3,"needs_work","<script>alert(1)</script>","reviewer","analyst")
        b=bundle(self.plan,1,[self.harm],[{"id":4,"recorded_at":"2026-01-01T00:02:00Z","result":r}],"analyst")
        html=html_brief(b)
        self.assertIn("&lt;script&gt;",html)
        self.assertNotIn("<script>",html)
        self.assertIn(b["bundle_id"],html)
        self.assertIn("No deployment authorised",html)
    def test_parent_filtered_before_limit(self):
        for store in (AuditStore(),SealedAudit(":memory:",b"k"*32)):
            try:
                def write(parent,index):
                    args={"actor":"analyst","role":"analyst"} if isinstance(store,SealedAudit) else {}
                    return store.record("a"*64,"investigation_pilot",{"status":"review","investment_evidence_id":parent,"index":index},**args)
                target=write("b"*64,0)
                for i in range(105):write("c"*64,i)
                self.assertEqual([r["id"] for r in store.history("a"*64,"investigation_pilot",limit=100,parent="b"*64)],[target["id"]])
            finally:store.close()

    def test_sensitivity_required_and_outdated_review(self):
        with self.assertRaises(ValueError):review(self.plan,1,[self.safe],2,"candidate_for_further_review","Review only.","reviewer","analyst")
        with self.assertRaises(ValueError):review(self.plan,1,[self.safe],2,"candidate_for_further_review","Review only.","reviewer","analyst",self.sens[:1])
        r=review(self.plan,1,[self.safe],2,"needs_work","More evidence.","reviewer","analyst")
        entry={"id":4,"recorded_at":"2026-01-01T00:02:00Z","result":r}
        self.assertEqual(bundle(self.plan,1,[self.safe],[entry],"analyst")["status"],"needs_work")
        self.assertEqual(bundle(self.plan,1,[self.safe],[entry],"analyst",self.sens)["status"],"review_outdated")
        legacy=copy.deepcopy(r);legacy["schema"]="insurflow-investigation-review-v1";legacy.pop("sensitivity_refs")
        legacy["evidence_id"]=fingerprint({k:v for k,v in legacy.items() if k!="evidence_id"})
        self.assertEqual(bundle(self.plan,1,[self.safe],[{**entry,"result":legacy}],"analyst")["status"],"review_outdated")
