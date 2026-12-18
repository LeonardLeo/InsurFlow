"""Reproducible investment plans and separately supplied synthetic pilot evidence."""
import csv
import io
import math
import re
from dataclasses import asdict, fields
from .audit import dataset_identity
from .diagnosis import REASONS
from .evidence import fingerprint, priorities
from .portfolio import joint_experiment
from .scenario import Intervention
from .staffing import Demand
from .verification import evaluate_pilot, simulate_pilot

SCHEMA="insurflow-investment-v1"
STRATEGIES=("digital_only","combined")
CSV_FIELDS=("plan_id","policy_id","arm","support_required","fallback_contact","resolved","handling_minutes")
MAX_CSV_BYTES=600000
MAX_ROWS=5000

def number(value, name, lo, hi, integer=False):
    if type(value) not in (int,float) or not math.isfinite(value) or not lo<=value<=hi:
        raise ValueError("Invalid "+name)
    if integer:
        if type(value) is not int:
            raise ValueError("Expected integer "+name)
        return value
    return float(value)

def exact_fields(obj, names, label):
    if not isinstance(obj,dict) or set(obj)!=set(names):
        raise ValueError("Invalid fields for "+label)

def normalise_plan(plan):
    exact_fields(plan,("reason","strategy","demand","intervention","current_agents",
                      "alternative_agents","servicing_share","annual_shifts","gates"),"investment plan")
    if plan["reason"] not in REASONS[:-1] or plan["strategy"] not in STRATEGIES:
        raise ValueError("Invalid reason or strategy")
    d=plan["demand"]
    exact_fields(d,[f.name for f in fields(Demand)],"demand")
    demand=Demand(contacts=number(d["contacts"],"contacts",0,5000,True),
                  shift_minutes=number(d["shift_minutes"],"shift minutes",60,1440,True),
                  handle_minutes=number(d["handle_minutes"],"handling time",.1,120),
                  patience_minutes=number(d["patience_minutes"],"patience",.1,120),
                  target_minutes=number(d["target_minutes"],"answer target",0,120),
                  hourly_cost=number(d["hourly_cost"],"hourly cost",0,500),
                  profile=d["profile"])
    i=plan["intervention"]
    exact_fields(i,[f.name for f in fields(Intervention)],"intervention")
    bounds={"reach":(0,1),"support_reach":(0,1),"success":(0,1),"extra_failure_risk":(0,1),
            "review_minutes":(0,120),"hourly_cost":(0,500),"investment":(0,10000000),
            "monthly_cost":(0,1000000),"monthly_cases":(0,10000000)}
    config=Intervention(**{k:number(i[k],k,*v,integer=(k=="monthly_cases")) for k,v in bounds.items()})
    g=plan["gates"]
    exact_fields(g,("min_service_level","max_abandonment","max_annual_cost_change"),"decision gates")
    gates={"min_service_level":number(g["min_service_level"],"service level",0,1),
           "max_abandonment":number(g["max_abandonment"],"abandonment",0,1),
           "max_annual_cost_change":number(g["max_annual_cost_change"],"annual cost change",-10000000,10000000)}
    return {"reason":plan["reason"],"strategy":plan["strategy"],"demand":asdict(demand),
            "intervention":asdict(config),"current_agents":number(plan["current_agents"],"current agents",1,200,True),
            "alternative_agents":number(plan["alternative_agents"],"alternative agents",1,200,True),
            "servicing_share":number(plan["servicing_share"],"servicing share",0,1),
            "annual_shifts":number(plan["annual_shifts"],"annual shifts",1,366,True),"gates":gates}

def build_investment_evidence(book,records,plan,seed=42,runs=30):
    p=normalise_plan(plan)
    records=list(records)
    dataset_id=dataset_identity(book,records)
    config=Intervention(**p["intervention"])
    identity={"schema":SCHEMA,"dataset_id":dataset_id,"plan":p,"seed":seed,"runs":runs}
    plan_id=fingerprint(identity)
    ranked=priorities(book,records)
    workload=next((r for r in ranked["priorities"] if r["reason"]==p["reason"]),None)
    if not workload:
        raise ValueError("No recorded cases for selected reason")
    simulation=joint_experiment(records,p["reason"],Demand(**p["demand"]),
                                p["current_agents"],p["alternative_agents"],p["servicing_share"],
                                p["annual_shifts"],runs,seed,config)
    selected=next(r for r in simulation["options"] if r["option"]==p["strategy"])
    m=selected["metrics"]
    pilot=simulate_pilot(book,records,p["reason"],seed,config=config)
    def check(metric,bound,threshold,lower):
        value=m[metric][bound] if m[metric] else None
        return {"value":value,"threshold":threshold,"bound":bound,
                "status":"insufficient" if value is None else
                "met" if (value>=threshold if lower else value<=threshold) else "review"}
    checks={"service":check("service_level","p05",p["gates"]["min_service_level"],True),
            "abandonment":check("abandonment_rate","p95",p["gates"]["max_abandonment"],False),
            "expenditure":check("annual_cost_change","p95",p["gates"]["max_annual_cost_change"],False),
            "customer_outcomes":{"status":"met" if selected["outcome_screen"]=="within_assumed_limit" else "review",
                                 "screen":selected["outcome_screen"]},
            "simulated_pilot":{"status":"met" if pilot["status"]=="benefit_demonstrated_under_assumptions" else
                               "insufficient" if pilot["status"]=="insufficient_evidence" else "review",
                               "screen":pilot["status"]}}
    status="planning_checks_require_review" if any(c["status"]=="review" for c in checks.values()) else (
        "planning_evidence_incomplete" if any(c["status"]=="insufficient" for c in checks.values()) else "simulated_checks_met")
    result={**identity,"plan_id":plan_id,"reason":p["reason"],"option":p["strategy"],"status":status,
            "workload":workload,"simulation":simulation,"selected_strategy":selected,"checks":checks,"pilot":pilot,
            "limitations":["Synthetic planning only. Conditional percentiles do not establish realised savings.",
                           "Service, abandonment and expenditure gates use the selected strategy's simulation bounds.",
                           "The pilot is generated from the same intervention assumptions, not independent observations.",
                           "Passing planning checks does not authorise deployment. Supplied pilot observations are assessed separately."]}
    result["evidence_id"]=fingerprint(result)
    return result

