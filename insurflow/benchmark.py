"""Measure local synthetic workspace startup and concurrent read consistency."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import math
import platform
import statistics
import threading
from time import perf_counter
from urllib.request import urlopen
from .workspace import make_server

ROUTES=("/api/overview","/api/ledger","/api/rebilling","/api/integration","/api/monitoring","/api/linked")

def benchmark(customers,workers=4,repeats=4,seed=42):
    if type(workers) is not int or not 1<=workers<=8 or type(repeats) is not int or not 2<=repeats<=20:
        raise ValueError("workers 1..8, repeats 2..20")
    started=perf_counter()
    with make_server(customers=customers,seed=seed,port=0) as server:
        startup=perf_counter()-started
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        base="http://127.0.0.1:"+str(server.server_port)
        def request(route):
            begin=perf_counter()
            with urlopen(base+route,timeout=60) as r:
                raw=r.read()
                elapsed=perf_counter()-begin
                if r.status!=200 or not isinstance(json.loads(raw),dict):
                    raise RuntimeError("Unexpected benchmark response")
            return {"route":route,"seconds":elapsed,"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
        try:
            cold=[request(route) for route in ROUTES]
            expected={r["route"]:r["sha256"] for r in cold}
            start=perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as pool:
                concurrent=list(pool.map(request,ROUTES*repeats))
            wall=perf_counter()-start
            if any(r["sha256"]!=expected[r["route"]] for r in concurrent):
                raise RuntimeError("Concurrent responses differ from initial responses")
            timings=sorted(r["seconds"] for r in concurrent)
            return {"customers":customers,"seed":seed,"workers":workers,"requests":len(concurrent),
                    "startup_seconds":round(startup,4),"concurrent_wall_seconds":round(wall,4),
                    "median_ms":round(statistics.median(timings)*1000,2),
                    "p95_ms":round(timings[math.ceil(.95*len(timings))-1]*1000,2),
                    "consistent_responses":True,"routes":[{"route":r["route"],"initial_ms":round(r["seconds"]*1000,2),"bytes":r["bytes"],
                        "concurrent_median_ms":round(statistics.median(v["seconds"] for v in concurrent if v["route"]==r["route"])*1000,2)} for r in cold]}
        finally:
            server.shutdown()
            thread.join()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--customers",type=int,nargs="+",default=[1000,10000])
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--repeats",type=int,default=4)
    p.add_argument("--output")
    a=p.parse_args()
    report={"python":platform.python_version(),"platform":platform.platform(),
            "results":[benchmark(n,a.workers,a.repeats) for n in a.customers],
            "limitations":["Single local process, synthetic data, read-only routes and warm concurrent requests.",
                           "Timing includes local HTTP transfer; not a production SLA or scalability limit.",
                           "Expensive modelling, authenticated login and audit writes are not benchmarked."]}
    raw=json.dumps(report,indent=2)
    print(raw)
    if a.output:
        from pathlib import Path
        Path(a.output).write_text(raw+"\n",encoding="utf-8")
if __name__=="__main__":main()
