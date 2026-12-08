"""Synthetic single-skill contact centre, with finite customer patience."""
from dataclasses import dataclass
from heapq import heapify, heappop, heappush
from statistics import mean
import math
import random

@dataclass(frozen=True)
class Demand:
    contacts: int = 480
    shift_minutes: int = 480
    handle_minutes: float = 10
    patience_minutes: float = 8
    target_minutes: float = 2
    hourly_cost: float = 20

    def __post_init__(self):
        if type(self.contacts) is not int or not 0 <= self.contacts <= 5000:
            raise ValueError("Contacts must be 0..5000")
        if type(self.shift_minutes) is not int or not 60 <= self.shift_minutes <= 1440:
            raise ValueError("Shift must be 60..1440 minutes")
        for name,lo,hi in (("handle_minutes",.1,120),("patience_minutes",.1,120),
                           ("target_minutes",0,120),("hourly_cost",0,500)):
            value=getattr(self,name)
            if not math.isfinite(value) or not lo<=value<=hi:
                raise ValueError("Invalid "+name)

def arrivals(demand, seed):
    rng=random.Random(seed)
    return sorted((rng.random()*demand.shift_minutes,
                   rng.expovariate(1/demand.handle_minutes),
                   rng.expovariate(1/demand.patience_minutes))
                  for _ in range(demand.contacts))

def percentile(values, p):
    if not values:
        return None
    ordered=sorted(values)
    i=(len(ordered)-1)*p
    lo=math.floor(i)
    return ordered[lo]+(ordered[math.ceil(i)]-ordered[lo])*(i-lo)

def simulate(events, agents, demand):
    if type(agents) is not int or not 1<=agents<=200:
        raise ValueError("Agents must be 1..200")
    free=[0.0]*agents
    heapify(free)
    waits=[]
    abandoned=within=0
    busy=0.0
    for arrival,service,patience in events:
        available=heappop(free)
        start=max(arrival,available)
        wait=start-arrival
        if wait>patience:
            abandoned+=1
            heappush(free,available)
            continue
        waits.append(wait)
        within+=wait<=demand.target_minutes
        finish=start+service
        busy+=max(0,min(finish,demand.shift_minutes)-min(start,demand.shift_minutes))
        heappush(free,finish)
    total=len(events)
    overtime=sum(max(0,t-demand.shift_minutes) for t in free)
    return {"offered":total,"served":len(waits),"abandoned":abandoned,
            "answered_within_target":within,
            "service_level":within/total if total else None,
            "abandonment_rate":abandoned/total if total else None,
            "mean_served_wait_minutes":mean(waits) if waits else None,
            "p90_served_wait_minutes":percentile(waits,.9),
            "shift_utilisation":busy/(agents*demand.shift_minutes),
            "overtime_minutes":overtime,
            "staff_cost":(agents*demand.shift_minutes+overtime)/60*demand.hourly_cost}

def compare_staffing(demand=Demand(), agents=(8,10,12), runs=30, seed=42):
    if type(runs) is not int or not 1<=runs<=100:
        raise ValueError("Runs must be 1..100")
    if not agents or len(agents)>6 or len(set(agents))!=len(agents):
        raise ValueError("Provide 1..6 distinct staffing levels")
    samples={n:[] for n in agents}
    for i in range(runs):
        events=arrivals(demand,seed+i)
        for n in agents:
            samples[n].append(simulate(events,n,demand))
    options=[]
    for n,results in samples.items():
        metrics={}
        for key in results[0]:
            values=[r[key] for r in results if r[key] is not None]
            metrics[key]={"mean":mean(values),"p05":percentile(values,.05),
                          "p95":percentile(values,.95),"valid_runs":len(values)} if values else None
        options.append({"agents":n,"metrics":metrics})
    return {"assumptions":demand.__dict__,"runs":runs,"seed":seed,"options":options,
            "limitations":["Fixed daily contact count, uniform arrival times, independent exponential handling and patience.",
                           "One skill group, constant staffing, no breaks, transfers or repeat calls.",
                           "All arrivals are included in service level; abandoned contacts count as failures.",
                           "Served wait excludes abandoned contacts; overtime is paid at the assumed base rate.",
                           "Simulation percentiles describe variability under assumptions, not real staffing forecasts."]}
