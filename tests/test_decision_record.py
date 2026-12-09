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

    def test_register_snapshot_candidate_then_outdated(self):
        from insurflow.decision_register import project
        dataset=self.plan["dataset_id"]
        with self.subTest(mode="sealed"):
            store=SealedAudit(":memory:",b"k"*32)
            try:
                def write(kind,result,actor="analyst"):
                    return store.record(dataset,kind,result,actor=actor,role=actor)["id"]
                i=write("investigation",self.plan)
                def read():
                    r=project(store.decision_snapshot(dataset),dataset)
                    self.assertEqual(r["register_id"],fingerprint({k:v for k,v in r.items() if k!="register_id"}))
                    self.assertEqual(sum(r["counts"].values()),r["returned"])
                    return r["rows"][0]
                row=read()
                self.assertEqual(row["state"],"action_required")
                self.assertIn("pilot_missing",row["blockers"])
                self.assertIn("sensitivity_incomplete",row["blockers"])
                self.assertIn("independent_review_missing",row["blockers"])
                pid=write("investigation_pilot",self.safe["result"])
                for e in self.sens:write("investigation_sensitivity",e["result"])
                pilots=store.history(dataset,"investigation_pilot",parent=self.plan["evidence_id"])
                sens=store.history(dataset,"investigation_sensitivity",parent=self.plan["evidence_id"])
                r=review(self.plan,i,pilots,pid,"candidate_for_further_review","Synthetic review only.","reviewer","analyst",sens)
                write("investigation_review",r,"reviewer")
                row=read()
                self.assertEqual(row["state"],"further_review_candidate")
                self.assertFalse(row["blockers"])
                self.assertEqual(row["bundle_id"],bundle(self.plan,i,pilots,store.history(dataset,"investigation_review",parent=self.plan["evidence_id"]),"analyst",sens)["bundle_id"])
                write("investigation_pilot",self.harm["result"])
                row=read()
                self.assertEqual(row["state"],"action_required")
                self.assertIn("review_outdated",row["blockers"])
                self.assertIn("pilot_checks_unmet",row["blockers"])
                self.assertFalse(row["review_current"])
            finally:store.close()

    def test_register_scope_order_and_unavailable_history(self):
        from insurflow.decision_register import project
        dataset=self.plan["dataset_id"]
        store=AuditStore()
        try:
            i=store.record(dataset,"investigation",self.plan)["id"]
            store.record("b"*64,"investigation",self.plan)
            bad=copy.deepcopy(self.plan);bad["status"]="invalid"
            j=store.record(dataset,"investigation",bad)["id"]
            r=project(store.decision_snapshot(dataset,1),dataset)
            self.assertEqual(r["total_recorded"],2)
            self.assertTrue(r["truncated"])
            self.assertEqual(r["returned"],1)
            self.assertEqual(r["rows"][0]["id"],j)
            self.assertEqual(r["rows"][0]["state"],"evidence_unavailable")
            # A hundred linked records cannot be silently truncated into a decision.
            for n in range(100):
                store.record(dataset,"investigation_pilot",{"status":"review","investment_evidence_id":self.plan["evidence_id"],"index":n})
            r=project(store.decision_snapshot(dataset,10),dataset)
            self.assertEqual([v["id"] for v in r["rows"]],[j,i])
            self.assertTrue(all(v["state"]=="evidence_unavailable" for v in r["rows"]))
            self.assertTrue(all("linked_history_limit" in v["blockers"] for v in r["rows"]))
            self.assertEqual(project(store.decision_snapshot("c"*64),"c"*64)["rows"],[])
            for limit in (0,11,True):
                with self.assertRaises(ValueError):store.decision_snapshot(dataset,limit)
        finally:store.close()

    def test_register_sealed_tamper_blocks(self):
        from insurflow.sealed_audit import AuditIntegrityError
        store=SealedAudit(":memory:",b"k"*32)
        try:
            store.record(self.plan["dataset_id"],"investigation",self.plan,actor="analyst",role="analyst")
            with store.db:store.db.execute("UPDATE investigations SET status='changed'")
            with self.assertRaises(AuditIntegrityError):store.decision_snapshot(self.plan["dataset_id"])
        finally:store.close()

    def test_management_brief_and_register_share_decision_position(self):
        from insurflow.decision_record import decision_position
        b=bundle(self.plan,1,[],[],"analyst")
        pos=decision_position(b)
        html=html_brief(b)
        self.assertIn("CURRENT DECISION POSITION",html)
        self.assertIn(pos["state"].replace("_"," "),html)
        for blocker in pos["blockers"]:self.assertIn(blocker.replace("_"," "),html)
        self.assertIn("Base alternatives (conditional model)",html)
        self.assertIn("Recorded workload by cohort",html)
        self.assertIn(b["bundle_id"],html)
        self.assertIn("No deployment authorised",html)

    def test_register_payload_budget_fails_closed(self):
        from insurflow.decision_register import project
        dataset=self.plan["dataset_id"]
        store=AuditStore()
        try:
            store.record(dataset,"investigation",self.plan)
            for n in range(10):
                store.record(dataset,"investigation_pilot",{"status":"review","investment_evidence_id":self.plan["evidence_id"],
                             "index":n,"filler":"x"*450000})
            row=project(store.decision_snapshot(dataset),dataset)["rows"][0]
            self.assertEqual(row["state"],"evidence_unavailable")
            self.assertEqual(row["blockers"],["register_byte_budget"])
            self.assertNotIn("bundle_id",row)
        finally:store.close()

    def test_brief_rejects_tampered_bundle_and_names_tables(self):
        b=bundle(self.plan,1,[self.harm],[],"analyst")
        html=html_brief(b)
        self.assertEqual(html.count('tabindex="0" role="region"'),5)
        for name in ("Recorded workload by cohort","Base alternatives","Selected strategy stress tests","Supplied synthetic pilot evidence","Recorded assumption challenges"):
            self.assertIn('<caption>'+name+'</caption>',html)
        for field,value in (("status","candidate_for_further_review"),("bundle_id","0"*64),("review_current",True)):
            bad=copy.deepcopy(b);bad[field]=value
            with self.assertRaises(ValueError):html_brief(bad)
            if field!="bundle_id":
                bad["bundle_id"]=fingerprint({k:v for k,v in bad.items() if k!="bundle_id"})
                with self.assertRaises(ValueError):html_brief(bad)
