"""Bounded scenario search, with explicit feasibility and no automatic approval."""
from dataclasses import replace, asdict
import math
import re
from .investment_evidence import normalise_plan
from .portfolio import joint_experiment
from .scenario import Intervention
from .staffing import Demand
from .evidence import fingerprint

def search(records,plan,agents,runs=20,seed=42,stress=.2,dataset_id=None):
    p=normalise_plan(plan)
    if not isinstance(agents,(list,tuple)) or not 1<=len(agents)<=6 or any(type(n) is not int or not 1<=n<=200 for n in agents) or len(set(agents))!=len(agents):
        raise ValueError("Choose one to six distinct integer staffing levels")
    if type(runs) is not int or not 10<=runs<=50:
        raise ValueError("Search runs must be 10..50")
    if type(stress) not in (float,int) or not math.isfinite(stress) or not 0<=stress<=.5:
        raise ValueError("Stress must be between 0 and 0.5")
    d=Demand(**p["demand"])
    config=Intervention(**p["intervention"])
    if d.contacts*(1+stress)>5000 or d.handle_minutes*(1+stress)>120:
        raise ValueError("Stress demand exceeds prototype limits")
    records=list(records)
    if dataset_id is not None and (not isinstance(dataset_id,str) or not re.fullmatch(r"[0-9a-f]{64}",dataset_id)):
        raise ValueError("Invalid source dataset fingerprint")
    stressed_demand=replace(d,contacts=round(d.contacts*(1+stress)),handle_minutes=d.handle_minutes*(1+stress))
    stressed_config=replace(config,success=config.success*(1-stress),reach=config.reach*(1-stress),
        support_reach=config.support_reach*(1-stress),extra_failure_risk=min(1,config.extra_failure_risk*(1+stress)),
        investment=config.investment*(1+stress),monthly_cost=config.monthly_cost*(1+stress))
    scenarios=[("base",d,config),("demand_pressure",stressed_demand,config),
               ("technology_underperformance",d,stressed_config),("compound_pressure",stressed_demand,stressed_config)]
    if any(c.investment>10000000 or c.monthly_cost>1000000 for _,_,c in scenarios):
        raise ValueError("Stress costs exceed prototype limits")
    gates=p["gates"]
    candidates={}
    for name,demand,intervention in scenarios:
        for n in sorted(agents):
            r=joint_experiment(records,p["reason"],demand,p["current_agents"],n,
                  p["servicing_share"],p["annual_shifts"],runs,seed,intervention)
            for strategy in ("staffing_only","combined"):
                o=next(o for o in r["options"] if o["option"]==strategy)
                m=o["metrics"]
                service=m["service_level"]["p05"] if m["service_level"] else None
                abandon=m["abandonment_rate"]["p95"] if m["abandonment_rate"] else None
                cost=m["annual_cost_change"]["p95"]
                checks={"service":"insufficient" if service is None else "met" if service>=gates["min_service_level"] else "review",
                        "abandonment":"insufficient" if abandon is None else "met" if abandon<=gates["max_abandonment"] else "review",
                        "expenditure":"met" if cost<=gates["max_annual_cost_change"] else "review",
                        "customer_outcomes":"met" if o["outcome_screen"]=="within_assumed_limit" else "review"}
                key=(strategy,n)
                row=candidates.setdefault(key,{"strategy":strategy,"agents":n,"scenarios":[]})
                row["scenarios"].append({"scenario":name,"service_p05":service,"abandonment_p95":abandon,
                    "cost_change_p95":cost,"mean_cost":m["annual_cost"]["mean"],"checks":checks,
                    "outcome_screen":o["outcome_screen"]})
    rows=list(candidates.values())
    for r in rows:
        results=r["scenarios"]
        r["feasible"]=all(v=="met" for s in results for v in s["checks"].values())
        r["failed_checks"]=sum(v!="met" for s in results for v in s["checks"].values())
        r["worst_cost_change_p95"]=max(s["cost_change_p95"] for s in results)
        r["worst_service_p05"]=min(s["service_p05"] for s in results) if all(s["service_p05"] is not None for s in results) else None
        r["worst_abandonment_p95"]=max(s["abandonment_p95"] for s in results) if all(s["abandonment_p95"] is not None for s in results) else None
    rows.sort(key=lambda r:(not r["feasible"],r["failed_checks"],r["worst_cost_change_p95"],r["agents"],r["strategy"]))
    feasible=[r for r in rows if r["feasible"]]
    # Among feasible discrete candidates, minimum worst-case expenditure change.
    selected=min(feasible,key=lambda r:(r["worst_cost_change_p95"],r["agents"],r["strategy"])) if feasible else None
    result={"schema":"insurflow-stress-search-v1","plan":p,"agents":sorted(agents),"runs":runs,"seed":seed,
            "stress":stress,"dataset_id":dataset_id,"servicing_records_id":fingerprint(records),
            "scenario_inputs":[{"scenario":name,"demand":asdict(demand),"intervention":asdict(intervention)} for name,demand,intervention in scenarios],
            "candidates":rows,"feasible_count":len(feasible),
            "selected":None if selected is None else {"strategy":selected["strategy"],"agents":selected["agents"]},
            "status":"candidate_for_further_review" if selected else "no_feasible_candidate",
            "limitations":["Finite grid search, not a global optimum or a staffing recommendation.",
                           "Each candidate must meet all planning gates in all four scenarios. No pilot approval is implied.",
                           "Stress scenarios are illustrative, not probability-weighted forecasts.",
                           "Cost change uses the current staffing baseline within each scenario, not realised savings.",
                           "Simulation percentiles are conditional and subject to Monte Carlo error."]}
    result["search_id"]=fingerprint(result)
    return result
