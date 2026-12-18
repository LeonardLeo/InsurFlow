import copy
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request,urlopen
from insurflow.amendments import baseline,version_contract,portfolio_projection
from insurflow.rebilling import reprice,portfolio_rebilling
from insurflow.lifecycle import generate_book
from insurflow.snapshot import MemorySource
from insurflow.revisions import Registry,RevisionConflict
from insurflow.ingestion import IngestionError
from insurflow.workspace import make_server

class RebillingTests(unittest.TestCase):
    def setUp(self):
        self.policy={"id":"P1","product":"home","annual_premium_pence":36500,"start":"2024-01-01",
                     "end":"2024-12-31","scheduled_end":"2024-12-31"}
    def price(self,changes,payments=()):
        contract=version_contract(self.policy,baseline(self.policy),changes)
        return reprice(self.policy,contract,payments)
    def change(self,id,day,premium):
        return {"id":id,"date":day,"changes":{"annual_premium_pence":premium}}
    def test_original_schedule_and_rounding(self):
        r=self.price([])
        self.assertEqual(len(r["schedule"]),12)
        self.assertEqual(sum(x["amount_pence"] for x in r["schedule"]),36500)
        self.assertLessEqual(max(x["amount_pence"] for x in r["schedule"])-min(x["amount_pence"] for x in r["schedule"]),1)
    def test_midterm_debit_and_credit_frozen_charges(self):
        r=self.price([self.change("A","2024-04-10",73000),self.change("B","2024-07-19",18250)])
        self.assertEqual(r["revised_obligation_pence"],38250)
        self.assertEqual(r["net_adjustment_pence"],1750)
        base=self.price([])["schedule"]
        self.assertEqual([x for x in r["schedule"] if x["date"]<"2024-04-10"],[x for x in base if x["date"]<"2024-04-10"])
        self.assertEqual([x["delta_pence"] for x in r["revisions"]],[26500,-24750])
        for v in r["revisions"]:
            self.assertEqual(v["frozen_pence"]+v["immediate_correction_pence"]+sum(x["amount_pence"] for x in v["revised_future"]),v["new_target_pence"])
    def test_late_amendment_additional_charge(self):
        r=self.price([self.change("A","2024-12-30",73000)])
        self.assertEqual(r["revisions"][0]["immediate_correction_pence"],100)
        self.assertEqual(r["schedule"][-1],{"date":"2024-12-30","kind":"additional_charge","amount_pence":100})
    def test_late_credit_and_no_negative_instalment(self):
        r=self.price([self.change("A","2024-12-30",0)])
        self.assertEqual(r["schedule"][-1],{"date":"2024-12-30","kind":"credit_note","amount_pence":-100})
        self.assertEqual(sum(x["amount_pence"] for x in r["schedule"]),36400)
    def test_cancelled_term_credit_and_recorded_receipts(self):
        self.policy["end"]="2024-01-31"
        paid={"id":"PAY","policy_id":"P1","date":"2024-01-01","amount_pence":3041,"status":"paid"}
        r=self.price([self.change("A","2024-01-11",0)],[paid])
        self.assertEqual(r["base_obligation_pence"],3000)
        self.assertEqual(r["revised_obligation_pence"],1000)
        self.assertEqual(r["schedule"][-1]["amount_pence"],-2000)
        self.assertEqual(r["recorded_receipts_pence"],3041)
        self.assertEqual(r["excess_recorded_receipts_pence"],2041)
        self.assertEqual(r["uncovered_by_recorded_receipts_pence"],0)
    def test_failed_payment_not_receipt(self):
        p={"id":"PAY","policy_id":"P1","date":"2024-01-01","amount_pence":3041,"status":"failed"}
        r=self.price([],[p])
        self.assertEqual(r["recorded_receipts_pence"],0)
        self.assertEqual(r["uncovered_by_recorded_receipts_pence"],36500)
        with self.assertRaises(ValueError):self.price([],[p,p])
    def test_same_day_precedes_charge_and_zero(self):
        r=self.price([self.change("A","2024-01-01",0)])
        self.assertEqual(r["revisions"][0]["frozen_pence"],0)
        self.assertTrue(all(x["amount_pence"]==0 for x in r["schedule"]))
    def test_tampered_contract(self):
        r=version_contract(self.policy,baseline(self.policy),[])
        r["amended_earned_pence"]+=1
        with self.assertRaises(ValueError):reprice(self.policy,r)
        r=version_contract(self.policy,baseline(self.policy),[])
        r["versions"][0]["state"]["excess_pence"]+=1
        with self.assertRaises(ValueError):reprice(self.policy,r)
    def test_portfolio_reconciles_and_source_immutable(self):
        book=generate_book(1000)
        original=copy.deepcopy(book)
        r=portfolio_rebilling(book)
        t=r["totals"];contract=portfolio_projection(book)["totals"]
        self.assertEqual(t["revised_obligation_pence"],contract["amended_earned_pence"])
        self.assertEqual(t["net_adjustment_pence"],contract["net_adjustment_pence"])
        self.assertEqual(t["recorded_receipts_pence"],sum(p["amount_pence"] for p in book["payments"] if p["status"]=="paid"))
        self.assertEqual(t["revised_obligation_pence"]-t["recorded_receipts_pence"],t["uncovered_by_recorded_receipts_pence"]-t["excess_recorded_receipts_pence"])
        self.assertEqual(book,original)
        for x in r["reports"]:
            self.assertEqual(sum(v["amount_pence"] for v in x["schedule"]),x["revised_obligation_pence"])
            self.assertTrue(all(v["amount_pence"]>=0 for v in x["schedule"] if v["kind"]=="instalment"))

