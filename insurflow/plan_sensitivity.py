"""Replay a recorded scenario under alternative queue assumptions, without rewriting evidence."""
from math import exp,expm1
from statistics import NormalDist
from .connected_workforce import experiment
from .investigation import check_integrity
from .routing_sensitivity import dispatch
from .workforce import generate,simulate
from .numerics import LEGACY,PORTABLE,LOGNORMAL_PROFILE,arrival_engine,portable_lognormal_arrivals
from .audit import dataset_identity
from .evidence import fingerprint

def lognormal_arrivals(demand,seed,*,base_engine=generate):
    """Transform original exponential durations using common uniforms.
    Arrival timestamps, product, contact identity and patience stay identical.
    """
    normal=NormalDist()
    result=[]
    for at,identifier,skill,duration,patience in base_engine(demand,seed):
        mean=demand[skill+"_handle"]
        u=min(1-1e-15,max(1e-15,-expm1(-duration/mean)))
        result.append((at,identifier,skill,mean*exp(normal.inv_cdf(u)-.5),patience))
    return result

def assess_sensitivity(book,records,plan,scenario="base"):
    check_integrity(plan)
    if scenario not in ("base","compound_pressure"):raise ValueError("Choose base or compound pressure")
    records=list(records)
    if dataset_identity(book,records)!=plan["dataset_id"]:raise ValueError("Recorded dataset differs from active source")
    reference=next(s["report"] for s in plan["scenarios"] if s["name"]==scenario)
    if reference["demand"]["contacts"]>800 or reference["runs"]>20:
        raise ValueError("Sensitivity limited to 800 daily contacts and 20 runs per variant")
    keys=("demand","baseline","proposal","reason","intervention","servicing_share","annual_shifts","gates","runs","seed")
    inputs={k:reference[k] for k in keys}
    profile=reference.get("numerical_profile",LEGACY)
    if profile!=LEGACY:inputs["numerical_profile"]=profile
    base_engine=arrival_engine(profile)
    if reference["report_id"]!=fingerprint({k:v for k,v in reference.items() if k!="report_id"}):
        raise ValueError("Invalid original scenario fingerprint")
    replay=experiment(book,records,**inputs)
    if replay!=reference:raise ValueError("Original model replay differs; historical sensitivity not available")
    strategy=plan["strategy"]
    original=next(o for o in reference["options"] if o["option"]==strategy)
    variants=[]
    lognormal_engine=portable_lognormal_arrivals if profile==PORTABLE else lambda d,s:lognormal_arrivals(d,s,base_engine=base_engine)
    for distribution,arrivals in (("exponential",base_engine),("lognormal",lognormal_engine)):
        for routing,engine in (("reservation",simulate),("fcfs",dispatch),("home_priority",lambda e,r,d:dispatch(e,r,d,"home_priority"))):
            report=reference if distribution=="exponential" and routing=="reservation" else experiment(book,records,**inputs,_arrivals=arrivals,_queue_engine=engine)
            selected=next(o for o in report["options"] if o["option"]==strategy)
            current=next(o for o in report["options"] if o["option"]=="current")
            checks=selected["checks"]
            changed=[k for k,v in checks.items() if v["status"]!=original["checks"][k]["status"]]
            failed=[k for k,v in checks.items() if v["status"]!="met"]
            # The calculation report's standard schema is internal here; the
            # outer result explicitly binds the alternative model parameters.
            variants.append({"distribution":distribution,"routing":routing,
                             "calculation_id":report["report_id"],"selected":selected,"current":current,
                             "changed_checks":changed,"unmet_checks":failed})
    result={"schema":"insurflow-plan-sensitivity-v1","dataset_id":plan["dataset_id"],"plan_id":plan["plan_id"],
            "investment_evidence_id":plan["evidence_id"],"scenario":scenario,"strategy":strategy,
            "reference_report_id":reference["report_id"],"reference_replayed":True,
            "inputs":inputs,"variants":variants,
            "status":"sensitivity_review_required" if any(v["unmet_checks"] for v in variants) else "modelled_checks_met",
            "limitations":["Replays the recorded scenario using the original servicing transfers, seeds, technology costs and decision gates.",
                           "Each variant has its own current-operation comparator. Lognormal handling uses log-scale sigma 1; arrival and patience draws remain fixed.",
                           "Home-priority dispatch is a hypothetical stress case, not a proposed policy. These are not independent operational observations.",
                           "A preview is supplementary evidence. Recording it retains the original plan and makes prior reviews historical; it cannot establish deployment readiness."]}
    if profile==PORTABLE:
        result["schema"]="insurflow-plan-sensitivity-v2"
        result["lognormal_profile"]=LOGNORMAL_PROFILE
        result["limitations"].append("Portable lognormal handling uses a fixed decimal rational inverse-normal approximation and original uniform draws; this is a versioned approximation, not an exact inverse CDF.")
    result["report_id"]=fingerprint(result)
    return result
