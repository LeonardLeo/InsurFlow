"""Paired synthetic intraday workforce experiments with skill-aware routing."""
from collections import defaultdict
from dataclasses import dataclass,asdict
import math
import random
from statistics import mean
from .staffing import Demand,arrival_minute,percentile
from .evidence import fingerprint

SKILLS=("home","motor")
HORIZON=480
BAND=30

@dataclass(frozen=True)
class Team:
    skill: str
    count: int
    start: int
    end: int
    break_start: int
    break_end: int
    def __post_init__(self):
        if self.skill not in (*SKILLS,"flex"):
            raise ValueError("Unknown team skill")
        if type(self.count) is not int or not 1<=self.count<=40:
            raise ValueError("Team size must be 1..40")
        if any(type(v) is not int for v in (self.start,self.end,self.break_start,self.break_end)):
            raise ValueError("Roster times must be integer minutes")
        if not 0<=self.start<self.end<=HORIZON or not self.start<=self.break_start<=self.break_end<=self.end:
            raise ValueError("Invalid shift or break interval")
        if self.break_end-self.break_start>=self.end-self.start:
            raise ValueError("Break cannot consume the shift")

def teams(rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=6:
        raise ValueError("Provide one to six teams")
    expected=set(Team.__dataclass_fields__)
    if any(not isinstance(r,dict) or set(r)!=expected for r in rows):
        raise ValueError("Invalid team fields")
    result=[Team(**r) for r in rows]
    if sum(t.count for t in result)>80:
        raise ValueError("Roster limited to 80 agents")
    return result

def demand_from(values):
    expected={"contacts","profile","home_share","home_handle","motor_handle","patience","target","hourly_cost"}
    if not isinstance(values,dict) or set(values)!=expected:
        raise ValueError("Invalid workforce demand fields")
    if type(values["contacts"]) is not int or not 0<=values["contacts"]<=1500:
        raise ValueError("Contacts must be 0..1500")
    if values["profile"] not in ("uniform","morning_peak","split_peak"):
        raise ValueError("Unknown profile")
    for k,lo,hi in (("home_share",0,1),("home_handle",.1,120),("motor_handle",.1,120),
                    ("patience",.1,120),("target",0,120),("hourly_cost",0,500)):
        v=values[k]
        if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
            raise ValueError("Invalid "+k)
    return dict(values)

def generate(d,seed):
    rng=random.Random(seed)
    demand=Demand(contacts=d["contacts"],profile=d["profile"])
    events=[]
    for i in range(d["contacts"]):
        at=arrival_minute(rng.random(),demand)
        skill="home" if rng.random()<d["home_share"] else "motor"
        duration=rng.expovariate(1/d[skill+"_handle"])
        patience=rng.expovariate(1/d["patience"])
        events.append((at,i,skill,duration,patience))
    return sorted(events)

def planned_coverage(roster):
    return [{"minute":minute,**{skill:sum(t.count*(max(0,min(t.end,minute+BAND)-max(t.start,minute))-
         max(0,min(t.break_end,minute+BAND)-max(t.break_start,minute)))/BAND
         for t in roster if t.skill==skill) for skill in (*SKILLS,"flex")}} for minute in range(0,HORIZON,BAND)]

def simulate(events,roster,d):
    """Earliest compatible start, FCFS by arrival; dedicated wins ties.

    Calls may finish after break/shift begins. No new calls during scheduled
    breaks or after shift end. Missed break minutes are paid, not recovered.
    """
    agents=[{"team":t,"group":group,"free":t.start,"busy":0.0,"missed":0.0,"overtime":0.0,"served":0}
            for group,t in enumerate(roster) for _ in range(t.count)]
    counts={s:{"offered":0,"served":0,"abandoned":0,"within":0,"waits":[]} for s in SKILLS}
    bins=[{"minute":m,"offered":0,"served":0,"abandoned":0,"within":0} for m in range(0,HORIZON,BAND)]
    for arrival,identifier,skill,duration,patience in sorted(events):
        if skill not in SKILLS or any(not math.isfinite(v) for v in (arrival,duration,patience)) or not 0<=arrival<HORIZON or duration<=0 or patience<0:
            raise ValueError("Invalid arrival")
        c=counts[skill];b=bins[int(arrival//BAND)]
        c["offered"]+=1;b["offered"]+=1
        choices=[]
        for i,a in enumerate(agents):
            t=a["team"]
            if t.skill not in (skill,"flex"):continue
            start=max(arrival,a["free"],t.start)
            if t.break_start<=start<t.break_end:start=t.break_end
            if start<t.end:choices.append((start,t.skill=="flex",i))
        best=min(choices) if choices else None
        if best is None or best[0]-arrival>patience:
            c["abandoned"]+=1;b["abandoned"]+=1
            continue
        start,_,i=best
        a=agents[i];t=a["team"];finish=start+duration
        a["free"]=finish
        a["missed"]+=max(0,min(finish,t.break_end)-max(start,t.break_start))
        a["overtime"]+=max(0,finish-t.end)
        a["busy"]+=duration;a["served"]+=1
        c["served"]+=1;b["served"]+=1;c["waits"].append(start-arrival)
        if start-arrival<=d["target"]:c["within"]+=1;b["within"]+=1
    def metrics(c):
        return {k:c[k] for k in ("offered","served","abandoned","within")} | {
            "service_level":c["within"]/c["offered"] if c["offered"] else None,
            "abandonment_rate":c["abandoned"]/c["offered"] if c["offered"] else None}
    overall={k:sum(c[k] for c in counts.values()) for k in ("offered","served","abandoned","within")}
    scheduled=sum(t.count*(t.end-t.start-(t.break_end-t.break_start)) for t in roster)
    overtime=sum(a["overtime"] for a in agents);missed=sum(a["missed"] for a in agents)
    total_paid=scheduled+overtime+missed
    group_results=[]
    for i,t in enumerate(roster):
        group=[a for a in agents if a["group"]==i]
        scheduled_group=t.count*(t.end-t.start-(t.break_end-t.break_start))
        overtime_group=sum(a["overtime"] for a in group)
        missed_group=sum(a["missed"] for a in group)
        paid_group=scheduled_group+overtime_group+missed_group
        group_results.append({"served":sum(a["served"] for a in group),"paid_minutes":paid_group,
                              "missed_break_minutes":missed_group,"overtime_minutes":overtime_group,
                              "utilisation":sum(a["busy"] for a in group)/paid_group})
    return {"teams":group_results,"overall":metrics(overall)|{"mean_served_wait":mean([v for c in counts.values() for v in c["waits"]]) if overall["served"] else None,
                  "scheduled_minutes":scheduled,"overtime_minutes":overtime,"missed_break_minutes":missed,
                  "paid_minutes":total_paid,"staff_cost":total_paid*d["hourly_cost"]/60,
                  "utilisation":sum(a["busy"] for a in agents)/total_paid},
            "skills":{k:metrics(c) for k,c in counts.items()},"intervals":[{"minute":b["minute"],**metrics(b)} for b in bins]}

def summary(rows):
    result={}
    for k in rows[0]:
        if k=="minute":continue
        values=[r[k] for r in rows if r[k] is not None]
        result[k]={"mean":mean(values),"p05":percentile(values,.05),"p95":percentile(values,.95),"valid_runs":len(values)} if values else None
    return result

def compare(demand,baseline,proposal,gates,runs=20,seed=42):
    d=demand_from(demand)
    rosters={"baseline":teams(baseline),"proposal":teams(proposal)}
    if type(runs) is not int or not 1<=runs<=40 or type(seed) is not int:
        raise ValueError("Invalid experiment runs or seed")
    expected={"min_service","max_abandonment","max_cost_change","max_missed_break_minutes"}
    if not isinstance(gates,dict) or set(gates)!=expected:
        raise ValueError("Invalid workforce gates")
    for k,lo,hi in (("min_service",0,1),("max_abandonment",0,1),("max_cost_change",-1000000,1000000),("max_missed_break_minutes",0,4800)):
        v=gates[k]
        if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError("Invalid "+k)
    samples=defaultdict(list)
    for i in range(runs):
        events=generate(d,seed+i)
        for name,roster in rosters.items():samples[name].append(simulate(events,roster,d))
    options={}
    for name,rows in samples.items():
        options[name]={"roster":[asdict(t) for t in rosters[name]],"overall":summary([r["overall"] for r in rows]),
                       "skills":{s:summary([r["skills"][s] for r in rows]) for s in SKILLS},
                       "intervals":[{"minute":m,**summary([r["intervals"][i] for r in rows])} for i,m in enumerate(range(0,HORIZON,BAND))],
                       "coverage":planned_coverage(rosters[name]),"teams":[{"group":i+1,"team":asdict(t),**summary([r["teams"][i] for r in rows])} for i,t in enumerate(rosters[name])]}
    def paired_changes(a,b):
        a,b=a["overall"],b["overall"]
        result={k:b[k]-a[k] for k in ("staff_cost","paid_minutes","overtime_minutes","missed_break_minutes","served")}
        for k in ("service_level","abandonment_rate"):
            result[k+"_pp"]=100*(b[k]-a[k]) if a[k] is not None and b[k] is not None else None
        return result
    paired=summary([paired_changes(a,b) for a,b in zip(samples["baseline"],samples["proposal"])])
    p=options["proposal"]
    checks={}
    for s in ("overall",*SKILLS):
        m=p["overall"] if s=="overall" else p["skills"][s]
        for metric,bound,gate,lower in (("service_level","p05","min_service",True),("abandonment_rate","p95","max_abandonment",False)):
            value=m[metric][bound] if m[metric] and m[metric]["valid_runs"]==runs else None
            status="insufficient" if value is None else "met" if (value>=gates[gate] if lower else value<=gates[gate]) else "review"
            checks[s+"_"+metric]={"value":value,"threshold":gates[gate],"status":status}
    for name,value,gate in (("cost_change",paired["staff_cost"]["p95"],"max_cost_change"),("missed_breaks",p["overall"]["missed_break_minutes"]["p95"],"max_missed_break_minutes")):
        checks[name]={"value":value,"threshold":gates[gate],"status":"met" if value<=gates[gate] else "review"}
    report={"schema":"insurflow-workforce-v1","demand":d,"gates":dict(gates),"runs":runs,"seed":seed,
            "options":options,"paired_change":paired,"checks":checks,
            "status":"candidate_for_further_review" if all(v["status"]=="met" for v in checks.values()) else "review_required",
            "limitations":["Fictional eight-hour operating day. Fixed demand counts, independent exponential handling and patience, home and motor skills only.",
                           "Earliest compatible start with dedicated agents preferred on ties. No transfers, repeat calls or priority routing.",
                           "Calls may overrun breaks or shifts. Missed break minutes and overtime are paid at the base rate; missed breaks are not recovered.",
                           "Interval measures use arrival time, not completion time. Coverage is planned average availability, not measured occupancy.",
                           "Percentiles are conditional simulation summaries; no workforce recommendation, labour compliance or deployment approval."]}
    report["report_id"]=fingerprint(report)
    return report
