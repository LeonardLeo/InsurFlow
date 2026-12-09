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
    def post(self,path,payload,origin=None,expected=201):
        headers={"Content-Type":"application/json"}
        if origin:
            headers["Origin"]=origin
        req=Request(self.base+path,data=json.dumps(payload).encode(),headers=headers,method="POST")
        with urlopen(req,timeout=30) as r:
            self.assertEqual(r.status,expected)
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
    def sample_investment(self):
        from test_investment_evidence import example_plan
        p=example_plan()
        r=self.post("/api/investment-evidence",{"plan":p},expected=200)
        saved=self.post("/api/investment-evidence",{"plan":p,"evidence_id":r["evidence_id"]})
        return p,r,saved["audit"]["id"]
    def test_investment_preview_and_record(self):
        from test_investment_evidence import example_plan
        p=example_plan()
        before=self.read("/api/history?kind=investment")["entries"]
        r=self.post("/api/investment-evidence",{"plan":p},expected=200)
        self.assertEqual(before,self.read("/api/history?kind=investment")["entries"])
        with self.assertRaises(HTTPError) as err:
            self.post("/api/investment-evidence",{"plan":p,"evidence_id":"invalid"})
        self.assertEqual(err.exception.code,422)
        saved=self.post("/api/investment-evidence",{"plan":p,"evidence_id":r["evidence_id"]})
        repeated=self.post("/api/investment-evidence",{"plan":p,"evidence_id":r["evidence_id"]})
        self.assertEqual(saved["audit"]["id"],repeated["audit"]["id"])
        self.assertTrue(repeated["audit"]["already_recorded"])
        self.assertEqual(self.read("/api/history?kind=investment")["entries"][0]["result"],r)
    def test_investment_matches_visible_comparison(self):
        j=self.read("/api/joint?contacts=100&reach=0.55&investment=12345&profile=morning_peak")
        plan={"reason":j["reason"],"strategy":"combined","demand":j["demand"],"intervention":j["intervention"],
              "current_agents":j["options"][0]["agents"],"alternative_agents":j["options"][1]["agents"],
              "servicing_share":j["servicing_share"],"annual_shifts":j["annual_shifts"],
              "gates":{"min_service_level":.8,"max_abandonment":.1,"max_annual_cost_change":0}}
        r=self.post("/api/investment-evidence",{"plan":plan},expected=200)
        self.assertEqual(r["simulation"],j)
    def test_supplied_pilot_preview_and_record(self):
        _,r,entry=self.sample_investment()
        from insurflow.investment_evidence import demo_csv
        csv=demo_csv(r["plan_id"],"small")
        body={"investment_id":entry,"csv":csv}
        before=self.read("/api/history?kind=supplied_pilot")["entries"]
        preview=self.post("/api/pilot-observations",body,expected=200)
        self.assertEqual(preview["status"],"insufficient_evidence")
        self.assertEqual(before,self.read("/api/history?kind=supplied_pilot")["entries"])
        saved=self.post("/api/pilot-observations",{**body,"evidence_id":preview["evidence_id"]})
        repeated=self.post("/api/pilot-observations",{**body,"evidence_id":preview["evidence_id"]})
        self.assertEqual(saved["audit"]["id"],repeated["audit"]["id"])
        self.assertTrue(repeated["audit"]["already_recorded"])
        self.assertNotIn("csv",self.read("/api/history?kind=supplied_pilot")["entries"][0]["result"])
    def test_supplied_pilot_rejects_wrong_plan_and_unrecorded(self):
        from insurflow.investment_evidence import demo_csv
        _,r,entry=self.sample_investment()
        for body in ({"investment_id":entry,"csv":demo_csv("a"*64,"small")},
                     {"investment_id":999999,"csv":demo_csv(r["plan_id"],"small")},
                     {"investment_id":entry,"csv":"name,email\nexample,test\n"}):
            with self.assertRaises(HTTPError) as err:
                self.post("/api/pilot-observations",body,expected=200)
            self.assertEqual(err.exception.code,422)
    def test_benchmark_template(self):
        _,r,entry=self.sample_investment()
        with urlopen(self.base+"/api/pilot-template?investment_id="+str(entry)+"&scenario=harm",timeout=30) as response:
            self.assertEqual(response.headers.get_content_type(),"text/csv")
            csv=response.read().decode()
        result=self.post("/api/pilot-observations",{"investment_id":entry,"csv":csv},expected=200)
        self.assertEqual(result["status"],"customer_outcomes_review")
        self.assertEqual(result["observation_count"],4000)
        self.assertEqual(result["plan_id"],r["plan_id"])
    def test_snapshot_provenance_api(self):
        from insurflow.snapshot import manifest_for
        d=self.read("/api/integration")
        self.assertEqual(d["snapshot"]["snapshot_id"],manifest_for(generate_book(1000))["snapshot_id"])
        self.assertEqual(d["snapshot"]["status"],"verified")
        for fault in ("changed_content","changed_revision"):
            r=self.read("/api/incident?fault="+fault)
            self.assertEqual(r["status"],"blocked")
            self.assertFalse(r["analytics_released"])
    def test_monitoring_api(self):
        from insurflow.linked import generate_linked
        from insurflow.monitoring import monitor
        book=generate_book(1000)
        expected=monitor(book,generate_linked(book,1000),14,"home","support")
        report=self.read("/api/monitoring?days=14&product=home&cohort=support")
        self.assertEqual(report.pop("dataset_id"),self.read("/api/linked")["dataset_id"])
        self.assertEqual(report,expected)
    def test_invalid_monitoring_query(self):
        for query in ("days=7","cohort=unknown","days=14&days=28","end=not-a-date","extra=1"):
            with self.assertRaises(HTTPError) as err:
                self.read("/api/monitoring?"+query)
            self.assertEqual(err.exception.code,422)
    def test_snapshot_adapter_startup(self):
        from insurflow.snapshot import MemorySource
        from insurflow.ingestion import IngestionError
        book=generate_book(100)
        source=MemorySource(book)
        class Faulty:
            def get(self,path):
                data=source.get(path)
                if path.startswith("/v1/customers?"):
                    data["snapshot_id"]="0"*64
                return data
        with self.assertRaises(IngestionError):
            make_server(customers=100,port=0,source=Faulty())
        with make_server(customers=100,port=0,source=source) as server:
            self.assertGreater(server.server_port,0)
    def test_executive_brief_api(self):
        from insurflow.investment_evidence import demo_csv
        _,r,entry=self.sample_investment()
        body={"investment_id":entry,"csv":demo_csv(r["plan_id"],"small")}
        preview=self.post("/api/pilot-observations",body,expected=200)
        saved=self.post("/api/pilot-observations",{**body,"evidence_id":preview["evidence_id"]})
        with urlopen(self.base+"/api/executive-report?investment_id="+str(entry)+"&pilot_id="+str(saved["audit"]["id"]),timeout=30) as response:
            self.assertEqual(response.headers.get_content_type(),"text/html")
            html=response.read().decode()
            self.assertIn(r["plan_id"],html)
            self.assertIn(preview["evidence_id"],html)
        with self.assertRaises(HTTPError) as err:
            self.read("/api/executive-report?investment_id=999999")
        self.assertEqual(err.exception.code,422)
    def test_contract_projection_api(self):
        d=self.read("/api/contracts")
        t=d["totals"]
        self.assertEqual(t["base_earned_pence"]+t["net_adjustment_pence"],t["amended_earned_pence"])
        r=self.read("/api/contracts?policy_id="+d["preview"][0]["policy_id"])
        date=r["versions"][0]["effective_from"]
        on=self.read("/api/contracts?policy_id="+r["policy_id"]+"&date="+date)
        self.assertEqual(on["state_on_date"],r["versions"][0]["state"])
    def test_contract_hypothetical_no_source_mutation(self):
        d=self.read("/api/contracts")
        p=d["preview"][0]["policy_id"]
        original=self.read("/api/contracts?policy_id="+p)
        body={"policy_id":p,"amendments":[{"id":"test","date":original["policy"]["start"],"changes":{"annual_premium_pence":0}}]}
        r=self.post("/api/contract-preview",body,expected=200)
        self.assertEqual(r["amended_earned_pence"],0)
        self.assertEqual(r["net_adjustment_pence"],-r["base_earned_pence"])
        self.assertEqual(original,self.read("/api/contracts?policy_id="+p))
    def test_contract_invalid(self):
        for path in ("/api/contracts?policy_id=unknown","/api/contracts?date=2024-01-01"):
            with self.assertRaises(HTTPError) as err:self.read(path)
            self.assertEqual(err.exception.code,422)
        with self.assertRaises(HTTPError) as err:
            self.post("/api/contract-preview",{"policy_id":"unknown","amendments":[]},expected=200)
        self.assertEqual(err.exception.code,422)
    def test_stress_search_api(self):
        from test_investment_evidence import example_plan
        p=example_plan();p["demand"]["contacts"]=20
        r=self.post("/api/stress-search",{"plan":p,"agents":[8,10],"stress":.2},expected=200)
        self.assertEqual(len(r["candidates"]),4)
        self.assertEqual(r["dataset_id"],self.read("/api/linked")["dataset_id"])
        from insurflow.evidence import fingerprint
        self.assertEqual(r["search_id"],fingerprint({k:v for k,v in r.items() if k!="search_id"}))
        self.assertTrue(all(len(c["scenarios"])==4 for c in r["candidates"]))
        with self.assertRaises(HTTPError) as err:
            self.post("/api/stress-search",{"plan":p,"agents":[8,8],"stress":.2},expected=200)
        self.assertEqual(err.exception.code,422)
    def test_rebilling_api_reconciles_contract(self):
        d=self.read("/api/rebilling")
        p=d["preview"][0]["policy_id"]
        r=self.read("/api/rebilling?policy_id="+p)
        contract=self.read("/api/contracts?policy_id="+p)
        self.assertEqual(r["revised_obligation_pence"],contract["amended_earned_pence"])
        self.assertEqual(sum(x["amount_pence"] for x in r["schedule"]),r["revised_obligation_pence"])
        self.assertEqual(d["totals"]["net_adjustment_pence"],self.read("/api/contracts")["totals"]["net_adjustment_pence"])
        with self.assertRaises(HTTPError) as err:self.read("/api/rebilling?policy_id=unknown")
        self.assertEqual(err.exception.code,422)
    def test_hypothetical_rebilling_does_not_change_source(self):
        p=self.read("/api/rebilling")["preview"][0]["policy_id"]
        original=self.read("/api/rebilling?policy_id="+p)
        contract=self.read("/api/contracts?policy_id="+p)
        body={"policy_id":p,"amendments":[{"id":"test","date":contract["policy"]["start"],"changes":{"annual_premium_pence":0}}]}
        r=self.post("/api/contract-preview",body,expected=200)["rebilling"]
        self.assertEqual(r["revised_obligation_pence"],0)
        self.assertEqual(r["recorded_receipts_pence"],original["recorded_receipts_pence"])
        self.assertEqual(r["excess_recorded_receipts_pence"],r["recorded_receipts_pence"])
        self.assertEqual(self.read("/api/rebilling?policy_id="+p),original)
    def test_workforce_api_and_fingerprint(self):
        from test_workforce import fixture
        from insurflow.evidence import fingerprint
        f=fixture()
        f["demand"]["contacts"]=60
        r=self.post("/api/workforce",f,expected=200)
        self.assertEqual(r["runs"],20)
        self.assertEqual(r["report_id"],fingerprint({k:v for k,v in r.items() if k!="report_id"}))
        self.assertEqual(r["options"]["proposal"]["overall"]["offered"]["mean"],60)
        with self.assertRaises(HTTPError) as err:
            self.post("/api/workforce",{**f,"proposal":[]},expected=200)
        self.assertEqual(err.exception.code,422)
    def test_connected_workforce_api(self):
        from insurflow.evidence import fingerprint
        x=self.read("/api/connected-workforce-template")
        x["demand"]["contacts"]=100
        r=self.post("/api/connected-workforce",x,expected=200)
        self.assertEqual(len(r["options"]),4)
        self.assertEqual(r["dataset_id"],self.read("/api/linked")["dataset_id"])
        self.assertEqual(r["report_id"],fingerprint({k:v for k,v in r.items() if k!="report_id"}))
    def test_guided_investigation_record_and_resume(self):
        from insurflow.investigation import template
        from insurflow.evidence import fingerprint
        d=self.read("/api/investigation")
        x=d["inputs"];x["demand"]["contacts"]=40
        request={"inputs":x,"strategy":"combined","stress":.2}
        preview=self.post("/api/investigation-plan",request,expected=200)
        self.assertEqual(preview["evidence_id"],fingerprint({k:v for k,v in preview.items() if k!="evidence_id"}))
        with self.assertRaises(HTTPError) as err:
            self.post("/api/investigation-plan",{**request,"evidence_id":"0"*64},expected=201)
        self.assertEqual(err.exception.code,422)
        saved=self.post("/api/investigation-plan",{**request,"evidence_id":preview["evidence_id"]},expected=201)
        i=saved["audit"]["id"]
        self.assertEqual(self.read("/api/investigation?id="+str(i))["plan"],preview)
        payload={"investigation_id":i,"csv":template(preview,"harm")}
        pilot=self.post("/api/investigation-pilot",payload,expected=200)
        self.assertEqual(pilot["decision_status"],"review_required")
        self.post("/api/investigation-pilot",{**payload,"evidence_id":pilot["evidence_id"]},expected=201)
        resumed=self.read("/api/investigation?id="+str(i))
        self.assertEqual(resumed["pilots"][0]["result"],pilot)
        self.assertIn(i,[r["id"] for r in self.read("/api/investigation")["history"]])
    def test_guided_decision_brief_and_search(self):
        from insurflow.evidence import fingerprint
        x=self.read("/api/investigation")["inputs"]
        x["demand"]["contacts"]=40
        x["gates"]["max_annual_cost_change"]=-100000000
        r=self.post("/api/roster-search",{"inputs":x,"strategy":"combined","stress":.2,"budget":2},expected=200)
        self.assertEqual(r["status"],"no_feasible_candidate")
        self.assertEqual(r["search_id"],fingerprint({k:v for k,v in r.items() if k!="search_id"}))
        req={"inputs":x,"strategy":"combined","stress":.2}
        plan=self.post("/api/investigation-plan",req,expected=200)
        saved=self.post("/api/investigation-plan",{**req,"evidence_id":plan["evidence_id"]},expected=201)
        brief=self.read("/api/investigation-brief?format=json&id="+str(saved["audit"]["id"]))
        self.assertEqual(brief["plan"],plan)
        self.assertEqual(brief["bundle_id"],fingerprint({k:v for k,v in brief.items() if k!="bundle_id"}))
        self.assertEqual(brief["status"],"review_pending")
    def test_demo_loopback_host_and_strict_http_body(self):
        from http.client import HTTPConnection
        port=self.server.server_port
        def raw(method,path,body,headers):
            c=HTTPConnection("127.0.0.1",port,timeout=10)
            try:
                c.putrequest(method,path,skip_host=True)
                for k,v in headers:c.putheader(k,v)
                c.endheaders(body)
                r=c.getresponse();r.read();return r.status
            finally:c.close()
        host=("Host","127.0.0.1:"+str(port))
        ct=("Content-Type","application/json")
        self.assertEqual(raw("GET","/api/overview",None,[("Host","untrusted.example")]),403)
        self.assertEqual(raw("GET","/api/overview",None,[host,host]),403)
        body=b'{"fault":"healthy","fault":"duplicate"}'
        headers=[host,ct,("Content-Length",str(len(body)))]
        self.assertEqual(raw("POST","/api/incident",body,headers),422)
        self.assertEqual(raw("POST","/api/incident",body,headers+[headers[-1]]),422)
        self.assertEqual(raw("POST","/api/incident",body,headers+[("Transfer-Encoding","chunked")]),422)
        self.assertEqual(raw("POST","/api/incident",body,headers+[("Origin",self.base),("Origin",self.base)]),403)
    def test_recorded_sensitivity_read_only(self):
        from insurflow.connected_workforce import example_inputs
        from insurflow.evidence import fingerprint
        x=example_inputs();x["demand"]["contacts"]=45
        q={"inputs":x,"strategy":"combined","stress":.2}
        p=self.post("/api/investigation-plan",q,expected=200)
        r=self.post("/api/investigation-plan",{**q,"evidence_id":p["evidence_id"]},expected=201)
        i=r["audit"]["id"]
        before=self.read("/api/investigation?id="+str(i))
        s=self.post("/api/plan-sensitivity",{"investigation_id":i,"scenario":"base"},expected=200)
        self.assertEqual(s["investment_evidence_id"],p["evidence_id"])
        self.assertEqual(s["report_id"],fingerprint({k:v for k,v in s.items() if k!="report_id"}))
        self.assertEqual(self.read("/api/investigation?id="+str(i)),before)
    def test_record_sensitivity_deduplicates_and_preserves_plan(self):
        from insurflow.connected_workforce import example_inputs
        x=example_inputs();x["demand"]["contacts"]=33
        q={"inputs":x,"strategy":"combined","stress":.2}
        p=self.post("/api/investigation-plan",q,expected=200)
        saved=self.post("/api/investigation-plan",{**q,"evidence_id":p["evidence_id"]},expected=201)
        i=saved["audit"]["id"];req={"investigation_id":i,"scenario":"base"}
        s=self.post("/api/plan-sensitivity",req,expected=200)
        with self.assertRaises(HTTPError) as err:
            self.post("/api/plan-sensitivity",{**req,"evidence_id":"0"*64},expected=201)
        self.assertEqual(err.exception.code,422)
        a=self.post("/api/plan-sensitivity",{**req,"evidence_id":s["report_id"]},expected=201)
        b=self.post("/api/plan-sensitivity",{**req,"evidence_id":s["report_id"]},expected=201)
        self.assertEqual(a["audit"]["id"],b["audit"]["id"])
        bundle=self.read("/api/investigation-brief?format=json&id="+str(i))
        self.assertEqual(bundle["plan"],p)
        self.assertEqual(len(bundle["sensitivities"]),1)
        self.assertEqual(bundle["sensitivities"][0]["result"],s)
