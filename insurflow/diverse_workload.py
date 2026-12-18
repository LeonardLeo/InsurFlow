"""Bounded diverse-key authenticated workload and admission recovery."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import platform
from statistics import median
from threading import Barrier,Thread
from time import perf_counter,sleep
from urllib.error import HTTPError
from urllib.request import Request,urlopen
from .workspace import make_server
from .security import Access,new_user
from .connected_workforce import example_inputs
from .evidence import fingerprint

def measure(waves=6,contacts=240):
    if type(waves) is not int or not 2<=waves<=8 or type(contacts) is not int or not 20<=contacts<=400:
        raise ValueError("Invalid bounded workload")
    password="synthetic-diverse-benchmark"
    access=Access({"schema":1,"audit_key":"ac"*32,"users":{"analyst":new_user("analyst",password,"analyst")}})
    with make_server(port=0,access=access) as server:
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        base="http://127.0.0.1:"+str(server.server_port);cookie=""
        def call(path,body=None):
            headers={"Cookie":cookie} if cookie else {}
            if body is not None:headers.update({"Origin":base,"Content-Type":"application/json"})
            start=perf_counter()
            try:
                with urlopen(Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers),timeout=120) as r:
                    return r.status,json.load(r),perf_counter()-start,r.headers
            except HTTPError as e:
                with e:return e.code,json.load(e),perf_counter()-start,e.headers
        def checked(path,body=None,expected=200):
            code,data,t,headers=call(path,body)
            if code!=expected:raise RuntimeError("Unexpected HTTP status: "+str(code))
            return data,t,headers
        try:
            _,_,h=checked("/api/login",{"username":"analyst","password":password})
            cookie=h["Set-Cookie"].split(";",1)[0]
            reports=[];seen=set();latencies=[];rejected=0;wall_start=perf_counter()
            for wave in range(waves):
                requests=[]
                for i in range(4):
                    x=example_inputs();x["demand"]["contacts"]=contacts+wave*4+i
                    requests.append({"inputs":x,"strategy":"combined","stress":.2})
                gate=Barrier(6)
                def worker(i):
                    gate.wait(timeout=10)
                    if i<4:return i,call("/api/investigation-plan",requests[i])
                    if i==4:return i,call("/api/overview")
                    return i,call("/api/incident",{"fault":"healthy"})
                start=perf_counter()
                with ThreadPoolExecutor(max_workers=6) as pool:results=list(pool.map(worker,range(6)))
                initial_wall=perf_counter()-start
                pending=[];ids={};read_ms=write_ms=0
                for i,(code,data,t,h) in results:
                    if i>=4:
                        if code!=(200 if i==4 else 201):raise RuntimeError("Read/write probe failed")
                        if i==4:read_ms=t*1000
                        else:write_ms=t*1000
                        continue
                    if code==503:
                        if h.get("Retry-After")!="2":raise RuntimeError("Missing controlled retry guidance")
                        rejected+=1;pending.append(i);continue
                    if code!=200:raise RuntimeError("Unexpected planning response")
                    ids[i]=data["evidence_id"]
                    if ids[i]!=fingerprint({k:v for k,v in data.items() if k!="evidence_id"}):raise RuntimeError("Fingerprint mismatch")
                    latencies.append(t*1000)
                # Retry only after the first burst has drained and the advised delay.
                if pending:sleep(2)
                for i in pending:
                    data,t,_=checked("/api/investigation-plan",requests[i])
                    ids[i]=data["evidence_id"];latencies.append(t*1000)
                    if ids[i]!=fingerprint({k:v for k,v in data.items() if k!="evidence_id"}):raise RuntimeError("Retry fingerprint mismatch")
                if len(set(ids.values()))!=4 or seen.intersection(ids.values()):raise RuntimeError("Distinct configurations collided")
                seen.update(ids.values())
                # Re-read the most recently used calculation and record once.
                repeat,_,_=checked("/api/investigation-plan",requests[3])
                if repeat["evidence_id"]!=ids[3]:raise RuntimeError("Repeat changed evidence")
                saved,_,_=checked("/api/investigation-plan",{**requests[3],"evidence_id":ids[3]},201)
                duplicate,_,_=checked("/api/investigation-plan",{**requests[3],"evidence_id":ids[3]},201)
                if saved["audit"]["id"]!=duplicate["audit"]["id"]:raise RuntimeError("Duplicate record")
                stats=server.calculations.stats()
                if stats["active"] or stats["bytes"]>8_000_000 or stats["entries"]>16:raise RuntimeError("Resource bound violated")
                reports.append({"wave":wave+1,"initial_wall_seconds":round(initial_wall,3),"initial_rejected":len(pending),
                                "recovered":len(pending),"read_probe_ms":round(read_ms,2),"write_probe_ms":round(write_ms,2),
                                "evidence_ids":[ids[i] for i in range(4)],"cache":stats})
            integrity,_,_=checked("/api/audit-integrity")
            if integrity["status"]!="verified" or integrity["entries"]!=2*waves:raise RuntimeError("Audit reconciliation failed")
            result={"schema":"insurflow-diverse-workload-v1","python":platform.python_version(),"platform":platform.platform(),
                    "waves":waves,"distinct_plans":len(seen),"initial_rejections":rejected,"successful_retries":rejected,
                    "wall_seconds":round(perf_counter()-wall_start,3),"planning_median_ms":round(median(latencies),2),
                    "planning_max_ms":round(max(latencies),2),"verified_audit_entries":integrity["entries"],
                    "cache":server.calculations.stats(),"details":reports,
                    "limitations":["Sequential bursts with six concurrent workers, one authenticated account and one local process.",
                                   "Retry delay is included in elapsed duration but excluded from individual request latencies.",
                                   "No real traffic distribution, multiple hosts, SLA or sustained open-loop capacity claim."]}
            result["report_id"]=fingerprint(result)
            return result
        finally:server.shutdown();thread.join()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--waves",type=int,default=6);p.add_argument("--contacts",type=int,default=240);p.add_argument("--output",type=Path)
    a=p.parse_args();r=measure(a.waves,a.contacts);raw=json.dumps(r,indent=2,allow_nan=False)
    print(raw)
    if a.output:a.output.write_text(raw+"\n",encoding="utf-8")
if __name__=="__main__":main()
