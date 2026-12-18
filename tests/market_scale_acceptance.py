"""Large-population HTTP acceptance; run on a bounded local synthetic workspace."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import sys
from threading import Thread
from time import perf_counter
from urllib.request import Request, urlopen
from insurflow.connected_workforce import example_inputs
from insurflow.investigation import check_integrity
from insurflow.numerics import PORTABLE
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
            # Inspect the supplementary effective-date history without altering the source ledger.
            history = get("/api/market-history")
            h = history[0]
            totals = h["totals"]
            assert h["source_snapshot_id"] == reports["/api/integration"][0]["snapshot"]["snapshot_id"]
            assert totals["original_payment_rows"] == population["record_counts"]["payments"]
            assert totals["payment_rows"] == totals["charges"] + totals["original_payment_rows"] + totals["supplemental_payment_rows"]
            assert totals["billed_pence"]-totals["collected_pence"] == totals["outstanding_pence"]-totals["credit_pence"]
            assert totals["reported_claims"] == sum(totals[k] for k in ("open","declined","accepted_pending","settled"))
            assert h["schema"] == "insurflow-market-history-v2"
            assert totals["renewal_terms"] > 0 and totals["renewal_payment_rows"] > 0
            assert totals["amendment_charges"] > 0 and totals["cancellation_charges"] > 0
            for product, group in h["by_product"].items():
                months = [m for m in h["monthly"] if m["product"] == product]
                assert months and months[0]["opening_net_pence"] == 0
                assert all(a["closing_net_pence"] == b["opening_net_pence"] for a,b in zip(months, months[1:]))
                assert all(m["opening_net_pence"]+m["charge_pence"]-m["receipt_pence"] == m["closing_net_pence"] for m in months)
                assert months[-1]["closing_net_pence"] == group["outstanding_pence"]-group["credit_pence"]
                assert sum(m["payout_pence"] for m in months) == group["payout_pence"]
                assert sum(m["claims_reported"] for m in months) == group["reported_claims"]
            assert get("/api/market-history")[1] == history[1]
            # Alternative risk and correlated-demand scenario, not V2 ledger cash.
            risk=get("/api/market-risk");r=risk[0];claims=r["claims"];demand=r["demand"]
            assert r["schema"]=="insurflow-market-risk-v1" and r["source_snapshot_id"]==h["source_snapshot_id"]
            assert claims["totals"]["reported"]==totals["reported_claims"]
            assert len(claims["by_category"])==10
            assert claims["totals"]["incurred_pence"]==claims["totals"]["paid_pence"]+claims["totals"]["case_reserve_pence"]
            for product,group in claims["by_product"].items():
                months=[m for m in claims["monthly"] if m["product"]==product]
                assert all(m["opening_reserve_pence"]+m["reserve_change_pence"]==m["closing_reserve_pence"] for m in months)
                assert sum(m["paid_pence"] for m in months)==group["paid_pence"]
                assert (months[-1]["closing_reserve_pence"] if months else 0)==group["case_reserve_pence"]
            base_demand=demand["groups"]["all"]["base"];stress=demand["groups"]["all"]["stress"]
            assert base_demand["cases"]==stress["cases"]==customers
            assert base_demand["digital_starts"]==stress["digital_starts"]
            assert base_demand["fallbacks"]<=stress["fallbacks"] and base_demand["resolved"]>=stress["resolved"]
            assert demand["distinct_customers"]+demand["repeat_cases"]==customers
            assert get("/api/market-risk")[1]==risk[1]
            for route in ("/api/contracts","/api/rebilling","/api/ledger"):
                assert get(route)[1]==reports[route][1]
            # Full-population modelling, not just precomputed summary reads.
            decision = get("/api/decisions")
            assert len(decision[0]["options"]) == 4
            data = json.dumps({"inputs":example_inputs(),"strategy":"combined","stress":.2,"numerical_profile":PORTABLE}).encode()
            began = perf_counter()
            request = Request(base+"/api/investigation-plan",data=data,headers={"Origin":base,"Content-Type":"application/json"})
            with urlopen(request,timeout=120) as response:
                plan=json.load(response)
                assert response.status==200
            guided_ms=round((perf_counter()-began)*1000,2)
            check_integrity(plan)
            assert plan["dataset_id"] == get("/api/history?limit=1")[0]["dataset_id"]
            assert get("/api/history?limit=1")[0]["entries"] == []
            return {"risk":r,"risk_first_ms":risk[2],"history":h,"history_first_ms":history[2],"decision_ms":decision[2],"guided_ms":guided_ms,
                    "plan_evidence_id":plan["evidence_id"],"customers":customers,"startup_seconds":round(startup, 2),"population":population,
                    "ledger":ledger,"route_ms":{route:value[2] for route,value in reports.items()},
                    "concurrent_reads":len(repeated),"concurrent_max_ms":max(x[2] for x in repeated),
                    "status":"passed","boundary":"Local synthetic read, history and model acceptance; no live data or production SLA."}
        finally:
            server.shutdown()
            thread.join()

if __name__ == "__main__":
    print(json.dumps(check(int(sys.argv[1])), indent=2))
