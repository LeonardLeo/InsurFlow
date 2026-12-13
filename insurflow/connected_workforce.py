"""Link synthetic product-specific digital diversion to paired intraday rosters."""
from dataclasses import asdict,fields
import math
import random
from .linked import validate_linked
from .diagnosis import REASONS
from .model import Event
from .scenario import Intervention,prepare,TrialPopulation
from .numerics import LEGACY,PORTABLE,arrival_engine
from .workforce import SKILLS,demand_from,teams,generate,simulate,summary
from .audit import dataset_identity
from .evidence import fingerprint

def _prepare_rows(cases, reason):
    rows={}; contacts={}; eligible={}
    for skill in SKILLS:
        group={k:v for k,v in cases.items() if v[0]["product"]==skill}
        contacts[skill]=sum(v[0]["channel"]=="phone" or any(e["activity"]=="contact_received" for e in v) for v in group.values())
        ids={k for k,v in group.items() if any(e["activity"]=="digital_incomplete" and e["failure_reason"]==reason for e in v) and any(e["activity"]=="contact_received" for e in v)}
        eligible[skill]=len(ids)
        if not group or not contacts[skill]:
            raise ValueError("Insufficient linked contact evidence for "+skill)
        rows[skill]=TrialPopulation(prepare([Event(**{f.name:e[f.name] for f in fields(Event)}) for v in group.values() for e in v],ids))
    if not sum(eligible.values()):
        raise ValueError("No eligible linked fallback cases")
    return rows, contacts, eligible

def prepare_population(book, records, reason):
    """Build a private context for one fixed-source multi-scenario investigation."""
    cases = validate_linked(book, records)
    rows, contacts, eligible = _prepare_rows(cases, reason)
    return reason, dataset_identity(book, records), rows, contacts, eligible