class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.path=Path(self.folder.name)/"snapshots.sqlite3"
        self.a=MemorySource(generate_book(100,42))
        self.b=MemorySource(generate_book(100,43))
    def tearDown(self):self.folder.cleanup()
    def test_stage_activate_rollback_and_restart(self):
        with Registry(self.path) as r:
            a=r.stage(self.a);b=r.stage(self.b)
            self.assertEqual(r.stage(self.a),a)
            self.assertIsNone(r.active())
            with self.assertRaises(ValueError):r.pinned_source()
            r.switch(a,None)
            pinned=r.pinned_source()
            r.switch(b,a)
            self.assertEqual(pinned.get("/v1/snapshot")["snapshot_id"],a)
            self.assertEqual(r.pinned_source().get("/v1/snapshot")["snapshot_id"],b)
            r.switch(a,b,"rollback")
        with Registry(self.path) as r:
            self.assertEqual(r.active(),a)
            self.assertEqual(len(r.status()["staged"]),2)
            self.assertEqual([v["action"] for v in r.status()["switches"]],["rollback","activate","activate"])
    def test_stale_activation_and_unactivated_rollback(self):
        with Registry(self.path) as r:
            a=r.stage(self.a);b=r.stage(self.b);r.switch(a,None)
            with self.assertRaises(RevisionConflict):r.switch(b,None)
            with self.assertRaises(ValueError):r.switch(b,a,"rollback")
            self.assertEqual(r.active(),a)
            self.assertEqual(len(r.status()["switches"]),1)
    def test_corruption_blocks_activation(self):
        with Registry(self.path) as r:
            a=r.stage(self.a);b=r.stage(self.b);r.switch(a,None)
            with r.db:r.db.execute("UPDATE snapshots SET book=? WHERE id=?",(json.dumps(generate_book(100,44)),b))
            with self.assertRaises(ValueError):r.switch(b,a)
            self.assertEqual(r.active(),a)
    def test_failed_stage_retains_active(self):
        with Registry(self.path) as r:
            a=r.stage(self.a);r.switch(a,None)
            source=self.b
            class Fault:
                def get(self,path):
                    p=source.get(path)
                    if path.startswith("/v1/policies?"):p["snapshot_id"]="0"*64
                    return p
            with self.assertRaises(IngestionError):r.stage(Fault())
            self.assertEqual(r.active(),a)
            self.assertEqual(len(r.status()["staged"]),1)
    def test_competing_activation(self):
        with Registry(self.path) as r:
            a=r.stage(self.a);b=r.stage(self.b);c=r.stage(MemorySource(generate_book(100,44)));r.switch(a,None)
        def switch(target):
            with Registry(self.path) as r:
                try:r.switch(target,a);return "committed"
                except RevisionConflict:return "conflict"
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(switch,[b,c])),["committed","conflict"])
        with Registry(self.path) as r:
            self.assertIn(r.active(),(b,c))
            self.assertEqual(len(r.status()["switches"]),2)
    def test_workspace_restart_scopes_evidence(self):
        audit=Path(self.folder.name)/"demo.sqlite3"
        def run(source,record=False):
            with make_server(customers=100,port=0,audit_db=audit,source=source) as server:
                t=threading.Thread(target=server.serve_forever);t.start()
                base="http://127.0.0.1:"+str(server.server_port)
                def get(path):
                    with urlopen(base+path,timeout=30) as response:return json.load(response)
                try:
                    if record:
                        req=Request(base+"/api/incident",data=b'{"fault":"healthy"}',headers={"Content-Type":"application/json"})
                        with urlopen(req,timeout=30) as response:self.assertEqual(response.status,201)
                    return get("/api/integration")["registry_revision"],get("/api/history")
                finally:server.shutdown();t.join()
        with Registry(self.path) as r:
            a=r.stage(self.a);b=r.stage(self.b);r.switch(a,None)
            rev,old=run(r.pinned_source(),True)
            self.assertEqual(rev,a);self.assertEqual(len(old["entries"]),1)
            r.switch(b,a)
            rev,new=run(r.pinned_source())
            self.assertEqual(rev,b);self.assertNotEqual(old["dataset_id"],new["dataset_id"])
            self.assertEqual(new["entries"],[])
            r.switch(a,b,"rollback")
            rev,restored=run(r.pinned_source())
            self.assertEqual(rev,a);self.assertEqual(restored,old)
