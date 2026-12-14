"""Local synthetic management workspace."""
import argparse
import json
import math
import sqlite3
from http.cookies import SimpleCookie, CookieError
from dataclasses import replace
from functools import lru_cache
from http.server import BaseHTTPRequestHandler
from .http_runtime import BoundedHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
from .lifecycle import generate_book
from .business import analyse_book
from .diagnosis import diagnose, REASONS
from .model import Event
from dataclasses import fields
from .discovery import discover
from .options import compare_options, illustrative_options
from .snapshot import MemorySource, HttpSource, import_snapshot
from .monitoring import monitor
from .executive import render_brief
from .amendments import portfolio_projection, state_on, version_contract, baseline
from .optimisation import search
from .rebilling import portfolio_rebilling, reprice
from .temporal_billing import example as temporal_example, replay as temporal_replay
from .revisions import Registry
from .incidents import investigate, FAULTS
from .staffing import Demand, compare_staffing
from .workforce import compare as compare_workforce
from .connected_workforce import experiment as connected_workforce, example_inputs
from .investigation import build as build_investigation, assess as assess_investigation, template as investigation_template
from .decision_record import review as review_investigation, bundle as decision_bundle, html_brief
from .decision_register import project as decision_register
from .plan_sensitivity import assess_sensitivity
from .roster_search import search as roster_search
from .computation import CalculationCache,CalculationBusy
from .isolated_calculations import IsolatedCalculations,CalculationDeadline,CalculationUnavailable
from .http_input import read_object,content_length,request_target,json_content_type
from .portfolio import joint_experiment
from .scenario import Intervention
from .ledger import summary as ledger_report
from .market_population import PROFILE, MAX_CUSTOMERS, generate_population, generate_servicing, population_summary
from .market_history import report as market_history_report
from .market_risk import report as market_risk_report
from .market_projections import MarketProjectionDesk
from .linked import generate_linked, service_summary, policy_detail
from .verification import simulate_pilot
from .audit import AuditStore, dataset_identity
from .security import Access, permits
from .sealed_audit import SealedAudit, AuditIntegrityError
from .evidence import fingerprint
from .evidence import priorities, build_dossier, OPTIONS
from .investment_evidence import build_investment_evidence, assess_supplied_pilot, demo_csv

ASSETS = Path(__file__).with_name("web")

