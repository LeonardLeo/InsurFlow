"""Paired, synthetic intervention experiments on observed fallback cases."""
from dataclasses import dataclass, asdict
from collections import defaultdict
from datetime import datetime
from statistics import mean
import math
import random

@dataclass(frozen=True)
class Intervention:
    reach: float = .4
    success: float = .7
    extra_failure_risk: float = .03
    support_reach: float = .2
    review_minutes: float = 2
    hourly_cost: float = 20
    investment: float = 15000
    monthly_cost: float = 500
    monthly_cases: int = 10000

    def __post_init__(self):
        for key in ('reach','success','extra_failure_risk','support_reach'):
            v = getattr(self,key)
            if not math.isfinite(v) or not 0 <= v <= 1: raise ValueError(key)
        for key in ('review_minutes','hourly_cost','investment','monthly_cost','monthly_cases'):
            v = getattr(self,key)
            if not math.isfinite(v) or v < 0: raise ValueError(key)


def prepare(events, eligible_case_ids=None):
    groups=defaultdict(list); seen=set()
    for e in events:
        if e.event_id in seen: raise ValueError('duplicate event')
        seen.add(e.event_id); groups[e.case_id].append(e)
    rows=[]
    for case_id, es in sorted(groups.items()):
        es.sort(key=lambda e: datetime.fromisoformat(e.timestamp))
        fallback=any(e.activity=='digital_incomplete' for e in es) and (eligible_case_ids is None or case_id in eligible_case_ids)
        if len({e.support_required for e in es}) != 1: raise ValueError('inconsistent support cohort')
        rows.append((es[0].support_required, fallback, es[-1].activity=='resolved',sum(e.duration_minutes for e in es),sum(e.duration_minutes for e in es if e.activity=='contact_received')))
    if not rows: raise ValueError('no cases')
    return rows


class TrialPopulation:
    """Prepared counts and positions; retain the original paired random stream."""
    def __init__(self, rows):
        self.counts = {'all': [0, 0], 'support': [0, 0], 'other': [0, 0]}
        self.eligible = []
        for index, (support, fallback, resolved, minutes, contact) in enumerate(rows):
            for group in ('all', 'support' if support else 'other'):
                self.counts[group][0] += 1
                self.counts[group][1] += int(resolved)
            if fallback:
                self.eligible.append((index, support, resolved, contact))

    def run(self, config, seed):
        rng = random.Random(seed)
        draw = rng.random
        groups = {g: [n, 0, 0, resolved, 0] for g, (n, resolved) in self.counts.items()}
        attempted_count = 0
        previous = -1
        for index, support, resolved, contact in self.eligible:
            # Advance the original three-draw stream for every intervening case.
            # Trailing draws have no observable effect: each trial owns its RNG.
            for _ in range(3 * (index - previous - 1)):
                draw()
            u, v, w = draw(), draw(), draw()
            previous = index
            attempted = u < (config.support_reach if support else config.reach)
            if not attempted:
                continue
            attempted_count += 1
            avoided = v < config.success
            lost = avoided and resolved and w < config.extra_failure_risk
            saved = (contact if avoided else 0) - config.review_minutes
            for g in ('all', 'support' if support else 'other'):
                a = groups[g]
                a[1] += int(avoided)
                a[2] += saved
                a[4] += int(lost)
        out = {}
        for g,(n,avoided,saved,resolved,lost) in groups.items():
            out[g]={'cases':n,'avoided_contacts':avoided,'hours_released':saved/60,'baseline_resolution':resolved/n if n else None,'scenario_resolution':(resolved-lost)/n if n else None,'resolution_change_pp':-100*lost/n if n else None}
        a=out['all']; scale=config.monthly_cases/a['cases']; value=a['hours_released']*scale*config.hourly_cost*12
        a['annual_capacity_value']=value
        a['first_year_capacity_less_costs']=value-config.investment-config.monthly_cost*12
        return out, attempted_count


def trial(rows, config, seed):
    return TrialPopulation(rows).run(config, seed)[0]


def experiment_prepared(population, config, runs, seed):
    if not isinstance(runs,int) or not 1 <= runs <= 1000: raise ValueError('runs must be 1..1000')
    results=[population.run(config,seed+i)[0] for i in range(runs)]
    summary={}
    for g in results[0]:
        summary[g]={}
        for k in results[0][g]:
            values=sorted(r[g][k] for r in results if r[g][k] is not None)
            summary[g][k]= {'mean':mean(values),'p05':values[int(.05*(len(values)-1))],'p95':values[int(.95*(len(values)-1))]} if values else None
    return {'assumptions':asdict(config),'runs':runs,'seed':seed,'results':summary,'limitations':'Conditional simulation on fixed synthetic cases. Ranges reflect random intervention outcomes only, not real-world uncertainty. Capacity is not cash savings.'}

def experiment(events, config=Intervention(), runs=100, seed=42, eligible_case_ids=None):
    if not isinstance(runs,int) or not 1 <= runs <= 1000: raise ValueError('runs must be 1..1000')
    return experiment_prepared(TrialPopulation(prepare(events, eligible_case_ids)), config, runs, seed)
