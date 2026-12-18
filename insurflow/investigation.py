"""Traceable connected-investment investigation and separately supplied pilot."""
from copy import deepcopy
import csv
import io
import math
from .connected_workforce import experiment,example_inputs,prepare_population
from .numerics import LEGACY,PORTABLE,arrival_engine
from .evidence import fingerprint,priorities
from .investment_evidence import parse_observations
from .verification import evaluate_pilot

SCHEMA="insurflow-investigation-v1"
STRATEGIES=("roster_only","digital_only","combined")
PILOT_HEADER=("product","plan_id","policy_id","arm","support_required","fallback_contact","resolved","handling_minutes")

def build(book,records,inputs,strategy,stress=.2,runs=20,seed=42,*,numerical_profile=LEGACY):
    arrival_engine(numerical_profile)
    if strategy not in STRATEGIES or type(stress) not in (int,float) or not math.isfinite(stress) or not 0<=stress<=.5:
        raise ValueError("Invalid strategy or stress magnitude")
    if not isinstance(inputs,dict) or set(inputs)!=set(example_inputs()):
        raise ValueError("Invalid investigation inputs")
    records=list(records)
    inputs=deepcopy(inputs)
    prepared=prepare_population(book,records,inputs["reason"])
    base=experiment(book,records,**inputs,runs=runs,seed=seed,numerical_profile=numerical_profile,_prepared=prepared)
    workload=next((p for p in priorities(book,records)["priorities"] if p["reason"]==inputs["reason"]),None)
    if workload is None:
        raise ValueError("No recorded workload for this reason")
    demand=deepcopy(inputs)
    demand["demand"]["contacts"]=min(1500,round(inputs["demand"]["contacts"]*(1+stress)))
    for k in ("home_handle","motor_handle"):
        demand["demand"][k]=min(120,inputs["demand"][k]*(1+stress))
    tech=deepcopy(inputs)
    for k in ("reach","support_reach","success"):
        tech["intervention"][k]*=1-stress
    tech["intervention"]["extra_failure_risk"]=min(1,tech["intervention"]["extra_failure_risk"]*(1+stress))
    tech["intervention"]["investment"]=min(10000000,tech["intervention"]["investment"]*(1+stress))
    tech["intervention"]["monthly_cost"]=min(1000000,tech["intervention"]["monthly_cost"]*(1+stress))
    compound=deepcopy(demand)
    compound["intervention"]=tech["intervention"]
    # Clipping would quietly weaken a requested adverse scenario. Reject instead.
    if (round(inputs["demand"]["contacts"]*(1+stress))>1500 or
        any(inputs["demand"][k]*(1+stress)>120 for k in ("home_handle","motor_handle")) or
        inputs["intervention"]["investment"]*(1+stress)>10000000 or
        inputs["intervention"]["monthly_cost"]*(1+stress)>1000000):
        raise ValueError("Stress scenario exceeds model limits; reduce baseline assumptions or stress")
    scenarios=[]
    for name,x in (("base",inputs),("demand_pressure",demand),("technology_underperformance",tech),("compound_pressure",compound)):
        r=base if name=="base" else experiment(book,records,**x,runs=runs,seed=seed,numerical_profile=numerical_profile,_prepared=prepared)
        scenarios.append({"name":name,"report":r})
    checks=[{"scenario":s["name"],"checks":next(o["checks"] for o in s["report"]["options"] if o["option"]==strategy)} for s in scenarios]
    passed=all(v["status"]=="met" for s in checks for v in s["checks"].values())
    identity={"schema":SCHEMA,"dataset_id":base["dataset_id"],"inputs":inputs,"strategy":strategy,"stress":stress,"seed":seed,"runs":runs}
    if numerical_profile!=LEGACY:
        identity["schema"]="insurflow-investigation-v2"
        identity["numerical_profile"]=numerical_profile
    result={**identity,"plan_id":fingerprint(identity),"reason":inputs["reason"],"option":strategy,
            "status":"planning_checks_met" if passed else "planning_review_required",
            "workload":workload,"scenarios":scenarios,"checks":checks,
            "limitations":["Synthetic planning and stress assumptions only; no insurer deployment or realised benefit.",
                           "Each strategy is compared with its own scenario's current operation. Common seeds do not make different demand volumes identical populations.",
                           "A supplied pilot tests servicing outcomes, not annual staffing cost or actual queue performance.",
                           "Positive planning and pilot screens identify a candidate for further review only."]}
    result["evidence_id"]=fingerprint(result)
    return result

