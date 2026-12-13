"""Large-population HTTP acceptance; run on a bounded local synthetic workspace."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import sys
from threading import Thread
from time import perf_counter
from urllib.request import urlopen
from insurflow.market_population import PROFILE
from insurflow.workspace import make_server

ROUTES = ("/api/overview", "/api/ledger", "/api/linked", "/api/integration", "/api/diagnosis",
          "/api/monitoring", "/api/rebilling", "/api/contracts", "/api/priorities", "/api/investigation")

def check(customers):
    start = perf_counter()
    with make_server(customers=customers, port=0, population_profile=PROFILE) as server:
        startup = perf_counter()-start
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        def get(route):
            began = perf_counter()
            with urlopen(base+route, timeout=120) as response:
                raw = response.read()
                if response.status != 200:
                    raise RuntimeError("Unexpected status")
            return json.loads(raw), sha256(raw).hexdigest(), round((perf_counter()-began)*1000, 2)
        try:
            reports = {route: get(route) for route in ROUTES}
            overview = reports["/api/overview"][0]
            population = overview["population"]
            ledger = reports["/api/ledger"][0]["totals"]
            assert population["record_counts"]["customers"] == customers
            assert population["servicing_cases"] == customers
            assert population["record_counts"]["quotes"] == customers + customers//5
            assert population["multi_policy_customers"] > 0
            assert reports["/api/linked"][0]["totals"]["cases"] == customers
            assert ledger["net_billed_pence"]-ledger["collected_pence"] == ledger["outstanding_pence"]-ledger["credit_balance_pence"]
            manifest = reports["/api/integration"][0]["manifest"]
            assert all(row["reported"] == row["received"] == population["record_counts"][name] for name,row in manifest.items())
            policy = reports["/api/contracts"][0]["preview"][0]["policy_id"]
            assert get("/api/policy-detail?policy_id="+policy)[0]["policy"]["id"] == policy
            with ThreadPoolExecutor(max_workers=4) as pool:
                repeated = list(pool.map(get, ROUTES[:4]*3))
            assert all(item[1] == reports[route][1] for route,item in zip(ROUTES[:4]*3,repeated))
            return {"customers":customers,"startup_seconds":round(startup, 2),"population":population,
                    "ledger":ledger,"route_ms":{route:value[2] for route,value in reports.items()},
                    "concurrent_reads":len(repeated),"concurrent_max_ms":max(x[2] for x in repeated),
                    "status":"passed","boundary":"Local synthetic read and reconciliation acceptance; no live data or production SLA."}
        finally:
            server.shutdown()
            thread.join()

if __name__ == "__main__":
    print(json.dumps(check(int(sys.argv[1])), indent=2))
