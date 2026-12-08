"""Local synthetic management workspace."""
import argparse
import json
import math
from dataclasses import replace
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from .lifecycle import generate_book
from .business import analyse_book
from .diagnosis import synthetic_records, diagnose, REASONS
from .model import Event
from dataclasses import fields
from .discovery import discover
from .options import compare_options, illustrative_options
from .integration import response as mock_response
from .ingestion import ingest
from .incidents import investigate, FAULTS
from .staffing import Demand, compare_staffing
from .portfolio import joint_experiment
from .scenario import Intervention
from .ledger import report as ledger_report

ASSETS = Path(__file__).with_name("web")

def make_server(customers=1000, seed=42, port=8090):
    if not 100 <= customers <= 10000:
        raise ValueError("customers must be 100..10000")
    book=generate_book(customers,seed)
    records=list(synthetic_records(customers,seed))
    imported,manifest=ingest(lambda path:mock_response(book,path)[1])
    overview=analyse_book(imported)
    diagnosis=diagnose(records)
    diagnosis['journeys']=discover(Event(**{f.name:r[f.name] for f in fields(Event)}) for r in records)
    @lru_cache(maxsize=4)
    def decisions(reason, custom=()):
        options=illustrative_options()
        options.pop("no_change")
        if custom:
            options["custom"] = replace(options["digital_repair"], **dict(custom))
        return compare_options(records,reason,options,runs=30,seed=seed)
    class Handler(BaseHTTPRequestHandler):
        def send_payload(self,status,payload,content_type):
            self.send_response(status)
            self.send_header("Content-Type",content_type)
            self.send_header("Content-Length",str(len(payload)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(payload)
        def do_GET(self):
            u=urlsplit(self.path)
            assets={"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8"),"/style.css":("style.css","text/css; charset=utf-8")}
            if u.path in assets:
                filename,kind=assets[u.path]
                self.send_payload(200,(ASSETS/filename).read_bytes(),kind)
                return
            status=200
            if u.path=="/api/overview":
                payload=overview
            elif u.path=="/api/diagnosis":
                payload=diagnosis
            elif u.path=="/api/integration":
                payload={"manifest":manifest,"mode":"In-process mock contract","source":"synthetic"}
            elif u.path=="/api/ledger":
                report=ledger_report(imported)
                payload={"totals":report["totals"],"limitations":report["limitations"],
                         "term_preview":report["terms"][:20],"invoice_preview":report["invoices"][:30]}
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
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--customers",type=int,default=1000)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--port",type=int,default=8090)
    a=p.parse_args()
    with make_server(a.customers,a.seed,a.port) as server:
        print("InsurFlow workspace: http://127.0.0.1:"+str(server.server_port),flush=True)
        server.serve_forever()

if __name__=="__main__":
    main()
