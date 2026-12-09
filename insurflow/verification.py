"""Controlled synthetic pilot verification; not evidence of real intervention effects."""
from collections import defaultdict
from statistics import mean
import math
import random
from .diagnosis import REASONS
from .options import illustrative_options
from .linked import validate_linked

def wilson(k,n,z=1.959963984540054):
    if not n:
        return None
    p=k/n
    d=1+z*z/n
    c=(p+z*z/(2*n))/d
    h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (max(0,c-h),min(1,c+h))

def difference(a,b,key):
    """Treatment minus control; conservative interval using separate Wilson bounds."""
    na,nb=len(a),len(b)
    if not na or not nb:
        return None
    ka,kb=sum(r[key] for r in a),sum(r[key] for r in b)
    ia,ib=wilson(ka,na),wilson(kb,nb)
    return {"treatment_count":ka,"treatment_n":na,"control_count":kb,"control_n":nb,
            "treatment_rate":ka/na,"control_rate":kb/nb,"change_pp":100*(ka/na-kb/nb),
            "lower_pp":100*(ia[0]-ib[1]),"upper_pp":100*(ia[1]-ib[0])}

def evaluate_pilot(observations,min_per_arm=30,min_benefit_pp=5,max_resolution_loss_pp=2):
    if type(min_per_arm) is not int or not 1<=min_per_arm<=10000:
        raise ValueError("Invalid minimum sample")
    if any(not math.isfinite(x) or not 0<=x<=100 for x in (min_benefit_pp,max_resolution_loss_pp)):
        raise ValueError("Invalid pilot threshold")
    rows=list(observations)
    ids=set()
    for r in rows:
        if (not isinstance(r["policy_id"],str) or not r["policy_id"] or r["policy_id"] in ids
            or r["arm"] not in ("treatment","control")
            or any(type(r[k]) is not bool for k in ("support_required","fallback_contact","resolved"))
            or not math.isfinite(r["handling_minutes"]) or r["handling_minutes"]<0):
            raise ValueError("Invalid or duplicate pilot observation")
        ids.add(r["policy_id"])
    cohorts={}
    for cohort in ("all","support","other"):
        included=[r for r in rows if cohort=="all" or r["support_required"]==(cohort=="support")]
        a=[r for r in included if r["arm"]=="treatment"]
        b=[r for r in included if r["arm"]=="control"]
        cohorts[cohort]={"treatment_n":len(a),"control_n":len(b),
                         "sufficient":min(len(a),len(b))>=min_per_arm,
                         "fallback":difference(a,b,"fallback_contact"),
                         "resolution":difference(a,b,"resolved"),
                         "mean_handling_change_minutes":mean(r["handling_minutes"] for r in a)-mean(r["handling_minutes"] for r in b) if a and b else None}
    overall=cohorts["all"]
    # Explicit hierarchy: lack of evidence is not evidence of customer safety.
    if not all(c["sufficient"] for c in cohorts.values()):
        status="insufficient_evidence"
    elif any(c["resolution"]["lower_pp"] < -max_resolution_loss_pp for c in cohorts.values()):
        status="customer_outcomes_review"
    elif overall["fallback"]["upper_pp"] > -min_benefit_pp:
        status="benefit_not_demonstrated"
    else:
        status="benefit_demonstrated_under_assumptions"
    return {"status":status,"thresholds":{"min_per_arm":min_per_arm,"min_benefit_pp":min_benefit_pp,
            "max_resolution_loss_pp":max_resolution_loss_pp},"cohorts":cohorts,
            "limitations":["One observation per policy; Wilson-bound differences are conservative screening intervals, not multiplicity-adjusted inference.",
                           "Minimum sample size alone does not establish statistical power.",
                           "Customer outcome gate requires sufficient evidence in both support cohorts.",
                           "Handling change is descriptive and includes assumed review work."]}

def simulate_pilot(book,records,reason="address_lookup",seed=42,config=None,
                   min_per_arm=30,min_benefit_pp=5,max_resolution_loss_pp=2):
    if reason not in REASONS[:-1]:
        raise ValueError("Choose a known recorded failure category")
    config=config or illustrative_options()["digital_repair"]
    if config.review_minutes>120:
        raise ValueError("Review time exceeds prototype limit")
    cases=validate_linked(book,records)
    # Select the earliest eligible case per policy before assignment.
    eligible={}
    for events in sorted(cases.values(),key=lambda es:(es[0]["timestamp"],es[0]["case_id"])):
        if any(r["activity"]=="digital_incomplete" and r["failure_reason"]==reason for r in events):
            eligible.setdefault(events[0]["policy_id"],events)
    rng=random.Random(seed+401)
    groups=defaultdict(list)
    for p,events in sorted(eligible.items()):
        groups[events[0]["support_required"]].append((p,events))
    observations=[]
    expected=[]
    for support,items in sorted(groups.items()):
        rng.shuffle(items)
        start=rng.randrange(2)
        for i,(p,events) in enumerate(items):
            treated=(i+start)%2==0
            reach=config.support_reach if support else config.reach
            attempt=treated and rng.random()<reach
            diverted=attempt and rng.random()<config.success
            resolved=events[-1]["activity"]=="resolved"
            loss=diverted and resolved and rng.random()<config.extra_failure_risk
            minutes=sum(r["duration_minutes"] for r in events if r["activity"]=="contact_received")
            observations.append({"policy_id":p,"arm":"treatment" if treated else "control",
                                 "support_required":support,"fallback_contact":not diverted,
                                 "resolved":resolved and not loss,
                                 "handling_minutes":(0 if diverted else minutes)+(config.review_minutes if attempt else 0)})
            if treated:
                expected.append(reach*config.success)
    result=evaluate_pilot(observations,min_per_arm,min_benefit_pp,max_resolution_loss_pp)
    result.update(reason=reason,eligible_policies=len(eligible),seed=seed,
                  expected_treatment_diversion_rate=mean(expected) if expected else None,
                  source="synthetic controlled pilot, not a completed real deployment")
    result["limitations"].extend(["Eligibility is a recorded failure with a fallback contact, selected before random allocation; control fallback is therefore 100%.",
                                  "Allocation is stratified by support cohort with one case per policy; no customer-level spillovers are modelled.",
                                  "Treatment effects are simulated from the same assumptions used in planning, not independently observed real benefits."])
    return result
