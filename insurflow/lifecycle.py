"""Fictional personal-lines insurance lifecycle, not an insurer's business rules."""
from datetime import date, timedelta
import random
import json
import argparse

def generate_book(n=1000, seed=42):
    if not isinstance(n,int) or n < 0:
        raise ValueError("n must be a nonnegative integer")
    rng=random.Random(seed)
    book={k:[] for k in ("customers","quotes","policies","payments","adjustments","claims","contacts","renewals")}
    start=date(2024,1,1)
    for i in range(n):
        customer=f"CU{i:07d}"
        quote=f"QU{i:07d}"
        policy=f"PO{i:07d}"
        quoted=start+timedelta(days=rng.randrange(90))
        product=rng.choice(("home","motor"))
        premium=rng.randrange(18000,120001)
        purchased=rng.random()<.65
        support=rng.random()<.15
        book["customers"].append(dict(id=customer,support_required=support))
        book["quotes"].append(dict(id=quote,customer_id=customer,date=str(quoted),product=product,premium_pence=premium,purchased=purchased))
        if not purchased:
            continue
        effective=quoted+timedelta(days=rng.randrange(1,15))
        expiry=effective+timedelta(days=365)
        failed=rng.random()<.12
        recovered=failed and rng.random()<.75
        cancelled=failed and not recovered and rng.random()<.6
        end=effective+timedelta(days=30) if cancelled else expiry
        book["policies"].append(dict(id=policy,quote_id=quote,customer_id=customer,product=product,start=str(effective),end=str(end),scheduled_end=str(expiry),status="cancelled" if cancelled else "expired",annual_premium_pence=premium))
        # A simplified first instalment only; not a complete billing ledger.
        payment=f"PY{i:07d}"
        book["payments"].append(dict(id=payment,policy_id=policy,date=str(effective),amount_pence=premium//12,status="failed" if failed else "paid"))
        if failed:
            book["contacts"].append(dict(id=f"CO{i:07d}-payment",policy_id=policy,payment_id=payment,date=str(effective+timedelta(days=1)),reason="payment_failure",minutes=rng.randrange(5,31)))
        if recovered:
            book["payments"].append(dict(id=f"{payment}-retry",policy_id=policy,date=str(effective+timedelta(days=3)),amount_pence=premium//12,status="paid",retry_of=payment))
        days=(end-effective).days
        if rng.random()<.35:
            at=effective+timedelta(days=rng.randrange(days))
            book["adjustments"].append(dict(id=f"AD{i:07d}",policy_id=policy,date=str(at),kind=rng.choice(("address","contact_details","cover_change")),status=rng.choice(("completed","referred"))))
        if rng.random()<.08:
            incident=effective+timedelta(days=rng.randrange(days))
            book["claims"].append(dict(id=f"CL{i:07d}",policy_id=policy,incident_date=str(incident),reported_date=str(incident+timedelta(days=rng.randrange(1,8))),status="reported"))
        if not cancelled:
            book["renewals"].append(dict(id=f"RE{i:07d}",policy_id=policy,offer_date=str(expiry-timedelta(days=28)),outcome=rng.choice(("accepted","declined"))))
    return book

def validate_book(book):
    indexes={}
    for table,rows in book.items():
        indexes[table]={r["id"]:r for r in rows}
        if len(indexes[table])!=len(rows):
            raise ValueError("Duplicate ID in "+table)
    for q in book["quotes"]:
        if q["customer_id"] not in indexes["customers"]:
            raise ValueError("Unknown quote customer")
    for p in book["policies"]:
        q=indexes["quotes"].get(p["quote_id"])
        if not q or not q["purchased"] or q["customer_id"]!=p["customer_id"] or q["product"]!=p["product"]:
            raise ValueError("Invalid policy quote relationship")
        if not q["date"]<=p["start"]<p["end"]<=p["scheduled_end"]:
            raise ValueError("Invalid policy dates")
        if (p["status"]=="cancelled") != (p["end"]<p["scheduled_end"]):
            raise ValueError("Invalid cancellation state")
    for table,field in (("payments","date"),("adjustments","date"),("claims","incident_date"),("contacts","date"),("renewals","offer_date")):
        for r in book[table]:
            p=indexes["policies"].get(r["policy_id"])
            if not p or not p["start"]<=r[field]<p["end"]:
                raise ValueError("Invalid policy event in "+table)
            if table=="claims" and r["reported_date"]<r["incident_date"]:
                raise ValueError("Claim reported before incident")
            if table=="renewals" and p["status"]=="cancelled":
                raise ValueError("Renewal on cancelled policy")
            if table=="payments" and r.get("retry_of"):
                original=indexes["payments"].get(r["retry_of"])
                if not original or original["policy_id"]!=r["policy_id"] or original["status"]!="failed" or original["date"]>=r["date"] or original["amount_pence"]!=r["amount_pence"]:
                    raise ValueError("Invalid payment retry")
            if table=="contacts":
                payment=indexes["payments"].get(r["payment_id"])
                if not payment or payment["policy_id"]!=r["policy_id"] or payment["status"]!="failed" or payment["date"]>r["date"]:
                    raise ValueError("Invalid payment contact")
    return {table:len(rows) for table,rows in book.items()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--customers",type=int,default=1000)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--output")
    a=p.parse_args()
    book=generate_book(a.customers,a.seed)
    print(json.dumps(validate_book(book),indent=2))
    if a.output:
        with open(a.output,"w",encoding="utf-8") as f:
            json.dump(book,f,indent=2)

if __name__=="__main__":
    main()