def parse_observations(text,plan_id):
    if not isinstance(text,str) or len(text.encode("utf-8"))>MAX_CSV_BYTES:
        raise ValueError("CSV exceeds 600 KB limit")
    if not isinstance(plan_id,str) or not re.fullmatch(r"[0-9a-f]{64}",plan_id):
        raise ValueError("Invalid plan fingerprint")
    try:
        reader=csv.DictReader(io.StringIO(text.removeprefix("\ufeff"),newline=""),strict=True)
        if tuple(reader.fieldnames or ())!=CSV_FIELDS:
            raise ValueError("CSV header must match the template exactly")
        rows=[]
        for r in reader:
            if len(rows)>=MAX_ROWS:
                raise ValueError("CSV exceeds 5000 observations")
            if None in r or any(v is None for v in r.values()):
                raise ValueError("CSV row has missing or extra columns")
            if r["plan_id"]!=plan_id:
                raise ValueError("Observation belongs to a different plan")
            if not re.fullmatch(r"SYN-[A-Z0-9]{1,24}",r["policy_id"]):
                raise ValueError("Use synthetic policy IDs only, e.g. SYN-A001")
            if r["arm"] not in ("control","treatment") or any(r[k] not in ("0","1") for k in ("support_required","fallback_contact","resolved")):
                raise ValueError("Invalid arm or binary observation")
            value=number(float(r["handling_minutes"]),"handling minutes",0,1440)
            rows.append({"policy_id":r["policy_id"],"arm":r["arm"],
                         **{k:r[k]=="1" for k in ("support_required","fallback_contact","resolved")},
                         "handling_minutes":value})
    except (csv.Error,OverflowError) as exc:
        raise ValueError("Malformed CSV") from exc
    if not rows:
        raise ValueError("CSV contains no observations")
    return sorted(rows,key=lambda r:r["policy_id"])

def assess_supplied_pilot(investment,csv_text):
    if investment.get("schema")!=SCHEMA or investment.get("plan_id")!=fingerprint(
        {k:investment[k] for k in ("schema","dataset_id","plan","seed","runs")}):
        raise ValueError("Invalid recorded investment plan")
    body={k:v for k,v in investment.items() if k!="evidence_id"}
    if fingerprint(body)!=investment.get("evidence_id"):
        raise ValueError("Recorded investment evidence integrity check failed")
    rows=parse_observations(csv_text,investment["plan_id"])
    result=evaluate_pilot(rows)
    if result["status"]=="benefit_demonstrated_under_assumptions":
        result["status"]="supplied_benefit_screen_met"
    # Independently supplied observations do not erase a failed planning gate.
    planning_checks={k:v for k,v in investment["checks"].items() if k!="simulated_pilot"}
    result["planning_status"]=investment["status"]
    result["planning_checks"]=planning_checks
    result["decision_status"]=("review_required" if result["status"]!="supplied_benefit_screen_met"
                               or any(v["status"]!="met" for v in planning_checks.values())
                               else "candidate_for_further_review")
    result["limitations"]=[s for s in result["limitations"] if not s.startswith("Handling change")]
    result["limitations"].append("Handling change uses the supplied handling minutes as provided; inclusion of review work has not been independently established.")
    result.update(schema="insurflow-supplied-pilot-v1",dataset_id=investment["dataset_id"],
                  plan_id=investment["plan_id"],investment_evidence_id=investment["evidence_id"],
                  reason=investment["reason"],option=investment["option"],
                  observation_count=len(rows),observation_fingerprint=fingerprint(rows),
                  source="supplied synthetic observations; source and allocation not independently verified")
    result["limitations"].append("No simulated treatment effects are used in this evaluation. The plan ID is a declared association, not proof of treatment delivery or randomisation. Do not upload real policy or personal data. No deployment is authorised.")
    result["evidence_id"]=fingerprint(result)
    return result

def demo_csv(plan_id,scenario="safe"):
    """Independently specified synthetic benchmark fixtures, not realistic effect forecasts."""
    if not re.fullmatch(r"[0-9a-f]{64}",plan_id) or scenario not in ("safe","harm","small","no_benefit"):
        raise ValueError("Invalid benchmark scenario")
    f=io.StringIO(newline="")
    w=csv.writer(f,lineterminator="\n");w.writerow(CSV_FIELDS)
    n=10 if scenario=="small" else 1000
    for support in (0,1):
        for arm in ("control","treatment"):
            for i in range(n):
                fallback=int(i%10 < (8 if arm=="control" or scenario=="no_benefit" else 2))
                resolved=int(not (scenario=="harm" and arm=="treatment" and support and i%5==0))
                w.writerow((plan_id,f"SYN-{support}{arm[0].upper()}{i:04d}",arm,support,fallback,resolved,12 if fallback else 3))
    return f.getvalue()
