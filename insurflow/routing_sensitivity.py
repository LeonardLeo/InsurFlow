"""Alternative event-time dispatch and distribution sensitivity, synthetic only."""
import argparse
from collections import defaultdict
import heapq
import json
import math
from pathlib import Path
import random
from statistics import NormalDist,mean
from .staffing import Demand,arrival_minute
from .workforce import SKILLS,HORIZON,teams,demand_from,simulate,summary
from .connected_workforce import example_inputs
from .evidence import fingerprint

def dispatch(events,roster,d,policy="fcfs"):
    """Dispatch only at event time; do not reserve future compatible starts."""
    if policy not in ("fcfs","home_priority"):raise ValueError("Unknown dispatch policy")
    events=sorted(events)
    if len({e[1] for e in events})!=len(events):raise ValueError("Duplicate contact identity")
    for at,_,skill,duration,patience in events:
        if skill not in SKILLS or any(not math.isfinite(v) for v in (at,duration,patience)) or not 0<=at<HORIZON or duration<=0 or patience<0:
            raise ValueError("Invalid contact")
    agents=[{"team":t,"free":t.start} for t in roster for _ in range(t.count)]
    times=list({0,HORIZON,*[e[0] for e in events],*[v for t in roster for v in (t.start,t.end,t.break_start,t.break_end)]})
    heapq.heapify(times)
    waiting=[];i=0;assigned=[]
    while times:
        now=heapq.heappop(times)
        while times and times[0]==now:heapq.heappop(times)
        if now>=HORIZON:break
        while i<len(events) and events[i][0]<=now:
            waiting.append(events[i]);i+=1
        waiting=[e for e in waiting if now-e[0]<=e[4]]
        available=[j for j,a in enumerate(agents) if a["free"]<=now and a["team"].start<=now<a["team"].end
                   and not a["team"].break_start<=now<a["team"].break_end]
        # Dedicated workers are dispatched before flexible workers at the same instant.
        available.sort(key=lambda j:(agents[j]["team"].skill=="flex",j))
        for j in available:
            t=agents[j]["team"]
            candidates=[(k,e) for k,e in enumerate(waiting) if t.skill in (e[2],"flex")]
            if not candidates:continue
            def order(item):
                _,e=item
                return ((e[2]!="home") if policy=="home_priority" and t.skill=="flex" else False,e[0],e[1])
            k,e=min(candidates,key=order);waiting.pop(k)
            end=now+e[3];agents[j]["free"]=end
            if end<HORIZON:heapq.heappush(times,end)
            assigned.append((e,j,now,end))
    def metrics(skill=None):
        offered=sum(skill is None or e[2]==skill for e in events)
        chosen=[x for x in assigned if skill is None or x[0][2]==skill]
        served=len(chosen);within=sum(x[2]-x[0][0]<=d["target"] for x in chosen)
        return {"offered":offered,"served":served,"abandoned":offered-served,"within":within,
                "service_level":within/offered if offered else None,
                "abandonment_rate":(offered-served)/offered if offered else None}
    overall=metrics()
    missed=sum(max(0,min(end,agents[j]["team"].break_end)-max(start,agents[j]["team"].break_start)) for _,j,start,end in assigned)
    overtime=sum(max(0,end-agents[j]["team"].end) for _,j,_,end in assigned)
    scheduled=sum(t.count*(t.end-t.start-(t.break_end-t.break_start)) for t in roster)
    paid=scheduled+missed+overtime
    overall.update(missed_break_minutes=missed,overtime_minutes=overtime,scheduled_minutes=scheduled,
                   paid_minutes=paid,staff_cost=paid*d["hourly_cost"]/60,
                   utilisation=sum(x[0][3] for x in assigned)/paid,
                   mean_served_wait=mean(x[2]-x[0][0] for x in assigned) if assigned else None)
    return {"overall":overall,"skills":{s:metrics(s) for s in SKILLS}}

def generated(d,seed,distribution):
    """Use common uniforms; both service distributions retain the specified mean."""
    if distribution not in ("exponential","lognormal"):raise ValueError("Unknown duration distribution")
    rng=random.Random(seed);demand=Demand(contacts=d["contacts"],profile=d["profile"])
    normal=NormalDist()
    rows=[]
    for i in range(d["contacts"]):
        at=arrival_minute(rng.random(),demand)
        skill="home" if rng.random()<d["home_share"] else "motor"
        u=rng.random();p=rng.random()
        if distribution=="exponential":factor=-math.log1p(-u)
        else:
            sigma=1.0
            factor=math.exp(sigma*normal.inv_cdf(min(1-1e-15,max(1e-15,u)))-sigma*sigma/2)
        rows.append((at,i,skill,max(1e-12,d[skill+"_handle"]*factor),-d["patience"]*math.log1p(-p)))
    return sorted(rows)

def compare(demand,roster,runs=20,seed=42):
    d=demand_from(demand);r=teams(roster)
    if type(runs) is not int or not 10<=runs<=40 or type(seed) is not int:
        raise ValueError("Invalid sensitivity runs or seed")
    policies=("reservation","fcfs","home_priority")
    distributions=("exponential","lognormal")
    samples=defaultdict(list)
    for i in range(runs):
        for distribution in distributions:
            events=generated(d,seed+i,distribution)
            for policy in policies:
                result=simulate(events,r,d) if policy=="reservation" else dispatch(events,r,d,policy)
                m=result["overall"]
                row={k:m[k] for k in ("offered","served","abandoned","service_level","abandonment_rate","staff_cost","missed_break_minutes","overtime_minutes")}
                for s in SKILLS:
                    for k in ("service_level","abandonment_rate"):
                        row[s+"_"+k]=result["skills"][s][k]
                samples[(distribution,policy)].append(row)
    base=samples[("exponential","reservation")]
    options=[]
    for (distribution,policy),rows in samples.items():
        changes=[]
        for x,y in zip(base,rows):
            changes.append({k:(100*(y[k]-x[k]) if x[k] is not None and y[k] is not None else None)
                            for k in ("service_level","abandonment_rate","home_service_level","motor_service_level")}|
                           {"staff_cost":y["staff_cost"]-x["staff_cost"]})
        options.append({"distribution":distribution,"routing":policy,"metrics":summary(rows),"paired_change":summary(changes)})
    report={"schema":"insurflow-routing-sensitivity-v1","demand":d,"roster":roster,"runs":runs,"seed":seed,"options":options,
            "limitations":["Alternative dispatch policies are hypothetical, not insurer operating rules. Home-priority flex dispatch is a stress case, not a recommendation.",
                           "Reservation is the existing production prototype calculation; FCFS dispatch assigns only when agents are available. Dedicated agents are assigned first at each instant.",
                           "Exponential and lognormal handling have the same assumed population mean; lognormal sigma is fixed at 1. Patience remains exponential. Common uniforms couple all comparisons.",
                           "Paired changes in rates are percentage points; staffing expenditure changes are daily GBP. No real-world calibration, no replacement of the recorded investment engine."]}
    report["report_id"]=fingerprint(report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path);p.add_argument("--runs",type=int,default=20);p.add_argument("--seed",type=int,default=42)
    a=p.parse_args();x=example_inputs()
    result=compare(x["demand"],x["proposal"],a.runs,a.seed)
    raw=json.dumps(result,indent=2,allow_nan=False)
    if a.output:a.output.write_text(raw+"\n",encoding="utf-8")
    else:print(raw)
if __name__=="__main__":main()
