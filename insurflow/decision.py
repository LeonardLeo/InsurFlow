"""Evaluate a specific recorded failure category on a shared baseline."""
from dataclasses import fields
import argparse
import json
from .model import Event
from .diagnosis import synthetic_records, diagnose, REASONS
from .discovery import discover
from .scenario import Intervention, prepare, TrialPopulation, experiment_prepared

def prepare_decision(records, reason):
    if reason not in REASONS or reason == "unknown":
        raise ValueError("Choose a known recorded failure category")
    records = list(records)
    diagnosis = diagnose(records)
    events = [Event(**{f.name:r[f.name] for f in fields(Event)}) for r in records]
    first_failure = {}
    for r in sorted(records,key=lambda r:(r["timestamp"],r["event_id"])):
        if r["activity"] == "digital_incomplete":
            first_failure.setdefault(r["case_id"],r.get("failure_reason"))
    web = {e.case_id for e in events if e.activity == "request_received" and e.channel == "web"}
    eligible = {case for case,label in first_failure.items() if label == reason} & web
    if not eligible:
        raise ValueError("No eligible cases for this intervention")
    return discover(events), diagnosis, eligible, TrialPopulation(prepare(events, eligible))

def evaluate(records, reason, config=Intervention(), runs=100, seed=42):
    discovery, diagnosis, eligible, population = prepare_decision(records, reason)
    return {"target":reason,"eligible_cases":len(eligible),
            "discovery":discovery,"diagnosis":diagnosis,
            "scenario":experiment_prepared(population,config,runs,seed),
            "limitations":"Recorded reasons do not prove causation. Intervention effectiveness is assumed, not measured."}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reason",choices=REASONS[:-1],required=True)
    p.add_argument("--cases",type=int,default=10000)
    p.add_argument("--runs",type=int,default=100)
    p.add_argument("--seed",type=int,default=42)
    a=p.parse_args()
    print(json.dumps(evaluate(synthetic_records(a.cases,a.seed),a.reason,runs=a.runs,seed=a.seed),indent=2))

if __name__ == "__main__":
    main()