def make_server(customers=1000, seed=42, port=8090, audit_db=":memory:", source=None, access=None, calculation_cache=True, *, connection_limit=24, idle_timeout=5, connection_deadline=120, isolated_calculations=False, calculation_workers=2, calculation_deadline=90, population_profile="legacy"):
    if type(customers) is not int or not 100 <= customers <= MAX_CUSTOMERS:
        raise ValueError("customers must be 100..75000")
    if population_profile not in ("legacy", PROFILE):
        raise ValueError("Unknown population profile")
    if population_profile == PROFILE and source is not None:
        raise ValueError("Market population profile requires generated source")
    market = population_profile == PROFILE
    adapter=source if source is not None else MemorySource(generate_population(customers,seed) if market else generate_book(customers,seed))
    imported,manifest,snapshot=import_snapshot(adapter.get)
    book=imported
    records=generate_servicing(imported,customers,seed) if market else generate_linked(imported,customers,seed)
    dataset_id=dataset_identity(imported,records)
    linked=service_summary(imported,records)
    overview=analyse_book(imported)
    if market:
        overview["population"]=population_summary(imported,records)
    projection_desk=MarketProjectionDesk(imported,calculation_cache) if market else None
    if not market:
        contracts=portfolio_projection(imported)
        billing=portfolio_rebilling(imported)
        billing_index={r["policy_id"]:r for r in billing["reports"]}
    registry_revision=getattr(adapter,"registry_revision",None)
    if registry_revision is not None and registry_revision!=snapshot["snapshot_id"]:
        raise ValueError("Pinned registry revision does not match imported source")
    package_id=getattr(adapter,"package_id",None)
    source_adapter={"kind":"registry" if registry_revision is not None else "portable_file" if package_id is not None else "local_http" if isinstance(adapter,HttpSource) else "memory" if isinstance(adapter,MemorySource) else "custom_synthetic","package_id":package_id}
    # Immutable source: calculate this projection once rather than on every read.
    if not market:
        ledger=ledger_report(imported)
        contract_index={r['policy_id']:r for r in contracts['reports']}
    policy_index={p['id']:p for p in imported['policies']}
    diagnosis=diagnose(records)
    diagnosis['journeys']=discover(Event(**{f.name:r[f.name] for f in fields(Event)}) for r in records)
    @lru_cache(maxsize=4)
    def decisions(reason, custom=()):
        options=illustrative_options()
        options.pop("no_change")
        if custom:
            options["custom"] = replace(options["digital_repair"], **dict(custom))
        return compare_options(records,reason,options,runs=30,seed=seed)
    @lru_cache(maxsize=4)
    def verification(reason):
        return simulate_pilot(imported,records,reason,seed)
    priority_report=priorities(imported,records)
    @lru_cache(maxsize=32)
    def monitoring(days,product,cohort,end):
        return monitor(imported,records,days,product,cohort,end)
    @lru_cache(maxsize=12)
    def evidence(reason,option):
        return build_dossier(imported,records,reason,option,runs=30,seed=seed)
    calculations=CalculationCache(enabled=calculation_cache,waiter_limit=4 if isolated_calculations else 12)
    if type(isolated_calculations) is not bool:raise ValueError("Invalid calculation execution mode")
    executor=IsolatedCalculations(calculation_workers,calculation_deadline) if isolated_calculations else None
    def execute(operation,inputs,local):
        if executor is None:return local()
        # Pure workforce calculation requires neither source book nor servicing records.
        return executor.run(operation,{} if operation=="workforce" else book,[] if operation=="workforce" else records,seed,inputs)
    audit=SealedAudit(audit_db,access.audit_key) if access else AuditStore(audit_db)
    class Handler(BaseHTTPRequestHandler):
        def allowed_hosts(self):
            return {"127.0.0.1:"+str(self.server.server_port),"localhost:"+str(self.server.server_port)}
        def token(self):
            try:
                cookie=SimpleCookie(self.headers.get("Cookie",""))
                return cookie["insurflow_session"].value if "insurflow_session" in cookie else None
            except CookieError:
                return None
        def identity(self):
            return access.identify(self.token()) if access else {"username":"local-demo","role":"analyst"}
        def json_response(self,status,payload,headers=()):
            return self.send_payload(status,json.dumps(payload,allow_nan=False).encode(),"application/json",headers)
        def authorise(self,action):
            identity=self.identity()
            if not identity:
                self.json_response(401,{"error":"Sign in required"})
                return None
            if not permits(identity["role"],action):
                self.json_response(403,{"error":"Role does not permit this action"})
                return None
            return identity
        def record(self,kind,result,identity):
            if access:
                return audit.record(dataset_id,kind,result,actor=identity["username"],role=identity["role"])
            return audit.record(dataset_id,kind,result)
        def do_POST(self):
            try:
                u=request_target(self.path)
            except ValueError:
                return self.json_response(400,{"error":"Invalid request target"})
            try:
                if u.query or u.path not in ("/api/incident","/api/verification","/api/evidence","/api/investment-evidence","/api/pilot-observations","/api/stress-search","/api/contract-preview","/api/login","/api/logout","/api/review","/api/workforce","/api/connected-workforce","/api/investigation-plan","/api/investigation-pilot","/api/investigation-review","/api/roster-search","/api/plan-sensitivity"):
                    return self.send_payload(404,b'{"error":"Not found"}',"application/json")
                # Local, same-origin JSON only; reject browser cross-origin writes.
                if self.headers.get_all("Host",[]) not in ([host] for host in self.allowed_hosts()):
                    return self.json_response(403,{"error":"Host rejected"})
                origin=self.headers.get("Origin")
                expected_origin="http://"+self.headers.get("Host")
                if len(self.headers.get_all("Origin",[]))>1 or ((access or origin is not None) and origin!=expected_origin):
                    return self.send_payload(403,b'{"error":"Origin rejected"}',"application/json")
                json_content_type(self.headers)
                size=content_length(self.headers,1000000 if u.path in ("/api/pilot-observations","/api/investigation-pilot") else 8192)
                raw=self.rfile.read(size)
                if len(raw)!=size:raise ValueError("Incomplete request body")
                q=read_object(raw)
                if u.path=="/api/login":
                    if not access or set(q)!={"username","password"}:
                        raise ValueError("Invalid login request")
                    token=access.login(q["username"],q["password"])
                    if token is None:
                        return self.json_response(401,{"error":"Invalid credentials or temporarily rate limited"})
                    access.logout(self.token())
                    return self.json_response(200,{"identity":access.identify(token)},(("Set-Cookie","insurflow_session="+token+"; Path=/; HttpOnly; SameSite=Strict; Max-Age="+str(access.ttl)),))
                if u.path=="/api/logout":
                    if q:
                        raise ValueError("Logout expects an empty object")
                    if access:
                        access.logout(self.token())
                    return self.json_response(200,{"status":"signed_out"},(("Set-Cookie","insurflow_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"),))
                action="review" if u.path in ("/api/review","/api/investigation-review") else "model" if u.path in ("/api/stress-search","/api/contract-preview","/api/workforce","/api/connected-workforce","/api/roster-search") or (u.path in ("/api/investment-evidence","/api/pilot-observations","/api/investigation-plan","/api/investigation-pilot","/api/plan-sensitivity") and "evidence_id" not in q) else "record"
                identity=self.authorise(action)
                if identity is None:
                    return
                if u.path=="/api/review":
                    if not access or set(q)!={"investment_id","pilot_id","verdict","note"} or q["verdict"] not in ("needs_work","candidate_for_further_review") or not isinstance(q["note"],str) or not 1<=len(q["note"].strip())<=500:
                        raise ValueError("Invalid review")
                    investment=audit.get(dataset_id,"investment",q["investment_id"])
                    if audit.author(dataset_id,"investment",q["investment_id"])==identity["username"]:
                        raise ValueError("Review requires a different author from the investment")
                    pilot=audit.get(dataset_id,"supplied_pilot",q["pilot_id"]) if q["pilot_id"] is not None else None
                    if pilot and (pilot["plan_id"]!=investment["plan_id"] or pilot["investment_evidence_id"]!=investment["evidence_id"]):
                        raise ValueError("Pilot belongs to a different investment")
                    if q["verdict"]=="candidate_for_further_review" and (not pilot or pilot["decision_status"]!="candidate_for_further_review"):
                        raise ValueError("Unmet planning or supplied-pilot gates cannot be cleared by a reviewer")
                    result={"schema":"insurflow-review-v1","status":q["verdict"],"reason":investment["reason"],"option":investment["option"],
                            "investment_id":q["investment_id"],"pilot_id":q["pilot_id"],"plan_id":investment["plan_id"],
                            "investment_evidence_id":investment["evidence_id"],"pilot_evidence_id":pilot["evidence_id"] if pilot else None,
                            "reviewer":identity["username"],"note":q["note"].strip(),
                            "limitations":["Local synthetic research review only. No deployment authorised."]}
                    result["evidence_id"]=fingerprint(result)
                    entry=self.record("review",result,identity)
                    return self.json_response(201,{**result,"audit":entry})
                if u.path=="/api/plan-sensitivity":
                    if set(q) not in ({"investigation_id","scenario"},{"investigation_id","scenario","evidence_id"}) or type(q["investigation_id"]) is not int or q["investigation_id"]<1:
                        raise ValueError("Invalid recorded plan sensitivity request")
                    plan=audit.get(dataset_id,"investigation",q["investigation_id"])
                    result=calculations.calculate("plan-sensitivity",{"evidence_id":plan["evidence_id"],"scenario":q["scenario"]},lambda x:execute("plan-sensitivity",{"plan":plan,"scenario":x["scenario"]},lambda:assess_sensitivity(book,records,plan,x["scenario"])))
                    identity=self.authorise(action)
                    if identity is None:return
                    if "evidence_id" not in q:return self.json_response(200,result)
                    if result["report_id"]!=q["evidence_id"]:raise ValueError("Sensitivity changed; preview again before recording")
                    return self.json_response(201,{**result,"audit":self.record("investigation_sensitivity",result,identity)})
                if u.path=="/api/roster-search":
                    if set(q)!={"inputs","strategy","stress","budget"}:
                        raise ValueError("Invalid roster search request")
                    result=calculations.calculate("roster-search",q,lambda x:execute("roster-search",x,lambda:roster_search(book,records,**x,seed=seed,runs=10)))
                    if self.authorise("model") is None:return
                    return self.json_response(200,result)
                if u.path=="/api/investigation-review":
                    if not access or set(q)!={"investigation_id","pilot_id","verdict","note","expected_bundle_id"} or type(q["investigation_id"]) is not int or q["investigation_id"]<1:
                        raise ValueError("Authenticated reviewer required")
                    with audit.lock:
                        plan=audit.get(dataset_id,"investigation",q["investigation_id"])
                        pilots=audit.history(dataset_id,"investigation_pilot",limit=100,parent=plan["evidence_id"])
                        sensitivities=audit.history(dataset_id,"investigation_sensitivity",limit=100,parent=plan["evidence_id"])
                        reviews=audit.history(dataset_id,"investigation_review",limit=100,parent=plan["evidence_id"])
                        author=audit.author(dataset_id,"investigation",q["investigation_id"])
                        current=decision_bundle(plan,q["investigation_id"],pilots,reviews,author,sensitivities)
                        if current["bundle_id"]!=q["expected_bundle_id"]:raise ValueError("Decision evidence changed; reopen the investigation before reviewing")
                        result=review_investigation(plan,q["investigation_id"],pilots,q["pilot_id"],q["verdict"],q["note"],identity["username"],author,sensitivities,current["bundle_id"])
                        entry=self.record("investigation_review",result,identity)
                    return self.json_response(201,{**result,"audit":entry})
                if u.path in ("/api/investigation-plan","/api/investigation-pilot"):
                    required={"inputs","strategy","stress"} if u.path=="/api/investigation-plan" else {"investigation_id","csv"}
                    optional={"evidence_id","numerical_profile"} if u.path=="/api/investigation-plan" else {"evidence_id"}
                    if not required<=set(q) or set(q)-required-optional:
                        raise ValueError("Invalid investigation request")
                    if u.path=="/api/investigation-plan":
                        kind="investigation"
                        request={k:q[k] for k in ("inputs","strategy","stress")}
                        if "numerical_profile" in q:request["numerical_profile"]=q["numerical_profile"]
                        result=calculations.calculate("investigation",request,lambda x:execute("investigation",x,lambda:build_investigation(book,records,**x,runs=20,seed=seed)))
                    else:
                        kind="investigation_pilot"
                        plan=audit.get(dataset_id,"investigation",q["investigation_id"])
                        result=assess_investigation(plan,q["csv"])
                    identity=self.authorise(action)
                    if identity is None:return
                    if "evidence_id" not in q:
                        return self.json_response(200,result)
                    if result["evidence_id"]!=q["evidence_id"]:
                        raise ValueError("Evidence changed; preview again before recording")
                    return self.json_response(201,{**result,"audit":self.record(kind,result,identity)})
                if u.path=="/api/connected-workforce":
                    if set(q)!=set(example_inputs()):
                        raise ValueError("Invalid connected workforce request")
                    result=execute("connected-workforce",q,lambda:connected_workforce(book,records,**q,runs=20,seed=seed))
                    if self.authorise("model") is None:return
                    return self.json_response(200,result)
                if u.path=="/api/workforce":
                    if set(q)!={"demand","baseline","proposal","gates"}:
                        raise ValueError("Invalid workforce request")
                    result=execute("workforce",q,lambda:compare_workforce(**q,runs=20,seed=seed))
                    if self.authorise("model") is None:return
                    return self.json_response(200,result)
                if u.path=="/api/stress-search":
                    if set(q)!={"plan","agents","stress"}:
                        raise ValueError("Invalid search request")
                    result=execute("stress-search",{**q,"dataset_id":dataset_id},lambda:search(records,q["plan"],q["agents"],runs=20,seed=seed,stress=q["stress"],dataset_id=dataset_id))
                    if self.authorise("model") is None:return
                    return self.send_payload(200,json.dumps(result,allow_nan=False).encode(),"application/json")
                if u.path=="/api/contract-preview":
                    if set(q)!={"policy_id","amendments"} or not isinstance(q["amendments"],list) or len(q["amendments"])>12:
                        raise ValueError("Invalid contract preview")
                    p=policy_index.get(q["policy_id"])
                    if not p:
                        raise ValueError("Unknown policy")
                    result=version_contract(p,baseline(p),q["amendments"])
                    result["rebilling"]=reprice(p,result,[v for v in imported["payments"] if v["policy_id"]==p["id"]])
                    return self.send_payload(200,json.dumps(result,allow_nan=False).encode(),"application/json")
                if u.path in ("/api/investment-evidence","/api/pilot-observations"):
                    required={"plan"} if u.path=="/api/investment-evidence" else {"investment_id","csv"}
                    if set(q) not in (required,required|{"evidence_id"}):
                        raise ValueError("Invalid evidence request")
                    if u.path=="/api/investment-evidence":
                        kind="investment"
                        result=build_investment_evidence(imported,records,q["plan"],seed,runs=30)
                    else:
                        kind="supplied_pilot"
                        investment=audit.get(dataset_id,"investment",q["investment_id"])
                        result=assess_supplied_pilot(investment,q["csv"])
                    if "evidence_id" not in q:
                        return self.send_payload(200,json.dumps(result,allow_nan=False).encode(),"application/json")
                    if result["evidence_id"]!=q["evidence_id"]:
                        raise ValueError("Evidence changed; preview again before recording")
                    entry=self.record(kind,result,identity)
                    return self.send_payload(201,json.dumps({**result,"audit":entry},allow_nan=False).encode(),"application/json")
                if u.path=="/api/incident":
                    if set(q)!={"fault"} or q["fault"] not in FAULTS:
                        raise ValueError("Invalid incident scenario")
                    kind="integration"
                    result=investigate(book,q["fault"])
                elif u.path=="/api/evidence":
                    if set(q)!={"reason","option"} or q["reason"] not in REASONS[:-1] or q["option"] not in OPTIONS:
                        raise ValueError("Invalid evidence selection")
                    kind="decision"
                    result=evidence(q["reason"],q["option"])
                else:
                    if set(q)!={"reason"} or q["reason"] not in REASONS[:-1]:
                        raise ValueError("Invalid verification reason")
                    kind="verification"
                    result=verification(q["reason"])
                entry=self.record(kind,result,identity)
                self.send_payload(201,json.dumps({**result,"audit":entry},allow_nan=False).encode(),"application/json")
            except CalculationDeadline as exc:
                self.json_response(504,{"error":str(exc)})
            except CalculationUnavailable as exc:
                self.json_response(503,{"error":str(exc)},(("Retry-After","2"),))
            except CalculationBusy as exc:
                self.json_response(503,{"error":str(exc)},(("Retry-After","2"),))
            except (ValueError,TypeError,KeyError,OverflowError,RecursionError) as exc:
                self.send_payload(422,json.dumps({"error":str(exc)}).encode(),"application/json")
            except AuditIntegrityError:
                self.json_response(503,{"error":"Evidence history integrity failure; recording blocked"})
            except sqlite3.Error:
                self.send_payload(503,b'{"error":"Investigation could not be recorded"}',"application/json")

        def send_payload(self,status,payload,content_type,headers=()):
            self.send_response(status)
            self.send_header("Content-Type",content_type)
            self.send_header("Content-Length",str(len(payload)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header("Referrer-Policy","no-referrer")
            for name,value in headers:
                self.send_header(name,value)
            self.end_headers()
            self.wfile.write(payload)
        def do_GET(self):
            try:
                self.get_report()
            except AuditIntegrityError:
                self.json_response(503,{"error":"Evidence history integrity failure; access blocked"})
            except sqlite3.Error:
                self.json_response(503,{"error":"Evidence store unavailable"})
        def get_report(self):
            try:u=request_target(self.path)
            except ValueError:return self.json_response(400,{"error":"Invalid request target"})
            if self.headers.get_all("Host",[]) not in ([host] for host in self.allowed_hosts()):
                return self.json_response(403,{"error":"Host rejected"})
            if u.path=="/api/session":
                return self.json_response(200,{"secure":bool(access),"identity":self.identity()})
            if access and u.path=="/" and not self.identity():
                return self.send_payload(200,(ASSETS/"login.html").read_bytes(),"text/html; charset=utf-8")
            if u.path.startswith("/api/") and self.authorise("read") is None:
                return
            # Default illustrative reports remain readable, custom GET modelling requires permission.
            model_get=(u.path in ("/api/evidence","/api/incident") or
                       (u.path in ("/api/staffing","/api/joint") and bool(u.query)) or
                       (u.path=="/api/decisions" and bool(set(parse_qs(u.query,keep_blank_values=True))-{"reason"})))
            if model_get and self.authorise("model") is None:return
            if u.path=="/api/audit-checkpoint":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if not access or set(q)!={"entries","head_mac"} or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Choose a trusted sealed checkpoint")
                    return self.json_response(200,audit.verify_checkpoint(int(q["entries"][0]),q["head_mac"][0]))
                except (ValueError,OverflowError) as exc:
                    return self.json_response(422,{"error":str(exc)})
            if u.path=="/api/audit-integrity":
                return self.json_response(200,audit.verify() if access else {"status":"unsealed_demo","limitations":["Demo history is not attributable or sealed."]})
            assets={"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8"),"/style.css":("style.css","text/css; charset=utf-8"),"/enterprise.css":("enterprise.css","text/css; charset=utf-8"),"/evidence.js":("evidence.js","text/javascript; charset=utf-8"),"/investment-evidence.js":("investment-evidence.js","text/javascript; charset=utf-8"),"/monitoring.js":("monitoring.js","text/javascript; charset=utf-8"),"/contract-search.js":("contract-search.js","text/javascript; charset=utf-8"),"/access.js":("access.js","text/javascript; charset=utf-8"),"/rebilling.js":("rebilling.js","text/javascript; charset=utf-8"),"/workforce.js":("workforce.js","text/javascript; charset=utf-8"),"/connected-workforce.js":("connected-workforce.js","text/javascript; charset=utf-8"),"/investigation.js":("investigation.js","text/javascript; charset=utf-8"),"/login.js":("login.js","text/javascript; charset=utf-8")}
            if u.path in assets:
                filename,kind=assets[u.path]
                self.send_payload(200,(ASSETS/filename).read_bytes(),kind)
                return
            status=200
            if u.path=="/api/overview":
                payload=overview
            elif u.path=="/api/market-history":
                if not market or u.query:
                    status,payload=422,{"error":"Select a generated market population without query parameters"}
                else:
                    try:
                        payload=calculations.calculate("market-history",{},lambda _:market_history_report(imported,seed=seed))
                    except CalculationBusy as exc:
                        status,payload=503,{"error":str(exc)}
                    except ValueError as exc:
                        status,payload=422,{"error":str(exc)}
            elif u.path=="/api/market-risk":
                if not market or u.query:
                    status,payload=422,{"error":"Select a generated market population without query parameters"}
                else:
                    try:
                        payload=calculations.calculate("market-risk",{},lambda _:market_risk_report(imported,seed=seed,cases=customers))
                    except CalculationBusy as exc:
                        status,payload=503,{"error":str(exc)}
                    except ValueError as exc:
                        status,payload=422,{"error":str(exc)}
            elif u.path=="/api/priorities":
                payload={**priority_report,"dataset_id":dataset_id}
            elif u.path=="/api/evidence":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)!={"reason","option"} or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Choose one reason and one intervention")
                    payload=evidence(q["reason"][0],q["option"][0])
                except ValueError as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/diagnosis":
                payload=diagnosis
            elif u.path=="/api/integration":
                payload={"manifest":manifest,"mode":"Verified synthetic snapshot adapter","source":"synthetic","snapshot":snapshot,"registry_revision":registry_revision,"source_adapter":source_adapter}
            elif u.path=="/api/monitoring":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)-{"days","product","cohort","end"} or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Invalid monitoring query")
                    payload={**monitoring(int(q.get("days",["28"])[0]),q.get("product",["all"])[0],q.get("cohort",["all"])[0],q.get("end",[None])[0]),"dataset_id":dataset_id}
                except (ValueError,OverflowError) as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/linked":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)-{"product"} or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Invalid linked report query")
                    product=q.get("product",["all"])[0]
                    payload=linked if product=="all" else service_summary(imported,records,product)
                    payload={**payload,"dataset_id":dataset_id}
                except ValueError as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/policy-detail":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)!={"policy_id"} or len(q["policy_id"])!=1:
                        raise ValueError("Choose a single policy")
                    payload=policy_detail(imported,records,q["policy_id"][0])
                except ValueError as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/executive-report":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q) not in ({"investment_id"},{"investment_id","pilot_id"}) or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Choose a recorded investment and optional supplied pilot")
                    investment=audit.get(dataset_id,"investment",int(q["investment_id"][0]))
                    pilot=audit.get(dataset_id,"supplied_pilot",int(q["pilot_id"][0])) if "pilot_id" in q else None
                    html=render_brief(investment,pilot)
                    return self.send_payload(200,html.encode(),"text/html; charset=utf-8")
                except (ValueError,OverflowError,KeyError) as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/pilot-template":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)!={"investment_id","scenario"} or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Choose a recorded investment and benchmark scenario")
                    investment=audit.get(dataset_id,"investment",int(q["investment_id"][0]))
                    csv_text=demo_csv(investment["plan_id"],q["scenario"][0])
                    return self.send_payload(200,csv_text.encode(),"text/csv; charset=utf-8")
                except (ValueError,OverflowError) as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/history":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)-{"kind","limit"} or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Invalid history query")
                    payload={"dataset_id":dataset_id,"entries":audit.history(dataset_id,q.get("kind",[None])[0],int(q.get("limit",["20"])[0]))}
                except ValueError as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/verification":
                q=parse_qs(u.query,keep_blank_values=True)
                reason=q.get("reason",["address_lookup"])
                if set(q)-{"reason"} or len(reason)!=1 or reason[0] not in REASONS[:-1]:
                    status,payload=422,{"error":"Invalid verification reason"}
                else:
                    payload=verification(reason[0])
            elif u.path=="/api/contracts":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)-{"policy_id","date"} or any(len(v)!=1 for v in q.values()) or ("date" in q and "policy_id" not in q):
                        raise ValueError("Invalid contract query")
                    if "policy_id" in q:
                        r=projection_desk.contract(q["policy_id"][0]) if market else contract_index.get(q["policy_id"][0])
                        if r is None:
                            raise ValueError("Unknown policy")
                        payload={**r,"policy":policy_index[r["policy_id"]]}
                        if "date" in q:
                            payload["state_on_date"]=state_on(r,q["date"][0])
                    elif market:
                        payload=projection_desk.summary("contracts")
                    else:
                        ordered=sorted(contracts["reports"],key=lambda r:(not bool(r["adjustments"]),-abs(r["net_adjustment_pence"]),r["policy_id"]))
                        payload={"totals":contracts["totals"],"limitations":contracts["limitations"],
                                 "preview":[{"policy_id":r["policy_id"],"versions":len(r["versions"]),
                                    "adjustments":len(r["adjustments"]),"net_adjustment_pence":r["net_adjustment_pence"]} for r in ordered[:30]]}
                except CalculationBusy as exc:
                    status,payload=503,{"error":str(exc)}
                except (ValueError,TypeError) as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/rebilling":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)-{"policy_id"} or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Invalid rebilling query")
                    if "policy_id" in q:
                        payload=projection_desk.rebill(q["policy_id"][0]) if market else billing_index.get(q["policy_id"][0])
                        if payload is None:
                            raise ValueError("Unknown policy")
                    elif market:
                        payload=projection_desk.summary("rebilling")
                    else:
                        ordered=sorted(billing["reports"],key=lambda r:(not bool(r["revisions"]),-abs(r["net_adjustment_pence"]),r["policy_id"]))
                        payload={"totals":billing["totals"],"preview":[{"policy_id":r["policy_id"],"net_adjustment_pence":r["net_adjustment_pence"],"amendments":len(r["revisions"])} for r in ordered[:30]]}
                except CalculationBusy as exc:
                    status,payload=503,{"error":str(exc)}
                except ValueError as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/temporal-billing":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)-{"as_of"} or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Invalid temporal billing query")
                    payload=temporal_replay(**temporal_example(),as_of=q.get("as_of",["2024-04-10"])[0])
                except ValueError as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/ledger":
                try:
                    payload=projection_desk.summary("ledger") if market else {"totals":ledger["totals"],"limitations":ledger["limitations"],
                         "term_preview":ledger["terms"][:20],"invoice_preview":ledger["invoices"][:30]}
                except CalculationBusy as exc:
                    status,payload=503,{"error":str(exc)}
            elif u.path=="/api/joint":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)-{"reason","contacts","current_agents","alternative_agents","servicing_share","annual_shifts","profile","reach","support_reach","success","investment","monthly_cost"} or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Invalid joint decision parameters")
                    payload=joint_experiment(records,q.get("reason",["address_lookup"])[0],
                        Demand(contacts=int(q.get("contacts",["480"])[0]),profile=q.get("profile",["uniform"])[0]),
                        current_agents=int(q.get("current_agents",["10"])[0]),
                        alternative_agents=int(q.get("alternative_agents",["8"])[0]),
                        servicing_share=float(q.get("servicing_share",[".5"])[0]),
                        shifts=int(q.get("annual_shifts",["250"])[0]),runs=30,seed=seed,
                        intervention=replace(illustrative_options()["digital_repair"],**{k:float(q[k][0]) for k in ("reach","support_reach","success","investment","monthly_cost") if k in q}))
                except (ValueError,OverflowError) as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/decision-register":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)-{"limit"} or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Invalid decision register query")
                    payload=decision_register(audit.decision_snapshot(dataset_id,int(q.get("limit",["10"])[0])),dataset_id)
                except (ValueError,TypeError,KeyError,OverflowError) as exc:status,payload=422,{"error":str(exc)}
            elif u.path=="/api/investigation":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if not q:
                        payload={"priorities":priority_report,"inputs":example_inputs(),"dataset_id":dataset_id,
                                 "history":[{"id":e["id"],"status":e["status"],"reason":e["result"]["reason"],"strategy":e["result"]["strategy"],
                                             "evidence_id":e["result"]["evidence_id"]} for e in audit.history(dataset_id,"investigation",limit=30)]}
                    elif set(q)=={"id"} and len(q["id"])==1:
                        plan=audit.get(dataset_id,"investigation",int(q["id"][0]))
                        with audit.lock:
                            pilots=audit.history(dataset_id,"investigation_pilot",limit=100,parent=plan["evidence_id"])
                            reviews=audit.history(dataset_id,"investigation_review",limit=100,parent=plan["evidence_id"]) if access else []
                            sensitivities=audit.history(dataset_id,"investigation_sensitivity",limit=100,parent=plan["evidence_id"])
                            bundle=decision_bundle(plan,int(q["id"][0]),pilots,reviews,audit.author(dataset_id,"investigation",int(q["id"][0])) if access else None,sensitivities)
                            payload={"plan":plan,"pilots":pilots,"reviews":reviews,"sensitivities":sensitivities,"sensitivity_status":bundle["sensitivity_status"],"bundle_id":bundle["bundle_id"],"decision":bundle["status"]}
                    else:raise ValueError("Invalid investigation query")
                except (ValueError,TypeError,KeyError) as exc:status,payload=422,{"error":str(exc)}
            elif u.path=="/api/investigation-brief":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)!={"id","format"} or any(len(v)!=1 for v in q.values()) or q["format"][0] not in ("json","html"):
                        raise ValueError("Invalid decision brief request")
                    entry_id=int(q["id"][0])
                    with audit.lock:
                        plan=audit.get(dataset_id,"investigation",entry_id)
                        pilots=audit.history(dataset_id,"investigation_pilot",limit=100,parent=plan["evidence_id"])
                        reviews=audit.history(dataset_id,"investigation_review",limit=100,parent=plan["evidence_id"]) if access else []
                        sensitivities=audit.history(dataset_id,"investigation_sensitivity",limit=100,parent=plan["evidence_id"])
                        report=decision_bundle(plan,entry_id,pilots,reviews,audit.author(dataset_id,"investigation",entry_id) if access else None,sensitivities)
                    if q["format"][0]=="html":
                        return self.send_payload(200,html_brief(report).encode(),"text/html; charset=utf-8",(("Content-Disposition","attachment; filename=insurflow-decision-brief.html"),))
                    return self.json_response(200,report)
                except (ValueError,TypeError,KeyError) as exc:status,payload=422,{"error":str(exc)}
            elif u.path=="/api/investigation-template":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)!={"id","scenario"} or any(len(v)!=1 for v in q.values()):raise ValueError("Invalid pilot template request")
                    plan=audit.get(dataset_id,"investigation",int(q["id"][0]))
                    return self.send_payload(200,investigation_template(plan,q["scenario"][0]).encode(),"text/csv; charset=utf-8")
                except (ValueError,TypeError,KeyError) as exc:status,payload=422,{"error":str(exc)}
            elif u.path=="/api/connected-workforce-template":
                payload=example_inputs()
            elif u.path=="/api/staffing":
                try:
                    q=parse_qs(u.query,keep_blank_values=True)
                    if set(q)-{"contacts","handle_minutes","patience_minutes","target_minutes","hourly_cost","agents","profile"} or any(len(v)!=1 for v in q.values()):
                        raise ValueError("Invalid staffing parameters")
                    args={k:(int(v[0]) if k=="contacts" else v[0] if k=="profile" else float(v[0])) for k,v in q.items() if k!="agents"}
                    agents=tuple(int(n) for n in q.get("agents",["8,10,12"])[0].split(","))
                    payload=compare_staffing(Demand(**args),agents,runs=30,seed=seed)
                except (ValueError,OverflowError) as exc:
                    status,payload=422,{"error":str(exc)}
            elif u.path=="/api/incident":
                q=parse_qs(u.query,keep_blank_values=True)
                fault=q.get("fault",["healthy"])
                if set(q)-{"fault"} or len(fault)!=1 or fault[0] not in FAULTS:
                    status,payload=400,{"error":"Invalid incident scenario"}
                else:
                    payload=investigate(book,fault[0])
            elif u.path=="/api/decisions":
                q=parse_qs(u.query,keep_blank_values=True)
                reason=q.get("reason",["address_lookup"])
                if len(reason)!=1 or reason[0] not in REASONS[:-1]:
                    status,payload=400,{"error":"Invalid failure category"}
                else:
                    try:
                        bounds={"reach":(0,1),"support_reach":(0,1),"success":(0,1),"extra_failure_risk":(0,1),"investment":(0,10000000),"monthly_cost":(0,1000000),"review_minutes":(0,120)}
                        custom=[]
                        for key,values in q.items():
                            if key=="reason":
                                continue
                            if key not in bounds or len(values)!=1:
                                raise ValueError("Invalid assumption: "+key)
                            value=float(values[0])
                            lo,hi=bounds[key]
                            if not math.isfinite(value) or not lo<=value<=hi:
                                raise ValueError("Assumption outside allowed range: "+key)
                            custom.append((key,value))
                        payload=decisions(reason[0],tuple(sorted(custom)))
                    except ValueError as exc:
                        status,payload=422,{"error":str(exc)}
            else:
                status,payload=404,{"error":"Not found"}
            self.send_payload(status,json.dumps(payload,allow_nan=False).encode(),"application/json")
    class WorkspaceServer(BoundedHTTPServer):
        daemon_threads=False
        def server_close(self):
            super().server_close()
            audit.close()
    try:
        server=WorkspaceServer(("127.0.0.1",port),Handler,connection_limit=connection_limit,idle_timeout=idle_timeout,connection_deadline=connection_deadline)
        server.calculations=calculations
        server.calculation_executor=executor
        return server
    except BaseException:
        audit.close()
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--customers",type=int)
    p.add_argument("--population-profile",choices=("legacy",PROFILE),default="legacy")
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--port",type=int,default=8090)
    p.add_argument("--connection-limit",type=int,default=24)
    p.add_argument("--idle-timeout",type=float,default=5)
    p.add_argument("--connection-deadline",type=float,default=120,help="Maximum transport lifetime in seconds; does not cancel calculations")
    p.add_argument("--isolated-calculations",action="store_true",help="Experimental bounded child processes for six model operations")
    p.add_argument("--calculation-workers",type=int,default=2)
    p.add_argument("--calculation-deadline",type=float,default=90)
    p.add_argument("--audit-db",default="insurflow-history.sqlite3",help="Local SQLite investigation history")
    sources=p.add_mutually_exclusive_group()
    sources.add_argument("--source-port",type=int,help="Optional local synthetic snapshot API port")
    sources.add_argument("--snapshot-db",help="Use the active verified snapshot from a local registry")
    sources.add_argument("--source-file",help="Use a verified synthetic interchange JSON file")
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--access-config",help="Owner-only local credentials file")
    mode.add_argument("--demo",action="store_true",help="Explicit unauthenticated synthetic demo mode")
    a=p.parse_args()
    access=Access.from_file(a.access_config) if a.access_config else None
    source=HttpSource(a.source_port) if a.source_port is not None else None
    if a.source_file:
        from .interchange import FileSource
        source=FileSource(a.source_file)
    if a.snapshot_db:
        with Registry(a.snapshot_db) as registry:
            source=registry.pinned_source()
    customers=a.customers if a.customers is not None else (MAX_CUSTOMERS if a.population_profile==PROFILE else 1000)
    with make_server(customers,a.seed,a.port,a.audit_db,source=source,access=access, population_profile=a.population_profile,connection_limit=a.connection_limit,idle_timeout=a.idle_timeout,connection_deadline=a.connection_deadline,isolated_calculations=a.isolated_calculations,calculation_workers=a.calculation_workers,calculation_deadline=a.calculation_deadline) as server:
        print("InsurFlow workspace: http://127.0.0.1:"+str(server.server_port),flush=True)
        server.serve_forever()

if __name__=="__main__":
    main()
