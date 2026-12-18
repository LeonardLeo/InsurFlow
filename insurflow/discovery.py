"""Find descriptive operational signals, not causal explanations."""
from collections import defaultdict, Counter
from datetime import datetime
from statistics import NormalDist
import argparse
import json
from .model import generate

def interval(k, n):
    if not n:
        return None
    z = NormalDist().inv_cdf(.975)
    p = k / n
    d = 1 + z*z/n
    c = (p + z*z/(2*n))/d
    h = z*((p*(1-p)/n + z*z/(4*n*n))**.5)/d
    return [max(0, c-h), min(1, c+h)]

def discover(events, min_cases=30, min_gap=.05):
    if min_cases < 1 or not 0 <= min_gap <= 1:
        raise ValueError("Invalid discovery thresholds")
    cases = defaultdict(list)
    seen = set()
    for e in events:
        if e.event_id in seen:
            raise ValueError("Duplicate event ID")
        seen.add(e.event_id)
        cases[e.case_id].append(e)
    counts = defaultdict(lambda: [0,0])
    transitions = Counter()
    paths = Counter()
    for es in cases.values():
        es.sort(key=lambda e: (datetime.fromisoformat(e.timestamp), e.event_id))
        if len({e.support_required for e in es}) != 1:
            raise ValueError("Inconsistent support cohort")
        if es[0].activity != "request_received":
            raise ValueError("Missing initial request")
        cohort = "support_required" if es[0].support_required else "other"
        activities = tuple(e.activity for e in es)
        paths[activities] += 1
        transitions.update(zip(activities, activities[1:]))
        metrics = {"unresolved": activities[-1] != "resolved",
                   "exception": "exception" in activities}
        if es[0].channel == "web":
            metrics["digital_incomplete"] = "digital_incomplete" in activities
        for metric, flag in metrics.items():
            counts[metric, cohort][0] += int(flag)
            counts[metric, cohort][1] += 1
    signals = []
    comparisons = []
    for metric in sorted({key[0] for key in counts}):
        groups = {}
        for cohort in ("support_required", "other"):
            k,n = counts[metric,cohort]
            groups[cohort] = {"affected":k,"eligible":n,"rate":k/n if n else None,
                              "wilson_95":interval(k,n)}
        a,b = groups.values()
        gap = a["rate"]-b["rate"] if a["eligible"] and b["eligible"] else None
        eligible = min(a["eligible"],b["eligible"]) >= min_cases
        separated = eligible and (a["wilson_95"][0] > b["wilson_95"][1] or b["wilson_95"][0] > a["wilson_95"][1])
        row = {"metric":metric,"groups":groups,"gap":gap,"sufficient_sample":eligible,
               "intervals_separated":separated}
        comparisons.append(row)
        if separated and abs(gap) >= min_gap:
            signals.append(row)
    return {"cases":len(cases),"signals":sorted(signals,key=lambda r:-abs(r["gap"])),
            "comparisons":comparisons,
            "paths":[{"activities":list(p),"cases":n} for p,n in sorted(paths.items(),key=lambda x:(-x[1],x[0]))],
            "transitions":[{"from":a,"to":b,"count":n} for (a,b),n in sorted(transitions.items())],
            "limitations":"Descriptive signals only. Intervals assume independent cases; repeated policies and multiple comparisons are not adjusted. No cause is established."}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases",type=int,default=10000)
    parser.add_argument("--seed",type=int,default=42)
    args = parser.parse_args()
    print(json.dumps(discover(generate(args.cases,args.seed)),indent=2))
