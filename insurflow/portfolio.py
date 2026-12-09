"""Joint decision experiment: digital diversion and staffing on a shared demand baseline."""
from dataclasses import fields, asdict
from statistics import mean
import math
import random
from .model import Event
from .diagnosis import diagnose, REASONS
from .scenario import prepare, trial
from .options import illustrative_options
from .staffing import Demand, arrivals, simulate, percentile

def summary(values):
    v=[x for x in values if x is not None]
    return {"mean":mean(v),"p05":percentile(v,.05),"p95":percentile(v,.95),"valid_runs":len(v)} if v else None

def joint_experiment(records, reason, demand=Demand(), current_agents=10,
                     alternative_agents=8, servicing_share=.5, shifts=250,
                     runs=30, seed=42, intervention=None):
    if reason not in REASONS[:-1]:
        raise ValueError("Choose a known failure category")
    if not math.isfinite(servicing_share) or not 0<=servicing_share<=1:
        raise ValueError("Servicing contact share must be 0..1")
    if type(shifts) is not int or not 1<=shifts<=366:
        raise ValueError("Annual shifts must be 1..366")
    if type(runs) is not int or not 1<=runs<=100:
        raise ValueError("Runs must be 1..100")
    records=list(records)
    diagnose(records)
    events=[Event(**{f.name:r[f.name] for f in fields(Event)}) for r in records]
    first={}
    for r in sorted(records,key=lambda r:(r["timestamp"],r["event_id"])):
        if r["activity"]=="digital_incomplete":
            first.setdefault(r["case_id"],r.get("failure_reason"))
    web={e.case_id for e in events if e.activity=="request_received" and e.channel=="web"}
    eligible={c for c,v in first.items() if v==reason}&web
    contact_cases={e.case_id for e in events if e.activity=="contact_received" or (e.activity=="request_received" and e.channel=="phone")}
    eligible &= contact_cases
    if not contact_cases or not eligible:
        raise ValueError("No eligible servicing contacts")
    rows=prepare(events,eligible)
    config=intervention or illustrative_options()["digital_repair"]
    if config.investment>10_000_000 or config.monthly_cost>1_000_000 or config.review_minutes>120:
        raise ValueError("Intervention cost or review time exceeds prototype limits")
    configs=[("current",current_agents,False),("staffing_only",alternative_agents,False),
             ("digital_only",current_agents,True),("combined",alternative_agents,True)]
    samples={name:[] for name,_,_ in configs}
    for i in range(runs):
        observed=trial(rows,config,seed+i)
        avoided=observed["all"]["avoided_contacts"]
        # One recorded phone start or fallback contact per case in the current generator.
        # Transfer this conditional fraction only to the declared servicing share of the queue.
        reduction=servicing_share*avoided/len(contact_cases)
        rng=random.Random(seed+100000+i)
        all_events=arrivals(demand,seed+200000+i)
        reduced=[e for e in all_events if rng.random()>=reduction]
        removed=len(all_events)-len(reduced)
        # Review time is not part of the phone queue; cost it separately, never monetise
        # released handling capacity on top of the staffing expenditure comparison.
        attempted_review=0.0
        arng=random.Random(seed+i)
        for support,fallback,_,_,_ in rows:
            u,v,w=(arng.random() for _ in range(3))
            if fallback and u<(config.support_reach if support else config.reach):
                attempted_review+=config.review_minutes
        review_cost=(attempted_review/len(contact_cases))*servicing_share*demand.contacts/60*demand.hourly_cost*shifts
        base=simulate(all_events,current_agents,demand)
        for name,agents,digital in configs:
            result=simulate(reduced if digital else all_events,agents,demand)
            cost=result["staff_cost"]*shifts+(config.investment+12*config.monthly_cost+review_cost if digital else 0)
            row={"offered":result["offered"],"contacts_diverted":removed if digital else 0,
                 "service_level":result["service_level"],"abandonment_rate":result["abandonment_rate"],
                 "mean_wait_minutes":result["mean_served_wait_minutes"],"annual_cost":cost,
                 "annual_cost_change":cost-base["staff_cost"]*shifts,
                 "resolution_change_pp":observed["all"]["resolution_change_pp"] if digital else 0,
                 "support_resolution_change_pp":observed["support"]["resolution_change_pp"] if digital else (0 if observed["support"]["cases"] else None),
                 "other_resolution_change_pp":observed["other"]["resolution_change_pp"] if digital else (0 if observed["other"]["cases"] else None)}
            samples[name].append(row)
    options=[]
    for name,agents,digital in configs:
        metrics={k:summary([r[k] for r in samples[name]]) for k in samples[name][0]}
        outcomes=[metrics[k] for k in ("resolution_change_pp","support_resolution_change_pp","other_resolution_change_pp")]
        screen="insufficient_evidence" if any(v is None for v in outcomes) else "review_required" if any(v["p05"]<-.1 for v in outcomes) else "within_assumed_limit"
        options.append({"option":name,"agents":agents,"digital":digital,"metrics":metrics,"outcome_screen":screen})
    return {"reason":reason,"servicing_contacts_in_sample":len(contact_cases),"eligible_cases":len(eligible),
            "servicing_share":servicing_share,"annual_shifts":shifts,"runs":runs,"options":options,
            "demand":asdict(demand),"intervention":asdict(config),
            "limitations":["Separate fictional servicing and queue populations; the declared servicing share links them through an assumed transfer rate.",
                           "One contact per represented case; repeat calls are not modelled.",
                           "Review work is costed separately; released capacity is not added as cash savings.",
                           "Annual costs extrapolate one representative shift; not a staffing forecast.",
                           "Resolution effects refer to the servicing sample, not all queue customers.",
                           "Outcome screen is an illustrative 0.1 percentage-point tolerance, not regulatory approval."]}
