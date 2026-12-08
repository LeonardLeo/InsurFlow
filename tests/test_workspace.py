import json
import threading
import unittest
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from insurflow.workspace import make_server
from insurflow.lifecycle import generate_book
from insurflow.business import analyse_book

class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=make_server(customers=1000,port=0)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()
    def read(self,path):
        with urlopen(self.base+path,timeout=30) as r:
            return json.load(r)
    def test_assets(self):
        for path in ("/","/style.css","/app.js"):
            with urlopen(self.base+path,timeout=5) as r:
                self.assertEqual(r.status,200)
                self.assertTrue(r.read())
    def test_overview(self):
        self.assertEqual(self.read("/api/overview"),analyse_book(generate_book(1000)))
    def test_diagnosis(self):
        d=self.read("/api/diagnosis")
        self.assertEqual(sum(r["cases"] for r in d["reasons"]),d["failed_cases"])
    def test_integration(self):
        d=self.read("/api/integration")
        self.assertTrue(all(v["received"]==v["reported"] for v in d["manifest"].values()))
    def test_decisions(self):
        d=self.read("/api/decisions?reason=address_lookup")
        self.assertEqual(d["options"][0]["option"],"no_change")
        self.assertEqual(d["options"][0]["value"]["mean"],0)
    def test_invalid_reason(self):
        with self.assertRaises(HTTPError) as err:
            self.read("/api/decisions?reason=unknown")
        self.assertEqual(err.exception.code,400)
    def test_missing_route(self):
        with self.assertRaises(HTTPError) as err:
            self.read("/missing")
        self.assertEqual(err.exception.code,404)
    def test_custom_zero_reach(self):
        d=self.read("/api/decisions?reason=address_lookup&reach=0&support_reach=0&investment=1000&monthly_cost=0")
        custom=next(o for o in d["options"] if o["option"]=="custom")
        self.assertEqual(custom["avoided_contacts"]["mean"],0)
        self.assertEqual(custom["value"]["mean"],-1000)
        self.assertEqual(custom["assumptions"]["reach"],0)
    def test_custom_invalid(self):
        for query in ("reach=1.1","success=nan","investment=-1","reach=0&reach=1","unexpected=1","success="):
            with self.assertRaises(HTTPError) as err:
                self.read("/api/decisions?reason=address_lookup&"+query)
            self.assertEqual(err.exception.code,422)
    def test_custom_preserves_baseline(self):
        a=self.read("/api/decisions?reason=payment")
        b=self.read("/api/decisions?reason=payment&success=0.5")
        self.assertEqual(a["options"],b["options"][:-1])
    def test_incident_api(self):
        r=self.read("/api/incident?fault=duplicate")
        self.assertEqual(r["status"],"blocked")
        self.assertFalse(r["analytics_released"])
        self.assertTrue(self.read("/api/incident?fault=healthy")["analytics_released"])
    def test_incident_invalid(self):
        with self.assertRaises(HTTPError) as err:
            self.read("/api/incident?fault=invalid")
        self.assertEqual(err.exception.code,400)
    def test_staffing_api(self):
        r=self.read("/api/staffing?contacts=0&agents=8,12&hourly_cost=20")
        self.assertEqual([o["agents"] for o in r["options"]],[8,12])
        self.assertEqual(r["options"][0]["metrics"]["staff_cost"]["mean"],1280)
        self.assertIsNone(r["options"][0]["metrics"]["service_level"])
    def test_staffing_invalid(self):
        for query in ("agents=0","contacts=-1","hourly_cost=nan","agents=8,8"):
            with self.assertRaises(HTTPError) as err:
                self.read("/api/staffing?"+query)
            self.assertEqual(err.exception.code,422)
    def test_joint_api(self):
        r=self.read("/api/joint?contacts=100&current_agents=10&alternative_agents=8&servicing_share=0&reach=0")
        self.assertEqual([o["option"] for o in r["options"]],["current","staffing_only","digital_only","combined"])
        self.assertEqual(r["options"][2]["metrics"]["contacts_diverted"]["mean"],0)
        self.assertEqual(r["intervention"]["reach"],0)
    def test_joint_invalid(self):
        for q in ("servicing_share=2","investment=1e300","profile=invalid","current_agents=0","reach=nan"):
            with self.assertRaises(HTTPError) as err:
                self.read("/api/joint?"+q)
            self.assertEqual(err.exception.code,422)
    def test_ledger_api(self):
        r=self.read("/api/ledger")
        t=r["totals"]
        self.assertEqual(t["net_billed_pence"]-t["collected_pence"],t["outstanding_pence"]-t["credit_balance_pence"])
        self.assertLessEqual(len(r["invoice_preview"]),30)
        self.assertGreater(t["successor_terms"],0)
    def test_staffing_peak(self):
        r=self.read("/api/staffing?contacts=100&profile=morning_peak")
        self.assertEqual(r["assumptions"]["profile"],"morning_peak")
    def post(self,path,payload,origin=None):
        headers={"Content-Type":"application/json"}
        if origin:
            headers["Origin"]=origin
        req=Request(self.base+path,data=json.dumps(payload).encode(),headers=headers,method="POST")
        with urlopen(req,timeout=30) as r:
            self.assertEqual(r.status,201)
            return json.load(r)
    def test_linked_api(self):
        a=self.read("/api/linked")
        b=self.read("/api/linked?product=home")
        c=self.read("/api/linked?product=motor")
        self.assertEqual(a["totals"]["cases"],1000)
        self.assertEqual(a["totals"]["cases"],b["totals"]["cases"]+c["totals"]["cases"])
        self.assertEqual(len(a["dataset_id"]),64)
    def test_policy_detail_api(self):
        p=self.read("/api/linked")["policy_preview"][0]["policy_id"]
        r=self.read("/api/policy-detail?policy_id="+p)
        self.assertEqual(r["policy"]["id"],p)
        self.assertTrue(r["service_cases"])
        self.assertTrue(r["version_markers"])
    def test_verification_record_and_readonly_preview(self):
        before=self.read("/api/history?kind=verification")["entries"]
        preview=self.read("/api/verification")
        self.assertEqual(before,self.read("/api/history?kind=verification")["entries"])
        saved=self.post("/api/verification",{"reason":"address_lookup"})
        self.assertEqual(saved["cohorts"],preview["cohorts"])
        self.assertEqual(self.read("/api/history?kind=verification")["entries"][0]["id"],saved["audit"]["id"])
    def test_incident_record_and_readonly_preview(self):
        before=self.read("/api/history?kind=integration")["entries"]
        self.read("/api/incident?fault=duplicate")
        self.assertEqual(before,self.read("/api/history?kind=integration")["entries"])
        saved=self.post("/api/incident",{"fault":"duplicate"})
        self.assertEqual(saved["status"],"blocked")
        self.assertEqual(self.read("/api/history?kind=integration")["entries"][0]["id"],saved["audit"]["id"])
    def test_post_origin_and_validation(self):
        for payload,origin,code in (({"fault":"healthy"},"https://example.com",403),({"fault":"unknown"},None,422)):
            with self.assertRaises(HTTPError) as err:
                self.post("/api/incident",payload,origin)
            self.assertEqual(err.exception.code,code)
    def test_new_query_errors(self):
        for path in ("/api/linked?product=travel","/api/verification?reason=unknown","/api/history?limit=0","/api/policy-detail?policy_id=unknown"):
            with self.assertRaises(HTTPError) as err:
                self.read(path)
            self.assertEqual(err.exception.code,422)
    def test_priorities_api(self):
        r=self.read("/api/priorities")
        d=self.read("/api/diagnosis")
        self.assertEqual(r["failed_cases"],d["failed_cases"])
        self.assertEqual(r["dataset_id"],self.read("/api/linked")["dataset_id"])
    def test_dossier_preview_record_and_deduplicate(self):
        before=self.read("/api/history?kind=decision")["entries"]
        r=self.read("/api/evidence?reason=address_lookup&option=assisted_digital")
        self.assertEqual(before,self.read("/api/history?kind=decision")["entries"])
        args={"reason":"address_lookup","option":"assisted_digital"}
        saved=self.post("/api/evidence",args)
        second=self.post("/api/evidence",args)
        self.assertEqual(r["evidence_id"],saved["evidence_id"])
        self.assertEqual(saved["audit"]["id"],second["audit"]["id"])
        self.assertTrue(second["audit"]["already_recorded"])
        self.assertEqual(self.read("/api/history?kind=decision")["entries"][0]["result"],r)
    def test_evidence_invalid(self):
        for q in ("reason=unknown&option=digital_repair","reason=address_lookup&option=no_change","reason=address_lookup"):
            with self.assertRaises(HTTPError) as err:
                self.read("/api/evidence?"+q)
            self.assertEqual(err.exception.code,422)
