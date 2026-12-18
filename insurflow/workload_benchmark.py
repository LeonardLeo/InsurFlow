"""Bounded authenticated HTTP workload: planning and sealed evidence writes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import platform
from statistics import median
import tempfile
from threading import Thread,Barrier
from time import perf_counter
from urllib.request import Request,urlopen
from .workspace import make_server
from .security import Access,new_user
from .connected_workforce import example_inputs
from .evidence import fingerprint

def measure(customers=1000,contacts=480,workers=4,cache=True):
    if type(customers) is not int or not 100<=customers<=10000 or type(contacts) is not int or not 10<=contacts<=800 or type(workers) is not int or not 2<=workers<=4 or type(cache) is not bool:
        raise ValueError("Invalid benchmark workload")
    password="local-workload-benchmark-only"
    cfg={"schema":1,"audit_key":"ab"*32,"users":{"analyst":new_user("analyst",password,"analyst")}}
    with tempfile.TemporaryDirectory() as folder:
        with make_server(customers=customers,port=0,access=Access(cfg),audit_db=Path(folder)/"history.sqlite3",calculation_cache=cache) as server:
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            base="http://127.0.0.1:"+str(server.server_port)
            cookie=""
            def request(path,body=None,expected=200):
                headers={"Cookie":cookie} if cookie else {}
                if body is not None:headers.update({"Content-Type":"application/json","Origin":base})
                start=perf_counter()
                with urlopen(Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers),timeout=120) as r:
                    data=json.load(r);elapsed=perf_counter()-start
                    if r.status!=expected:raise RuntimeError("Unexpected HTTP status")
                    return data,elapsed,r.headers
            try:
                _,login,headers=request("/api/login",{"username":"analyst","password":password})
                cookie=headers["Set-Cookie"].split(";",1)[0]
                x=example_inputs();x["demand"]["contacts"]=contacts
                query={"inputs":x,"strategy":"combined","stress":.2}
                preview,single,_=request("/api/investigation-plan",query)
                ident=preview["evidence_id"]
                if ident!=fingerprint({k:v for k,v in preview.items() if k!="evidence_id"}):raise RuntimeError("Preview fingerprint mismatch")
                def run(label):
                    if label=="preview":
                        d,t,_=request("/api/investigation-plan",query)
                        if d!=preview:raise RuntimeError("Concurrent preview differed")
                        return label,t,None
                    if label=="record":
                        d,t,_=request("/api/investigation-plan",{**query,"evidence_id":ident},201)
                        if d["evidence_id"]!=ident or d["audit"]["actor"]!="analyst":raise RuntimeError("Record mismatch")
                        return label,t,d["audit"]["id"]
                    d,t,_=request("/api/incident",{"fault":"healthy"},201)
                    return label,t,d["audit"]["id"]
                tasks=["preview","incident","record","incident"]*workers
                start=perf_counter()
                with ThreadPoolExecutor(max_workers=workers) as pool:results=list(pool.map(run,tasks))
                wall=perf_counter()-start
                plan_ids={v[2] for v in results if v[0]=="record"}
                incident_ids={v[2] for v in results if v[0]=="incident"}
                integrity,verify_time,_=request("/api/audit-integrity")
                if len(plan_ids)!=1 or len(incident_ids)!=workers*2 or plan_ids&incident_ids or integrity["status"]!="verified" or integrity["entries"]!=1+workers*2:
                    raise RuntimeError("Concurrent recording did not reconcile")
                summary={}
                for k in ("preview","record","incident"):
                    v=sorted(t*1000 for kind,t,_ in results if kind==k)
                    summary[k]={"requests":len(v),"median_ms":round(median(v),2),"max_ms":round(max(v),2)}
                warm_stats=server.calculations.stats()
                cold={**query,"stress":.25}
                gate=Barrier(workers)
                def cold_request(_):
                    gate.wait(timeout=10)
                    d,t,_=request("/api/investigation-plan",cold)
                    return d,t
                start=perf_counter()
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    burst=list(pool.map(cold_request,range(workers)))
                cold_wall=perf_counter()-start
                if any(d!=burst[0][0] for d,_ in burst) or burst[0][0]["evidence_id"]==ident:
                    raise RuntimeError("Cold burst did not reconcile")
                stats=server.calculations.stats()
                if cache and (warm_stats["computations"]!=1 or stats["computations"]!=2):
                    raise RuntimeError("Duplicate computations were not coalesced")
                if not cache and stats["computations"]!=1+3*workers:
                    raise RuntimeError("Uncached workload calculation count mismatch")
                return {"cache_enabled":cache,"planning_evidence_id":ident,"cold_evidence_id":burst[0][0]["evidence_id"],
                        "cache_stats":stats,"warm_cache_stats":warm_stats,
                        "cold_burst":{"requests":workers,"wall_seconds":round(cold_wall,3),"median_ms":round(median(t*1000 for _,t in burst),2)},
                        "customers":customers,"daily_contacts":contacts,"workers":workers,"requests":len(tasks),
                        "login_ms":round(login*1000,2),"single_plan_ms":round(single*1000,2),"wall_seconds":round(wall,3),
                        "operations":summary,"unique_investigations":len(plan_ids),"unique_incidents":len(incident_ids),
                        "verified_chain_entries":integrity["entries"],"verification_ms":round(verify_time*1000,2),
                        "consistent_previews":True,"duplicate_record_prevention":True,
                        "limitations":["Single local process, one authenticated synthetic account, short mixed workload.",
                                       "Repeated identical planning requests, not sustained or diverse concurrent users.",
                                       "No production SLA, network latency, database replication or external security assessment."]}
            finally:server.shutdown();thread.join()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--customers",type=int,default=1000)
    p.add_argument("--contacts",type=int,default=480)
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--output",type=Path)
    p.add_argument("--compare",action="store_true",help="Compare uncached and cached execution on the same runner")
    a=p.parse_args()
    result={"python":platform.python_version(),"platform":platform.platform()}
    if a.compare:
        baseline=measure(a.customers,a.contacts,a.workers,cache=False)
        cached=measure(a.customers,a.contacts,a.workers,cache=True)
        if any(baseline[k]!=cached[k] for k in ("planning_evidence_id","cold_evidence_id","verified_chain_entries")):
            raise RuntimeError("Cache changes evidence")
        result.update(baseline=baseline,cached=cached,identical_evidence=True)
    else:result["result"]=measure(a.customers,a.contacts,a.workers)
    raw=json.dumps(result,indent=2,allow_nan=False)
    print(raw)
    if a.output:a.output.write_text(raw+"\n",encoding="utf-8")
if __name__=="__main__":main()
