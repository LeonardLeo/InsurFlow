"""Bounded search over shift and break alternatives; independent holdout screening."""
from copy import deepcopy
import math
from .workforce import teams
from .investigation import build
from .numerics import LEGACY,PORTABLE,arrival_engine
from .evidence import fingerprint

def candidates(proposal,flex_limit=1,offsets=(-30,0,30)):
    """Change one team at a time; preserve shift and break lengths, cap headcount."""
    teams(proposal)
    if type(flex_limit) is not int or not 0<=flex_limit<=2 or not isinstance(offsets,(list,tuple)) or not offsets or len(offsets)>3 or len(set(offsets))!=len(offsets) or any(type(v) is not int or v not in (-60,-30,0,30,60) for v in offsets):
        raise ValueError("Invalid search neighbourhood")
    result=[("original proposal",deepcopy(proposal))]
    seen={fingerprint(proposal)}
    def add(name,rows):
        try:teams(rows)
        except ValueError:return
        key=fingerprint(rows)
        if key not in seen:
            seen.add(key);result.append((name,rows))
    for i,t in enumerate(proposal):
        for offset in offsets:
            if not offset:continue
            rows=deepcopy(proposal)
            rows[i]["break_start"]+=offset;rows[i]["break_end"]+=offset
            if t["break_start"]!=t["break_end"]:
                add(f"team {i+1}: break {offset:+d} min",rows)
            rows=deepcopy(proposal)
            for k in ("start","end","break_start","break_end"):
                rows[i][k]+=offset
            add(f"team {i+1}: shift {offset:+d} min",rows)
        if t["skill"]=="flex":
            for delta in range(-flex_limit,flex_limit+1):
                if not delta:continue
                rows=deepcopy(proposal);rows[i]["count"]+=delta
                add(f"team {i+1}: flexible agents {delta:+d}",rows)
    return result

def search(book,records,inputs,strategy="combined",stress=.2,budget=6,seed=42,runs=10,*,numerical_profile=PORTABLE):
    arrival_engine(numerical_profile)
    if strategy not in ("roster_only","combined") or type(budget) is not int or not 2<=budget<=12 or type(seed) is not int or type(runs) is not int or not 10<=runs<=20:
        raise ValueError("Invalid roster search parameters")
    if not isinstance(inputs,dict) or not isinstance(inputs.get("proposal"),list):
        raise ValueError("A proposed roster is required")
    if type(inputs.get("demand",{}).get("contacts")) is not int or not 0<=inputs["demand"]["contacts"]<=800:
        raise ValueError("Search accepts up to 800 baseline daily contacts")
    records=list(records)
    variants=candidates(inputs["proposal"])
    # Spread the limited budget across the deterministic ordered neighbourhood.
    n=min(budget,len(variants))
    indices=[round(i*(len(variants)-1)/(n-1)) for i in range(n)] if n>1 else [0]
    reports=[]
    for index in indices:
        name,roster=variants[index];x=deepcopy(inputs);x["proposal"]=roster
        report=build(book,records,x,strategy,stress,runs=runs,seed=seed,numerical_profile=numerical_profile)
        failed=sum(v["status"]!="met" for s in report["checks"] for v in s["checks"].values())
        costs=[];services=[];abandonment=[]
        for s in report["scenarios"]:
            m=next(o["metrics"] for o in s["report"]["options"] if o["option"]==strategy)
            costs.append(m["annual_cost_change"]["p95"])
            services.append(m["service_level"]["p05"] if m["service_level"] else None)
            abandonment.append(m["abandonment_rate"]["p95"] if m["abandonment_rate"] else None)
        reports.append({"name":name,"proposal":roster,"plan_id":report["plan_id"],"evidence_id":report["evidence_id"],"checks_failed":failed,
                        "worst_cost_change":max(costs),"worst_service":min(services) if None not in services else None,
                        "worst_abandonment":max(abandonment) if None not in abandonment else None})
    feasible=[r for r in reports if not r["checks_failed"]]
    chosen=min(feasible,key=lambda r:(r["worst_cost_change"],r["name"])) if feasible else None
    holdout=None
    if chosen:
        x=deepcopy(inputs);x["proposal"]=chosen["proposal"]
        # Separate seed stream; the search does not retry alternative candidates after holdout failure.
        holdout=build(book,records,x,strategy,stress,runs=20,seed=seed+1000000,numerical_profile=numerical_profile)
    status="no_feasible_candidate" if chosen is None else "holdout_review_required" if holdout["status"]!="planning_checks_met" else "candidate_for_further_review"
    result={"schema":"insurflow-roster-search-v1","dataset_id":report["dataset_id"],"inputs":inputs,"strategy":strategy,"stress":stress,
            "seed":seed,"runs":runs,"neighbourhood_size":len(variants),"evaluated":len(reports),"candidates":reports,
            "selected":chosen,"holdout":holdout,"status":status,
            "limitations":["One-team changes to proposed shifts and breaks, plus bounded flexible headcount changes; not exhaustive or global optimisation.",
                           "Search uses the same simulation seeds across candidates. A selected feasible candidate must pass an additional 20-run holdout seed stream.",
                           "Holdout is independent simulated randomness, not independent operational evidence. No substitution after a failed holdout.",
                           "No labour compliance, live scheduling or deployment approval. Candidate search retains summary and fingerprints; full planning evidence is reproducible from the retained inputs."]}
    if numerical_profile!=LEGACY:
        result["schema"]="insurflow-roster-search-v2"
        result["numerical_profile"]=numerical_profile
    result["search_id"]=fingerprint(result)
    return result
