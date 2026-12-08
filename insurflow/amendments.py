"""Explicit fictional contract versions and earned-premium adjustments.

Source adjustments record a kind and status, not actual contractual values.
This module projects declared example values without modifying source records.
"""
from collections import defaultdict
from datetime import date
from fractions import Fraction
from .lifecycle import validate_book

SCHEMA="insurflow-contract-projection-v1"
FIELDS=("annual_premium_pence","excess_pence","cover_limit_pence","risk_zone","contact_channel")

def rounded_pence(value):
    """Round an exact rational to nearest penny, halves away from zero."""
    sign=-1 if value<0 else 1
    n,d=abs(value).as_integer_ratio()
    return sign*((2*n+d)//(2*d))

def state_valid(state):
    if not isinstance(state,dict) or set(state)!=set(FIELDS):
        raise ValueError("Invalid contract state fields")
    for k in FIELDS[:3]:
        if type(state[k]) is not int or not 0<=state[k]<=100000000000:
            raise ValueError("Invalid monetary contract field: "+k)
    if state["annual_premium_pence"]>100000000 or state["cover_limit_pence"]<=0 or state["excess_pence"]>state["cover_limit_pence"]:
        raise ValueError("Invalid premium, excess or cover limit")
    if state["risk_zone"] not in ("A","B","C") or state["contact_channel"] not in ("email","phone","post"):
        raise ValueError("Invalid fictional risk or contact classification")

def baseline(policy):
    state={"annual_premium_pence":policy["annual_premium_pence"],"excess_pence":25000,
           "cover_limit_pence":50000000 if policy["product"]=="home" else 3000000,
           "risk_zone":"A","contact_channel":"email"}
    state_valid(state)
    return state

def version_contract(policy,initial,amendments):
    """Apply explicit complete replacement values to a non-overlapping term."""
    state_valid(initial)
    if initial["annual_premium_pence"]!=policy["annual_premium_pence"]:
        raise ValueError("Initial premium must match source policy")
    start,end,scheduled=(date.fromisoformat(policy[k]) for k in ("start","end","scheduled_end"))
    if not start<end<=scheduled:
        raise ValueError("Invalid term dates")
    span=(scheduled-start).days
    seen=set()
    groups=defaultdict(list)
    for a in amendments:
        if set(a)!={"id","date","changes"} or not isinstance(a["id"],str) or not a["id"] or a["id"] in seen:
            raise ValueError("Invalid or duplicate amendment")
        seen.add(a["id"])
        when=date.fromisoformat(a["date"])
        if not start<=when<end:
            raise ValueError("Amendment outside cover period")
        if not isinstance(a["changes"],dict) or not a["changes"] or set(a["changes"])-set(FIELDS):
            raise ValueError("Invalid amendment fields")
        groups[when].append(a)
    # Same-day source changes lack intraday order. Reject conflicting fields,
    # and combine disjoint changes in one effective-date version.
    dates=sorted({start,*groups})
    state=dict(initial)
    versions=[]
    adjustments=[]
    exact_delta=Fraction(0)
    for i,when in enumerate(dates):
        before=dict(state)
        touched=set()
        ids=[]
        for a in sorted(groups[when],key=lambda x:x["id"]):
            if touched & set(a["changes"]):
                raise ValueError("Conflicting same-day amendment fields")
            touched.update(a["changes"])
            state.update(a["changes"])
            ids.append(a["id"])
        state_valid(state)
        if ids:
            delta=Fraction((state["annual_premium_pence"]-before["annual_premium_pence"])*(end-when).days,span)
            old_rounded=rounded_pence(exact_delta)
            exact_delta+=delta
            adjustments.append({"effective_date":str(when),"amendment_ids":ids,
                "before":before,"after":dict(state),"remaining_covered_days":(end-when).days,
                "adjustment_pence":rounded_pence(exact_delta)-old_rounded})
        until=dates[i+1] if i+1<len(dates) else end
        versions.append({"version":i+1,"effective_from":str(when),"effective_to":str(until),
                         "amendment_ids":ids,"state":dict(state),"covered_days":(until-when).days})
    base_exact=Fraction(initial["annual_premium_pence"]*(end-start).days,span)
    base_pence=rounded_pence(base_exact)
    final_exact=sum((Fraction(v["state"]["annual_premium_pence"]*v["covered_days"],span) for v in versions),Fraction(0))
    if final_exact!=base_exact+exact_delta:
        raise AssertionError("Premium time allocation does not reconcile")
    earned=rounded_pence(final_exact)
    # Allocate at most one penny of independent rounding difference to the final
    # adjustment. This guarantees exact signed reconciliation.
    if adjustments:
        adjustments[-1]["adjustment_pence"]+=earned-base_pence-sum(a["adjustment_pence"] for a in adjustments)
    return {"policy_id":policy["id"],"schema":SCHEMA,"initial":dict(initial),"versions":versions,
            "adjustments":adjustments,"base_earned_pence":base_pence,"amended_earned_pence":earned,
            "net_adjustment_pence":earned-base_pence,"covered_days":(end-start).days,"scheduled_days":span,
            "limitations":["Contract states are fictional modelling inputs, not reconstructed historical cover.",
                           "Daily pro-rata earned premium only; no tax, fees, instalment rescheduling or refund execution.",
                           "The source ledger is unchanged; this projection is a separate sensitivity to contractual changes."]}

def state_on(report,when):
    target=date.fromisoformat(when)
    for v in report["versions"]:
        if date.fromisoformat(v["effective_from"])<=target<date.fromisoformat(v["effective_to"]):
            return dict(v["state"])
    raise ValueError("Date outside policy coverage")

def projected_contract(policy,source_adjustments):
    initial=baseline(policy)
    changes=[]
    for a in source_adjustments:
        if a["policy_id"]!=policy["id"]:
            raise ValueError("Adjustment ownership mismatch")
        if a["status"]!="completed":
            continue
        kind=a["kind"]
        if kind=="address":
            values={"risk_zone":"B","annual_premium_pence":rounded_pence(Fraction(initial["annual_premium_pence"]*110,100))}
        elif kind=="cover_change":
            values={"cover_limit_pence":initial["cover_limit_pence"]*2,
                    "excess_pence":initial["excess_pence"]+10000,
                    "annual_premium_pence":rounded_pence(Fraction(initial["annual_premium_pence"]*115,100))}
        elif kind=="contact_details":
            values={"contact_channel":"phone"}
        else:
            raise ValueError("Unknown adjustment kind")
        changes.append({"id":a["id"],"date":a["date"],"changes":values})
    return version_contract(policy,initial,changes)

def portfolio_projection(book):
    validate_book(book)
    by_policy=defaultdict(list)
    for a in book["adjustments"]:
        by_policy[a["policy_id"]].append(a)
    reports=[projected_contract(p,by_policy[p["id"]]) for p in book["policies"]]
    totals={"policies":len(reports),"amended_policies":sum(bool(r["adjustments"]) for r in reports),
            "versions":sum(len(r["versions"]) for r in reports),
            "base_earned_pence":sum(r["base_earned_pence"] for r in reports),
            "amended_earned_pence":sum(r["amended_earned_pence"] for r in reports),
            "net_adjustment_pence":sum(r["net_adjustment_pence"] for r in reports)}
    return {"totals":totals,"reports":reports,"limitations":["Portfolio uses illustrative cover, excess, contact and risk values.",
             "Address changes assume a 10% premium increase; cover changes assume 15%. These are not pricing rules.",
             "Original billing amounts and receipts remain unchanged. Earned-premium projections exclude successor terms."]}
