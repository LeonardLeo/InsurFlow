"""Descriptive insurance lifecycle metrics with explicit denominators."""
from collections import defaultdict
from statistics import mean
from datetime import date
import argparse
import json
from .lifecycle import generate_book, validate_book

def rate(n, d):
    return {"count": n, "eligible": d, "rate": n / d if d else None}

def analyse_book(book):
    counts = validate_book(book)
    payments = defaultdict(list)
    contacts = defaultdict(list)
    for row in book["payments"]:
        payments[row["policy_id"]].append(row)
    for row in book["contacts"]:
        contacts[row["policy_id"]].append(row)
    cohorts = defaultdict(list)
    for policy in book["policies"]:
        rows = payments[policy["id"]]
        failures = {r["id"] for r in rows if r["status"] == "failed"}
        recovered = {r.get("retry_of") for r in rows if r["status"] == "paid"} & failures
        label = ("unrecovered_failure" if failures - recovered else
                 "recovered_failure" if failures else
                 "no_recorded_failure" if rows else "no_payment_record")
        cohorts[label].append(policy)
    groups = {}
    for label in ("unrecovered_failure", "recovered_failure", "no_recorded_failure", "no_payment_record"):
        policies = cohorts[label]
        linked = [c for p in policies for c in contacts[p["id"]]]
        groups[label] = {
            "policies": len(policies),
            "cancellation": rate(sum(p["status"] == "cancelled" for p in policies), len(policies)),
            "contact_count": len(linked),
            "contact_minutes": sum(c["minutes"] for c in linked),
            "cancelled_annual_premium_pence": sum(p["annual_premium_pence"] for p in policies if p["status"] == "cancelled"),
        }
    products = {}
    for product in sorted({q["product"] for q in book["quotes"]}):
        quotes = [q for q in book["quotes"] if q["product"] == product]
        products[product] = rate(sum(q["purchased"] for q in quotes), len(quotes))
    delays = [(date.fromisoformat(c["reported_date"]) - date.fromisoformat(c["incident_date"])).days for c in book["claims"]]
    return {
        "record_counts": counts,
        "quote_conversion": rate(sum(q["purchased"] for q in book["quotes"]), counts["quotes"]),
        "conversion_by_product": products,
        "payment_policy_cohorts": groups,
        "adjustment_referrals": rate(sum(r["status"] == "referred" for r in book["adjustments"]), counts["adjustments"]),
        "renewal_acceptance": rate(sum(r["outcome"] == "accepted" for r in book["renewals"]), counts["renewals"]),
        "claim_reporting_delay": {"claims": len(delays), "mean_days": mean(delays) if delays else None},
        "limitations": [
            "Synthetic historical book with first instalment only.",
            "Payment and cancellation associations reflect generator assumptions, not causal evidence.",
            "Cancelled annual premium is nominal contracted premium, not lost revenue or profit.",
            "Renewal acceptance is an offer outcome, not proof of a successor policy."
        ]
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--customers", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    print(json.dumps(analyse_book(generate_book(args.customers,args.seed)), indent=2))

if __name__ == "__main__":
    main()
