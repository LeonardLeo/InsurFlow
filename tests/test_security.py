import json
import os
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from insurflow.security import Access,new_user,create_config,permits
from insurflow.sealed_audit import SealedAudit,AuditIntegrityError
from insurflow.audit import AuditStore
from insurflow.workspace import make_server
from test_investment_evidence import example_plan

# Deliberately fictional test credentials; not installed in the application.
PASSWORD="synthetic-test-only-42"
KEY=b"k"*32
DATASET="a"*64

def config():
    return {"schema":1,"audit_key":KEY.hex(),"users":{role:new_user(role,PASSWORD,role) for role in ("analyst","reviewer","viewer")}}

class AccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config=config()
    def test_salts_and_password_storage(self):
        u=new_user("analyst",PASSWORD,"analyst")
        v=new_user("analyst",PASSWORD,"analyst")
        self.assertNotEqual(u["salt"],v["salt"])
        self.assertNotEqual(u["hash"],v["hash"])
        self.assertNotIn(PASSWORD,json.dumps(u))
    def test_invalid_accounts(self):
        for name,password,role in (("x",PASSWORD,"analyst"),("analyst","short","analyst"),("analyst",PASSWORD,"admin")):
            with self.assertRaises(ValueError):new_user(name,password,role)
    def test_session_expiry_and_revocation(self):
        clock=[100.]
        a=Access(self.config,clock=lambda:clock[0],ttl=60)
        token=a.login("analyst",PASSWORD)
        self.assertEqual(a.identify(token),{"username":"analyst","role":"analyst"})
        self.assertNotIn(token,a.sessions)
        clock[0]=160
        self.assertIsNone(a.identify(token))
        token=a.login("analyst",PASSWORD)
        a.logout(token)
        self.assertIsNone(a.identify(token))
    def test_invalid_credentials_and_rate_limit(self):
        clock=[0.]
        a=Access(self.config,clock=lambda:clock[0])
        for _ in range(10):self.assertIsNone(a.login("unknown","wrong"))
        self.assertIsNone(a.login("analyst",PASSWORD))
        clock[0]=61
        self.assertIsNotNone(a.login("analyst",PASSWORD))
    def test_permissions(self):
        self.assertTrue(permits("viewer","read"))
        self.assertFalse(permits("viewer","model"))
        self.assertFalse(permits("viewer","record"))
        self.assertTrue(permits("analyst","record"))
        self.assertFalse(permits("analyst","review"))
        self.assertTrue(permits("reviewer","model"))
        self.assertTrue(permits("reviewer","review"))
        self.assertFalse(permits("reviewer","record"))
        self.assertFalse(permits("admin","read"))
    def test_config_exclusive_and_permissions(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"access.json"
            create_config(path,self.config["users"])
            self.assertIsNotNone(Access.from_file(path).login("viewer",PASSWORD))
            with self.assertRaises(FileExistsError):create_config(path,self.config["users"])
            if os.name!="nt":
                path.chmod(0o644)
                with self.assertRaises(ValueError):Access.from_file(path)

class SealTests(unittest.TestCase):
    def record(self,s,index=1,actor="analyst"):
        return s.record(DATASET,"decision",{"status":"review","index":index},actor=actor,role="analyst")
    def test_persistence_and_dedup_attribution(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"secure.sqlite3"
            s=SealedAudit(path,KEY)
            a=self.record(s)
            b=self.record(s,actor="second")
            self.assertTrue(b["already_recorded"])
            self.assertEqual(a["id"],b["id"])
            self.assertEqual(b["actor"],"analyst")
            self.assertEqual(s.verify()["entries"],1)
            s.close()
            s=SealedAudit(path,KEY)
            self.assertEqual(s.history(DATASET)[0]["mac"],a["mac"])
            self.assertEqual(s.author(DATASET,"decision",a["id"]),"analyst")
            s.close()
            with self.assertRaises(AuditIntegrityError):SealedAudit(path,b"z"*32)
            with self.assertRaises(ValueError):AuditStore(path)
    def test_payload_author_and_interior_tampering(self):
        for sql in ("UPDATE investigations SET payload='{}' WHERE id=1",
                    "UPDATE evidence_seals SET actor='other' WHERE entry_id=1",
                    "DELETE FROM investigations WHERE id=1",
                    "DELETE FROM evidence_seals WHERE entry_id=1"):
            with self.subTest(sql=sql):
                s=SealedAudit(":memory:",KEY)
                try:
                    self.record(s);self.record(s,2)
                    with s.db:s.db.execute(sql)
                    with self.assertRaises(AuditIntegrityError):s.history(DATASET)
                    with self.assertRaises(AuditIntegrityError):self.record(s,3)
                finally:s.close()
    def test_checkpoint_detects_suffix_deletion(self):
        s=SealedAudit(":memory:",KEY)
        try:
            self.record(s)
            first=s.verify()
            self.record(s,2)
            second=s.verify()
            self.assertEqual(s.verify_checkpoint(first["entries"],first["head_mac"])["status"],"checkpoint_matched")
            with s.db:
                s.db.execute("DELETE FROM investigations WHERE id=2")
                s.db.execute("DELETE FROM evidence_seals WHERE entry_id=2")
            self.assertEqual(s.verify()["entries"],1)
            self.assertEqual(s.verify_checkpoint(second["entries"],second["head_mac"])["status"],"checkpoint_mismatch")
        finally:s.close()
    def test_unsealed_history_rejected_without_migration(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"legacy.sqlite3"
            s=AuditStore(path)
            s.record(DATASET,"decision",{"status":"review"})
            s.close()
            if os.name!="nt":path.chmod(0o600)
            with self.assertRaises(AuditIntegrityError):SealedAudit(path,KEY)
            s=AuditStore(path)
            self.assertEqual(len(s.history(DATASET)),1)
            s.close()
    def test_concurrent_writers(self):
        s=SealedAudit(":memory:",KEY)
        try:
            with ThreadPoolExecutor(max_workers=5) as pool:
                rows=list(pool.map(lambda i:self.record(s,i),range(20)))
            self.assertEqual(len({r["id"] for r in rows}),20)
            self.assertEqual(s.verify()["entries"],20)
        finally:s.close()
    def test_role_enforced_in_store(self):
        s=SealedAudit(":memory:",KEY)
        try:
            with self.assertRaises(ValueError):s.record(DATASET,"decision",{"status":"review"},actor="reviewer",role="reviewer")
            with self.assertRaises(ValueError):s.record(DATASET,"review",{"status":"needs_work"},actor="analyst",role="analyst")
            with self.assertRaises(ValueError):s.record(DATASET,"decision",{"status":"review"})
        finally:s.close()

class SecureWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.access=Access(config())
        cls.server=make_server(customers=1000,port=0,access=cls.access)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.server.server_port)
        cls.tokens={r:cls.access.login(r,PASSWORD) for r in ("analyst","viewer","reviewer")}
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.thread.join();cls.server.server_close()
    def request(self,path,body=None,role=None,expected=200,origin=True,host=None,token=None):
        headers={}
        if role or token:headers["Cookie"]="insurflow_session="+(token or self.tokens[role])
        if body is not None:
            headers["Content-Type"]="application/json"
            if origin:headers["Origin"]=self.base if origin is True else origin
        if host:headers["Host"]=host
        req=Request(self.base+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
        try:
            with urlopen(req,timeout=30) as r:
                self.assertEqual(r.status,expected)
                return json.load(r),r.headers
        except HTTPError as e:
            self.assertEqual(e.code,expected)
            return json.load(e),e.headers
    def test_unauthenticated_and_bad_host(self):
        for route in ("/api/overview","/api/history","/api/audit-integrity","/api/ledger","/api/temporal-billing"):
            self.request(route,expected=401)
        self.request("/api/incident",{"fault":"healthy"},expected=401)
        self.request("/api/overview",role="viewer",host="untrusted.example",expected=403)
    def test_cookie_login_and_logout(self):
        _,headers=self.request("/api/login",{"username":"viewer","password":PASSWORD})
        cookie=headers["Set-Cookie"]
        self.assertIn("HttpOnly",cookie)
        self.assertIn("SameSite=Strict",cookie)
        token=cookie.split(";",1)[0].split("=",1)[1]
        self.request("/api/overview",token=token)
        self.request("/api/logout",{},token=token)
        self.request("/api/overview",token=token,expected=401)
    def test_origin_protection(self):
        for origin in (False,"https://untrusted.example"):
            self.request("/api/incident",{"fault":"healthy"},role="analyst",expected=403,origin=origin)
    def test_roles_and_attribution(self):
        self.request("/api/overview",role="viewer")
        for role in ("viewer","reviewer"):
            self.request("/api/incident",{"fault":"healthy"},role=role,expected=403)
        self.request("/api/stress-search",{},role="viewer",expected=403)
        fixture,_=self.request("/api/temporal-billing?as_of=2024-06-21",role="viewer")
        self.assertEqual(fixture["totals"]["projected_term_obligation_pence"],25000)
        self.request("/api/temporal-billing?as_of=invalid",role="viewer",expected=422)
        r,_=self.request("/api/incident",{"fault":"healthy"},role="analyst",expected=201)
        self.assertEqual(r["audit"]["actor"],"analyst")
        self.assertEqual(r["audit"]["role"],"analyst")
        self.assertEqual(len(r["audit"]["mac"]),64)
        history,_=self.request("/api/history?kind=integration",role="viewer")
        self.assertEqual(history["entries"][0]["actor"],"analyst")
    def test_review_and_non_override(self):
        plan=example_plan()
        plan["demand"]["contacts"]=20
        plan["gates"]["max_annual_cost_change"]=-10000000
        preview,_=self.request("/api/investment-evidence",{"plan":plan},role="analyst")
        self.request("/api/investment-evidence",{"plan":plan,"evidence_id":preview["evidence_id"]},role="reviewer",expected=403)
        saved,_=self.request("/api/investment-evidence",{"plan":plan,"evidence_id":preview["evidence_id"]},role="analyst",expected=201)
        body={"investment_id":saved["audit"]["id"],"pilot_id":None,"verdict":"candidate_for_further_review","note":"Synthetic review only."}
        self.request("/api/review",body,role="reviewer",expected=422)
        body["verdict"]="needs_work"
        self.request("/api/review",body,role="analyst",expected=403)
        self.request("/api/review",body,role="viewer",expected=403)
        reviewed,_=self.request("/api/review",body,role="reviewer",expected=201)
        self.assertEqual(reviewed["audit"]["actor"],"reviewer")
        self.assertEqual(reviewed["investment_evidence_id"],preview["evidence_id"])
        self.assertEqual(reviewed["status"],"needs_work")
    def test_checkpoint_api(self):
        r,_=self.request("/api/audit-integrity",role="viewer")
        self.assertEqual(r["status"],"verified")
        c,_=self.request("/api/audit-checkpoint?entries="+str(r["entries"])+"&head_mac="+r["head_mac"],role="viewer")
        self.assertEqual(c["status"],"checkpoint_matched")
        self.request("/api/audit-checkpoint?entries=-1&head_mac="+r["head_mac"],role="viewer",expected=422)
    def test_workforce_role_boundary(self):
        from test_workforce import fixture
        f=fixture()
        f["demand"]["contacts"]=20
        self.request("/api/workforce",f,expected=401)
        self.request("/api/workforce",f,role="viewer",expected=403)
        for role in ("analyst","reviewer"):
            r,_=self.request("/api/workforce",f,role=role)
            self.assertEqual(r["runs"],20)
    def test_connected_workforce_permission(self):
        from insurflow.connected_workforce import example_inputs
        x=example_inputs()
        self.request("/api/connected-workforce",x,expected=401)
        self.request("/api/connected-workforce",x,role="viewer",expected=403)
    def test_guided_investigation_permissions(self):
        from insurflow.connected_workforce import example_inputs
        x=example_inputs();x["demand"]["contacts"]=40
        req={"inputs":x,"strategy":"combined","stress":.2}
        self.request("/api/investigation",expected=401)
        self.request("/api/investigation-plan",req,role="viewer",expected=403)
        r,_=self.request("/api/investigation-plan",req,role="analyst")
        saved={**req,"evidence_id":r["evidence_id"]}
        self.request("/api/investigation-plan",saved,role="reviewer",expected=403)
        v,_=self.request("/api/investigation-plan",saved,role="analyst",expected=201)
        self.assertEqual(v["audit"]["actor"],"analyst")
        result,_=self.request("/api/investigation?id="+str(v["audit"]["id"]),role="viewer")
        self.assertEqual(result["plan"],r)
    def test_guided_review_lifecycle(self):
        from insurflow.connected_workforce import example_inputs
        from insurflow.investigation import template
        from insurflow.evidence import fingerprint
        x=example_inputs();x["demand"]["contacts"]=40
        x["gates"].update(min_service=0,max_abandonment=1,max_annual_cost_change=10000000,max_missed_break_minutes=4800,max_resolution_loss_pp=2)
        req={"inputs":x,"strategy":"combined","stress":.2}
        self.request("/api/roster-search",{"inputs":x,"strategy":"combined","stress":.2,"budget":2},role="viewer",expected=403)
        plan,_=self.request("/api/investigation-plan",req,role="analyst")
        saved,_=self.request("/api/investigation-plan",{**req,"evidence_id":plan["evidence_id"]},role="analyst",expected=201)
        i=saved["audit"]["id"]
        def record_pilot(scenario):
            body={"investigation_id":i,"csv":template(plan,scenario)}
            result,_=self.request("/api/investigation-pilot",body,role="analyst")
            result,_=self.request("/api/investigation-pilot",{**body,"evidence_id":result["evidence_id"]},role="analyst",expected=201)
            return result["audit"]["id"]
        pilot=record_pilot("safe")
        path="/api/investigation-brief?format=json&id="+str(i)
        before,_=self.request(path,role="reviewer")
        review={"investigation_id":i,"pilot_id":pilot,"verdict":"candidate_for_further_review","note":"Synthetic planning only.","expected_bundle_id":before["bundle_id"]}
        self.request("/api/investigation-review",review,role="reviewer",expected=422)
        for scenario in ("base","compound_pressure"):
            req_s={"investigation_id":i,"scenario":scenario}
            s,_=self.request("/api/plan-sensitivity",req_s,role="analyst")
            self.request("/api/plan-sensitivity",{**req_s,"evidence_id":s["report_id"]},role="reviewer",expected=403)
            self.request("/api/plan-sensitivity",{**req_s,"evidence_id":s["report_id"]},role="analyst",expected=201)
        self.request("/api/investigation-review",review,role="reviewer",expected=422)
        now,_=self.request(path,role="reviewer");review["expected_bundle_id"]=now["bundle_id"]
        self.request("/api/investigation-review",review,role="analyst",expected=403)
        self.request("/api/investigation-review",review,role="viewer",expected=403)
        r,_=self.request("/api/investigation-review",review,role="reviewer",expected=201)
        self.assertEqual(r["audit"]["actor"],"reviewer")
        path="/api/investigation-brief?format=json&id="+str(i)
        b,_=self.request(path,role="viewer")
        self.assertEqual(b["status"],"candidate_for_further_review")
        self.assertEqual(b["bundle_id"],fingerprint({k:v for k,v in b.items() if k!="bundle_id"}))
        reg,_=self.request("/api/decision-register",role="viewer")
        row=next(v for v in reg["rows"] if v["id"]==i)
        self.assertEqual(row["bundle_id"],b["bundle_id"])
        self.assertEqual(row["state"],"further_review_candidate")
        record_pilot("harm")
        b,_=self.request(path,role="viewer")
        self.assertEqual(b["status"],"review_outdated")
        reg,_=self.request("/api/decision-register",role="viewer")
        row=next(v for v in reg["rows"] if v["id"]==i)
        self.assertEqual(row["bundle_id"],b["bundle_id"])
        self.assertIn("review_outdated",row["blockers"])
        self.assertIn("pilot_checks_unmet",row["blockers"])
        self.request("/api/investigation-review",review,role="reviewer",expected=422)
        review["expected_bundle_id"]=b["bundle_id"]
        r,_=self.request("/api/investigation-review",{**review,"verdict":"needs_work"},role="reviewer",expected=201)
        self.assertEqual(r["status"],"needs_work")
    def test_cached_plan_still_requires_role_and_fingerprint(self):
        from insurflow.connected_workforce import example_inputs
        x=example_inputs();x["demand"]["contacts"]=39
        req={"inputs":x,"strategy":"combined","stress":.2}
        plan,_=self.request("/api/investigation-plan",req,role="analyst")
        self.request("/api/investigation-plan",req,role="viewer",expected=403)
        self.request("/api/investigation-plan",req,expected=401)
        self.request("/api/investigation-plan",{**req,"evidence_id":plan["evidence_id"]},role="reviewer",expected=403)
        self.request("/api/investigation-plan",{**req,"evidence_id":"0"*64},role="analyst",expected=422)
        same,_=self.request("/api/investigation-plan",req,role="reviewer")
        self.assertEqual(same,plan)

    def test_logout_during_inflight_calculation_blocks_record(self):
        from unittest.mock import patch
        from insurflow.connected_workforce import example_inputs
        from insurflow.investigation import build
        x=example_inputs();x["demand"]["contacts"]=37
        req={"inputs":x,"strategy":"combined","stress":.2}
        from insurflow.lifecycle import generate_book
        from insurflow.linked import generate_linked
        b=generate_book(1000);r=generate_linked(b,1000)
        expected=build(b,r,**req,runs=20,seed=42)["evidence_id"]
        entered=threading.Event();release=threading.Event()
        token=self.access.login("analyst",PASSWORD)
        before,_=self.request("/api/audit-integrity",role="viewer")
        def blocked(*args,**kw):
            entered.set()
            if not release.wait(5):raise RuntimeError("test deadline")
            return build(*args,**kw)
        with patch("insurflow.workspace.build_investigation",side_effect=blocked):
            with ThreadPoolExecutor(max_workers=1) as pool:
                pending=pool.submit(self.request,"/api/investigation-plan",{**req,"evidence_id":expected},token=token,expected=401)
                try:
                    self.assertTrue(entered.wait(5))
                    self.request("/api/logout",{},token=token)
                finally:release.set()
                pending.result(30)
        after,_=self.request("/api/audit-integrity",role="viewer")
        self.assertEqual(before["entries"],after["entries"])
    def test_recorded_sensitivity_permissions(self):
        from insurflow.connected_workforce import example_inputs
        x=example_inputs();x["demand"]["contacts"]=36
        q={"inputs":x,"strategy":"combined","stress":.2}
        p,_=self.request("/api/investigation-plan",q,role="analyst")
        saved,_=self.request("/api/investigation-plan",{**q,"evidence_id":p["evidence_id"]},role="analyst",expected=201)
        req={"investigation_id":saved["audit"]["id"],"scenario":"base"}
        result,_=self.request("/api/plan-sensitivity",req,role="reviewer")
        self.assertEqual(result["investment_evidence_id"],p["evidence_id"])
        self.request("/api/plan-sensitivity",req,role="viewer",expected=403)
        self.request("/api/plan-sensitivity",req,expected=401)
        self.request("/api/plan-sensitivity",{**req,"investigation_id":True},role="analyst",expected=422)
        same,_=self.request("/api/plan-sensitivity",req,role="analyst")
        self.assertEqual(same,result)
    def test_legacy_get_model_permission(self):
        for path in ("/api/staffing?contacts=20","/api/joint?contacts=20","/api/decisions?reason=address_lookup&reach=0.5",
                     "/api/evidence?reason=address_lookup&option=digital_repair","/api/incident?fault=healthy"):
            self.request(path,role="viewer",expected=403)
        for path in ("/api/staffing","/api/joint","/api/decisions?reason=address_lookup","/api/history?kind=decision"):
            self.request(path,role="viewer")
        self.request("/api/staffing?contacts=20",role="reviewer")
    def test_portable_investigation_preview_and_record(self):
        from insurflow.connected_workforce import example_inputs
        x=example_inputs();x["demand"]["contacts"]=30
        q={"inputs":x,"strategy":"combined","stress":.2,"numerical_profile":"decimal-log-v1"}
        p,_=self.request("/api/investigation-plan",q,role="analyst")
        self.assertEqual(p["numerical_profile"],"decimal-log-v1")
        self.request("/api/investigation-plan",{**q,"numerical_profile":"unknown"},role="analyst",expected=422)
        self.request("/api/investigation-plan",{k:v for k,v in {**q,"evidence_id":p["evidence_id"]}.items() if k!="numerical_profile"},role="analyst",expected=422)
        saved,_=self.request("/api/investigation-plan",{**q,"evidence_id":p["evidence_id"]},role="analyst",expected=201)
        r,_=self.request("/api/investigation?id="+str(saved["audit"]["id"]),role="viewer")
        self.assertEqual(r["plan"],p)

    def test_decision_register_permissions_and_bounds(self):
        self.request("/api/decision-register",expected=401)
        for query in ("?limit=0","?limit=11","?limit=1&limit=2","?unexpected=1","?limit="):
            self.request("/api/decision-register"+query,role="viewer",expected=422)
        r,_=self.request("/api/decision-register?limit=1",role="viewer")
        self.assertLessEqual(r["returned"],1)
        self.assertTrue(r["sealed"])
        self.assertEqual(sum(r["counts"].values()),r["returned"])