def experiment(book,records,demand,baseline,proposal,reason,intervention,servicing_share,
               annual_shifts,gates,runs=20,seed=42,*,numerical_profile=LEGACY,_arrivals=None,_queue_engine=simulate,_prepared=None):
    engine=arrival_engine(numerical_profile)
    _arrivals=engine if _arrivals is None else _arrivals
    if _prepared is None:
        records=list(records)
        cases=validate_linked(book,records)
    else:
        cases=None
    d=demand_from(demand)
    rosters={"baseline":teams(baseline),"proposal":teams(proposal)}
    if reason not in REASONS[:-1]:
        raise ValueError("Choose a known failure reason")
    if not isinstance(intervention,dict) or set(intervention)!=set(Intervention.__dataclass_fields__):
        raise ValueError("Specify all intervention assumptions")
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in intervention.values()):
        raise ValueError("Invalid intervention values")
    cfg=Intervention(**intervention)
    if cfg.investment>10000000 or cfg.monthly_cost>1000000 or cfg.review_minutes>120:
        raise ValueError("Intervention exceeds prototype bounds")
    if not isinstance(servicing_share,dict) or set(servicing_share)!=set(SKILLS) or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in servicing_share.values()):
        raise ValueError("Specify a servicing share for both products")
    if type(annual_shifts) is not int or not 1<=annual_shifts<=366 or type(runs) is not int or not 10<=runs<=40 or type(seed) is not int:
        raise ValueError("Invalid annual shifts, runs or seed")
    limits={"min_service":(0,1),"max_abandonment":(0,1),"max_annual_cost_change":(-100000000,100000000),
            "max_missed_break_minutes":(0,4800),"max_resolution_loss_pp":(0,100)}
    if not isinstance(gates,dict) or set(gates)!=set(limits):
        raise ValueError("Invalid decision gates")
    for k,(lo,hi) in limits.items():
        if type(gates[k]) not in (int,float) or not math.isfinite(gates[k]) or not lo<=gates[k]<=hi:
            raise ValueError("Invalid gate "+k)
    if _prepared is None:
        rows, contacts, eligible = _prepare_rows(cases, reason)
        identity = dataset_identity(book,records)
    else:
        prepared_reason, identity, rows, contacts, eligible = _prepared
        if prepared_reason != reason:
            raise ValueError("Prepared case reason differs")
    names=("current","roster_only","digital_only","combined")
    samples={name:[] for name in names}
    transfers=[]
    for i in range(runs):
        observed={}; attempted={}; rates={}
        for j,skill in enumerate(SKILLS):
            s=seed+10000*j+i
            result, attempted[skill]=rows[skill].run(cfg,s)
            observed[skill]=result
            rates[skill]=servicing_share[skill]*result["all"]["avoided_contacts"]/contacts[skill]
        full=_arrivals(d,seed+200000+i)
        rng=random.Random(seed+400000+i)
        reduced=[e for e in full if rng.random()>=rates[e[2]]]
        offered={s:sum(e[2]==s for e in full) for s in SKILLS}
        diverted={s:offered[s]-sum(e[2]==s for e in reduced) for s in SKILLS}
        review_minutes=sum(attempted[s]/contacts[s]*servicing_share[s]*offered[s]*cfg.review_minutes for s in SKILLS)
        review_cost=review_minutes*d["hourly_cost"]/60*annual_shifts
        baseline_result=_queue_engine(full,rosters["baseline"],d)
        base_cost=baseline_result["overall"]["staff_cost"]*annual_shifts
        transfers.append({s:rates[s] for s in SKILLS})
        for name in names:
            digital=name in ("digital_only","combined")
            roster=rosters["proposal"] if name in ("roster_only","combined") else rosters["baseline"]
            r=_queue_engine(reduced if digital else full,roster,d)
            cost=r["overall"]["staff_cost"]*annual_shifts+(cfg.investment+cfg.monthly_cost*12+review_cost if digital else 0)
            row={"annual_cost":cost,"annual_cost_change":cost-base_cost,
                 "annual_review_cost":review_cost if digital else 0,
                 "diverted":sum(diverted.values()) if digital else 0,
                 "original_offered":len(full),"queue_offered":r["overall"]["offered"],
                 "missed_break_minutes":r["overall"]["missed_break_minutes"],
                 "service_level":r["overall"]["service_level"],"abandonment_rate":r["overall"]["abandonment_rate"]}
            for s in SKILLS:
                row[s+"_service_level"]=r["skills"][s]["service_level"]
                row[s+"_abandonment_rate"]=r["skills"][s]["abandonment_rate"]
                row[s+"_diverted"]=diverted[s] if digital else 0
                for cohort in ("all","support","other"):
                    value=observed[s][cohort]["resolution_change_pp"]
                    row[s+"_"+cohort+"_resolution_change_pp"]=value if digital or value is None else 0
            samples[name].append(row)
    options=[]
    for name in names:
        m=summary(samples[name]);checks={}
        def check(key,metric,bound,gate,lower=False):
            v=m[metric][bound] if m[metric] and m[metric]["valid_runs"]==runs else None
            threshold=-gates[gate] if gate=="max_resolution_loss_pp" else gates[gate]
            checks[key]={"value":v,"threshold":threshold,"status":"insufficient" if v is None else "met" if (v>=threshold if lower else v<=threshold) else "review"}
        for prefix in ("","home_","motor_"):
            check(prefix+"service",prefix+"service_level","p05","min_service",True)
            check(prefix+"abandonment",prefix+"abandonment_rate","p95","max_abandonment")
        check("cost","annual_cost_change","p95","max_annual_cost_change")
        check("breaks","missed_break_minutes","p95","max_missed_break_minutes")
        for s in SKILLS:
            for cohort in ("all","support","other"):
                key=s+"_"+cohort+"_resolution_change_pp"
                check(key,key,"p05","max_resolution_loss_pp",True)
        options.append({"option":name,"metrics":m,"checks":checks,
                        "status":"candidate_for_further_review" if all(v["status"]=="met" for v in checks.values()) else "review_required"})
    report={"schema":"insurflow-connected-workforce-v1","dataset_id":identity,
            "reason":reason,"demand":d,"baseline":baseline,"proposal":proposal,"intervention":asdict(cfg),
            "servicing_share":servicing_share,"annual_shifts":annual_shifts,"gates":gates,"runs":runs,"seed":seed,
            "linked_contact_counts":contacts,"eligible_case_counts":eligible,"transfer_rates":summary(transfers),"options":options,
            "limitations":["Separate synthetic servicing cases and queue arrivals. Product-specific transfer rates are assumptions, not learned causal effects.",
                           "Removed queue contacts are not automatically counted as resolved or answered. Queue service denominators exclude diversions; resolution safeguards refer to linked cases.",
                           "Review work is costed separately using the workforce hourly cost; capacity value is not added to expenditure savings.",
                           "Annual expenditure extrapolates representative days. No real staffing, pricing or deployment recommendation.",
                           "This is a four-arm comparison, not a global roster optimiser. Conditional percentiles are not real-world confidence intervals."]}
    if numerical_profile!=LEGACY:report["numerical_profile"]=numerical_profile
    report["report_id"]=fingerprint(report)
    return report

def example_inputs():
    roster=[dict(skill=s,count=n,start=0,end=480,break_start=180,break_end=210) for s,n in (("home",6),("motor",4),("flex",3))]
    proposal=[dict(t) for t in roster]
    proposal[1].update(break_start=210,break_end=240)
    proposal[2].update(break_start=240,break_end=270)
    return dict(demand=dict(contacts=480,profile="morning_peak",home_share=.6,home_handle=12,motor_handle=8,patience=8,target=2,hourly_cost=20),
                baseline=roster,proposal=proposal,reason="address_lookup",intervention=asdict(Intervention()),
                servicing_share={"home":.5,"motor":.5},annual_shifts=250,
                gates=dict(min_service=.8,max_abandonment=.1,max_annual_cost_change=0,max_missed_break_minutes=30,max_resolution_loss_pp=.1))
