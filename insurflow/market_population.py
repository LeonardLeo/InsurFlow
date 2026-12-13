"""Historical market-informed fictional population; not an insurer calibration."""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import json
import random
from pathlib import Path

from .diagnosis import REASONS
from .lifecycle import validate_book
from .linked import validate_linked

PROFILE = "uk-market-2024-v1"
MAX_CUSTOMERS = 75000
PREMIUM_PENCE = {"home": 39500, "motor": 62200}
# Only the premium means are sourced; all weights and behavioural rates are illustrative.
SOURCES = {
    "home": "https://www.abi.org.uk/media-hub/news-post/more-action-needed-to-protect-properties-as-adverse-weather-takes-record-toll-on-insurance-claims-in-2024",
    "motor": "https://www.abi.org.uk/media-hub/news-post/motor-claims-hit-record-117-billion-in-2024",
}


def generate_population(customers=75000, seed=42):
    if type(customers) is not int or not 100 <= customers <= MAX_CUSTOMERS or type(seed) is not int:
        raise ValueError("Expected 100..75000 customers and integer seed")
    rng = random.Random(seed)
    book = {k: [] for k in ("customers", "quotes", "policies", "payments", "adjustments", "claims", "contacts", "renewals")}
    start = date(2024, 1, 1)
    # Exactly one main quote per customer and a second product quote for 20%.
    second = set(rng.sample(range(customers), customers // 5))
    quote_number = 0
    for i in range(customers):
        customer = f"CU{i:07d}"
        support = rng.random() < .15
        payment_stress = rng.random() < .18  # latent, not inferred from support status
        primary = "motor" if rng.random() < .60 else "home"
        book["customers"].append({"id": customer, "support_required": support})
        products = [primary] + (["home" if primary == "motor" else "motor"] if i in second else [])
        for product in products:
            j = quote_number
            quote_number += 1
            quote, policy, payment = (f"{prefix}{j:07d}" for prefix in ("QU", "PO", "PY"))
            # Seasonal fictional quote arrivals; all quote dates in calendar 2024.
            quarter = rng.choices(range(4), weights=(25, 23, 28, 24))[0]
            quoted = start + timedelta(days=min(365, quarter * 91 + rng.randrange(91)))
            band = rng.choices((45, 70, 95, 140, 240), weights=(10, 25, 40, 20, 5))[0]
            premium = PREMIUM_PENCE[product] * band * rng.randrange(95, 106) // 10000
            purchased = rng.random() < (.70 if product == "home" else .68)
            book["quotes"].append(dict(id=quote, customer_id=customer, date=str(quoted), product=product, premium_pence=premium, purchased=purchased))
            if not purchased:
                continue
            effective = quoted + timedelta(days=rng.randrange(1, 15))
            expiry = effective + timedelta(days=365)
            failed = rng.random() < (.24 if payment_stress else .055)
            recovered = failed and rng.random() < (.60 if payment_stress else .84)
            cancelled = failed and not recovered and rng.random() < .60
            end = effective + timedelta(days=30) if cancelled else expiry
            book["policies"].append(dict(id=policy, quote_id=quote, customer_id=customer, product=product, start=str(effective), end=str(end), scheduled_end=str(expiry), status="cancelled" if cancelled else "expired", annual_premium_pence=premium))
            # The V1 interchange contract supports only the initial instalment and retry.
            book["payments"].append(dict(id=payment, policy_id=policy, date=str(effective), amount_pence=premium//12, status="failed" if failed else "paid"))
            if failed:
                book["contacts"].append(dict(id=f"CO{j:07d}-payment", policy_id=policy, payment_id=payment, date=str(effective+timedelta(days=1)), reason="payment_failure", minutes=rng.randint(5, 30)))
            if recovered:
                book["payments"].append(dict(id=payment+"-retry", policy_id=policy, date=str(effective+timedelta(days=3)), amount_pence=premium//12, status="paid", retry_of=payment))
            days = (end-effective).days
            changes = (1 + int(rng.random() < .20)) if rng.random() < (.32 if product == "home" else .42) * days/365 else 0
            for k, offset in enumerate(sorted(rng.sample(range(days), changes))):
                at = effective + timedelta(days=offset)
                book["adjustments"].append(dict(id=f"AD{j:07d}-{k}", policy_id=policy, date=str(at), kind=rng.choice(("address", "contact_details", "cover_change")), status="referred" if rng.random() < .22 else "completed"))
            # Illustrative claim incidence, exposure adjusted; no claim cost model.
            if rng.random() < (.06 if product == "home" else .09) * days/365:
                incident = effective + timedelta(days=rng.randrange(days))
                book["claims"].append(dict(id=f"CL{j:07d}", policy_id=policy, incident_date=str(incident), reported_date=str(incident+timedelta(days=rng.randrange(1, 8))), status="reported"))
            if not cancelled:
                book["renewals"].append(dict(id=f"RE{j:07d}", policy_id=policy, offer_date=str(expiry-timedelta(days=28)), outcome="accepted" if rng.random() < (.72 if not failed else .55) else "declined"))
    validate_book(book)
    return book


def generate_servicing(book, cases=75000, seed=42):
    if type(cases) is not int or not 0 <= cases <= 100000 or type(seed) is not int:
        raise ValueError("Expected 0..100000 servicing cases and integer seed")
    validate_book(book)
    if not book["policies"] and cases:
        raise ValueError("No policies available")
    rng = random.Random(seed+701)
    customers = {c["id"]: c for c in book["customers"]}
    failed = {p["policy_id"] for p in book["payments"] if p["status"] == "failed"}
    rows = []
    for i in range(cases):
        p = rng.choice(book["policies"])
        support = customers[p["customer_id"]]["support_required"]
        start, end = (date.fromisoformat(p[k]) for k in ("start", "end"))
        day = start + timedelta(days=rng.randrange(max(1, (end-start).days-1)))
        t = datetime(day.year, day.month, day.day, tzinfo=timezone.utc) + timedelta(minutes=rng.randrange(960))
        channel = "web" if rng.random() < (.40 if support else .72) else "phone"
        winter = day.month in (11, 12, 1, 2)
        stressed = p["id"] in failed
        activities = [("request_received", 0, channel, None)]
        probability = (.32 if support else .13) + (.08 if winter else 0) + (.10 if stressed else 0)
        if channel == "web" and rng.random() < probability:
            weights = (40, 18, 12, 22, 8) if p["product"] == "home" else (24, 28, 20, 20, 8)
            if stressed:
                weights = (weights[0], weights[1], weights[2]+25, weights[3], weights[4])
            reason = rng.choices(REASONS, weights=weights)[0]
            activities += [("digital_incomplete", rng.randint(1, 8), "web", reason), ("contact_received", rng.randint(8, 45), "phone", None)]
        activities.append(("review", rng.randint(4, 30 if support else 22), "phone" if support else channel, None))
        if rng.random() < (.20 if winter else .10):
            activities += [("exception", rng.randint(2, 15), "backoffice", None), ("review", rng.randint(4, 30), "backoffice", None)]
        if rng.random() < (.90 if stressed else .96):
            activities.append(("resolved", 0, "system", None))
        case = f"LC{i:07d}"
        for j, (activity, duration, ch, reason) in enumerate(activities):
            rows.append(dict(event_id=f"{case}-{j}", case_id=case, policy_id=p["id"], timestamp=t.isoformat(), activity=activity, channel=ch, support_required=support, duration_minutes=duration, source="synthetic", customer_id=p["customer_id"], product=p["product"], failure_reason=reason))
            t += timedelta(minutes=duration+rng.randint(1, 60))
    validate_linked(book, rows)
    return rows


def population_summary(book, records):
    product_premiums = defaultdict(list)
    ownership = Counter(p["customer_id"] for p in book["policies"])
    for p in book["policies"]:
        product_premiums[p["product"]].append(p["annual_premium_pence"])
    return {"profile": PROFILE, "record_counts": {k: len(v) for k,v in book.items()},
            "policyholders": len(ownership), "multi_policy_customers": sum(n>1 for n in ownership.values()),
            "servicing_cases": sum(r["activity"]=="request_received" for r in records), "service_events": len(records),
            "annual_purchased_premium_means_pence": {k: round(sum(v)/len(v)) for k,v in product_premiums.items()},
            "premium_anchors_pence": PREMIUM_PENCE, "premium_anchor_sources": SOURCES,
            "boundary": "Only historical premium mean anchors are market-informed; all other parameters are illustrative. Initial instalments only; no claims costs or real insurer records."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--customers", type=int, default=75000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--output", type=Path, help="Optional compact synthetic source envelope")
    a = p.parse_args()
    book = generate_population(a.customers, a.seed)
    records = generate_servicing(book, a.customers, a.seed)
    if a.output:
        from .interchange import pack, MAX_BYTES
        raw = json.dumps(pack(book), separators=(",", ":"), allow_nan=False).encode()
        if len(raw) > MAX_BYTES:
            raise ValueError("Generated envelope exceeds portable file limit")
        with a.output.open("xb") as out:
            out.write(raw)
    print(json.dumps(population_summary(book, records), indent=2))


if __name__ == "__main__":
    main()