def check_integrity(plan):
    if plan.get("schema") not in (SCHEMA,"insurflow-investigation-v2") or fingerprint({k:v for k,v in plan.items() if k!="evidence_id"})!=plan.get("evidence_id"):
        raise ValueError("Invalid investigation evidence")
    identity={k:plan[k] for k in ("schema","dataset_id","inputs","strategy","stress","seed","runs")}
    if plan["schema"]=="insurflow-investigation-v2":
        if plan.get("numerical_profile")!=PORTABLE:raise ValueError("Invalid numerical profile")
        identity["numerical_profile"]=plan["numerical_profile"]
        if any(s["report"].get("numerical_profile")!=PORTABLE for s in plan["scenarios"]):raise ValueError("Scenario numerical profile mismatch")
    elif "numerical_profile" in plan:raise ValueError("Legacy plan cannot declare a new profile")
    if fingerprint(identity)!=plan["plan_id"]:
        raise ValueError("Invalid investigation plan identity")

def assess(plan,text):
    check_integrity(plan)
    if plan["strategy"]=="roster_only":
        raise ValueError("Servicing pilot cannot verify a roster-only intervention")
    if not isinstance(text,str) or len(text.encode("utf-8"))>600000:
        raise ValueError("CSV exceeds 600 KB limit")
    groups={s:io.StringIO(newline="") for s in ("home","motor")}
    writers={s:csv.writer(f,lineterminator="\n") for s,f in groups.items()}
    for w in writers.values():w.writerow(PILOT_HEADER[1:])
    seen=set()
    try:
        reader=csv.reader(io.StringIO(text.removeprefix("\ufeff"),newline=""),strict=True)
        if tuple(next(reader,()))!=PILOT_HEADER:raise ValueError("Use the product-specific investigation CSV template")
        for i,row in enumerate(reader):
            if i>=5000 or len(row)!=len(PILOT_HEADER) or row[0] not in groups or row[2] in seen:
                raise ValueError("Invalid, duplicate or excessive pilot rows")
            seen.add(row[2]);writers[row[0]].writerow(row[1:])
    except csv.Error as exc:
        raise ValueError("Malformed pilot CSV") from exc
    products={}
    for s,f in groups.items():
        rows=parse_observations(f.getvalue(),plan["plan_id"])
        products[s]={"observation_fingerprint":fingerprint(rows),"observation_count":len(rows),
                     "evaluation":evaluate_pilot(rows,max_resolution_loss_pp=plan["inputs"]["gates"]["max_resolution_loss_pp"])}
    passed=all(p["evaluation"]["status"]=="benefit_demonstrated_under_assumptions" for p in products.values())
    result={"schema":"insurflow-investigation-pilot-v1","dataset_id":plan["dataset_id"],"plan_id":plan["plan_id"],
            "investment_evidence_id":plan["evidence_id"],"reason":plan["reason"],"option":plan["option"],"products":products,
            "status":"supplied_screen_met" if passed else "supplied_screen_review",
            "decision_status":"candidate_for_further_review" if passed and plan["status"]=="planning_checks_met" else "review_required",
            "limitations":["Supplied fictional observations; allocation and treatment delivery are not independently verified.",
                           "Separate home and motor checks use the recorded planning resolution-loss tolerance, 30 observations per arm and a 5 pp benefit threshold.",
                           "This does not verify workforce schedules, queue performance or expenditure. No deployment authorised."]}
    result["evidence_id"]=fingerprint(result)
    return result

def template(plan,scenario="harm"):
    check_integrity(plan)
    if scenario not in ("harm","small","safe","no_benefit"):raise ValueError("Unknown fixture")
    if plan["strategy"]=="roster_only":raise ValueError("Roster-only pilot not supported")
    f=io.StringIO(newline="");w=csv.writer(f,lineterminator="\n");w.writerow(PILOT_HEADER)
    n=10 if scenario=="small" else 500
    for product in ("home","motor"):
        for support in (0,1):
            for arm in ("control","treatment"):
                for i in range(n):
                    fallback=int(i%10<(8 if arm=="control" or scenario=="no_benefit" else 2))
                    resolved=int(not(scenario=="harm" and product=="home" and support and arm=="treatment" and i%5==0))
                    w.writerow((product,plan["plan_id"],f"SYN-{product[0].upper()}{support}{arm[0].upper()}{i:04d}",arm,support,fallback,resolved,12 if fallback else 3))
    return f.getvalue()
