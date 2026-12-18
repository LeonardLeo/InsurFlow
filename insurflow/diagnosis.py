"""Rank recorded failure reasons, without inferring causation."""
from collections import Counter, defaultdict
from dataclasses import asdict
import argparse
import json
import random
from .model import generate
from .discovery import discover

REASONS = ("address_lookup", "eligibility", "payment", "technical_error", "unknown")
INTERVENTIONS = {
    "address_lookup": "Investigate address lookup and manual alternatives",
    "eligibility": "Review eligibility rules and accessible escalation",
    "payment": "Investigate payment recovery and support options",
    "technical_error": "Investigate error logs and service reliability",
    "unknown": "Improve failure instrumentation before proposing changes",
}

def synthetic_records(n=1000, seed=42):
    rng = random.Random(seed + 1)
    for event in generate(n, seed):
        row = asdict(event)
        row["failure_reason"] = None
        if event.activity == "digital_incomplete":
            row["failure_reason"] = rng.choices(REASONS, weights=(35,25,15,15,10))[0]
        yield row

def diagnose(records):
    cases = defaultdict(list)
    seen = set()
    for r in records:
        if r["event_id"] in seen:
            raise ValueError("Duplicate event")
        seen.add(r["event_id"])
        cases[r["case_id"]].append(r)
    reasons = Counter()
    handling = Counter()
    cohorts = defaultdict(Counter)
    digital_starts = 0
    for rows in cases.values():
        rows.sort(key=lambda r: (r["timestamp"], r["event_id"]))
        starts = [r for r in rows if r["activity"] == "request_received"]
        if len(starts) != 1:
            raise ValueError("Expected exactly one request per case")
        if starts[0]["channel"] != "web":
            continue
        digital_starts += 1
        failures = [r for r in rows if r["activity"] == "digital_incomplete"]
        if not failures:
            continue
        reason = failures[0].get("failure_reason") or "unknown"
        if reason not in REASONS:
            reason = "unknown"
        reasons[reason] += 1
        cohort = "support_required" if starts[0]["support_required"] else "other"
        cohorts[reason][cohort] += 1
        handling[reason] += sum(r["duration_minutes"] for r in rows if r["activity"] == "contact_received")
    total = sum(reasons.values())
    return {"digital_starts": digital_starts, "failed_cases": total,
            "reasons": [{"reason": reason, "cases": count,
                         "share_of_failures": count/total,
                         "contact_minutes": handling[reason],
                         "cohorts": dict(cohorts[reason]),
                         "investigation": INTERVENTIONS[reason]}
                        for reason,count in sorted(reasons.items(),key=lambda x:(-x[1],x[0]))],
            "limitations": "Reasons are synthetic labels or recorded observations, not verified causes. Contact minutes are not avoidable savings."}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cases",type=int,default=10000)
    p.add_argument("--seed",type=int,default=42)
    a = p.parse_args()
    print(json.dumps(diagnose(synthetic_records(a.cases,a.seed)),indent=2))
