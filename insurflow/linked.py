"""Policy-linked synthetic service events, distinct from recorded billing contacts."""
from collections import defaultdict
from dataclasses import asdict
from datetime import date, datetime, time, timedelta, timezone
import random
from .model import Event
from .diagnosis import REASONS
from .lifecycle import validate_book

def generate_linked(book, n=1000, seed=42):
    validate_book(book)
    if type(n) is not int or not 0<=n<=100000:
        raise ValueError("Invalid case count")
    if not book["policies"]:
        if n:
            raise ValueError("No insured policies available")
        return []
    rng=random.Random(seed+301)
    customers={c["id"]:c for c in book["customers"]}
    rows=[]
    for i in range(n):
        p=rng.choice(book["policies"])
        support=customers[p["customer_id"]]["support_required"]
        start,end=(date.fromisoformat(p[k]) for k in ("start","end"))
        # Reserve one full day for the generated activity sequence.
        day=start+timedelta(days=rng.randrange(min(90,(end-start).days-1)))
        t=datetime.combine(day,time.min,tzinfo=timezone.utc)+timedelta(minutes=rng.randrange(1440))
        case=f"LC{i:07d}"
        channel=rng.choice(("web","phone"))
        activities=[("request_received",0,channel,None)]
        if channel=="web" and rng.random()<(.40 if support else .18):
            reason=rng.choices(REASONS,weights=(35,25,15,15,10))[0]
            activities.extend([("digital_incomplete",rng.randint(1,8),"web",reason),
                               ("contact_received",rng.randint(5,45),"phone",None)])
        activities.append(("review",rng.randint(3,25),"phone" if support else channel,None))
        if rng.random()<.12:
            activities.extend([("exception",rng.randint(2,15),"backoffice",None),
                               ("review",rng.randint(4,30),"backoffice",None)])
        if rng.random()<.95:
            activities.append(("resolved",0,"system",None))
        for j,(activity,duration,ch,reason) in enumerate(activities):
            row=asdict(Event(f"{case}-{j}",case,p["id"],t.isoformat(),activity,ch,support,duration))
            row.update(customer_id=p["customer_id"],product=p["product"],failure_reason=reason)
            rows.append(row)
            t+=timedelta(minutes=duration+rng.randint(1,60))
    validate_linked(book,rows)
    return rows

def validate_linked(book,records):
    policies={p["id"]:p for p in book["policies"]}
    customers={c["id"]:c for c in book["customers"]}
    cases=defaultdict(list)
    ids=set()
    for r in records:
        if r["event_id"] in ids:
            raise ValueError("Duplicate service event")
        ids.add(r["event_id"])
        p=policies.get(r["policy_id"])
        if not p or p["customer_id"]!=r["customer_id"] or p["product"]!=r["product"]:
            raise ValueError("Servicing policy ownership mismatch")
        if customers[r["customer_id"]]["support_required"]!=r["support_required"]:
            raise ValueError("Servicing support cohort mismatch")
        t=datetime.fromisoformat(r["timestamp"])
        if t.tzinfo is None or not p["start"]<=str(t.astimezone(timezone.utc).date())<p["end"]:
            raise ValueError("Servicing event outside term")
        if type(r["duration_minutes"]) is not int or r["duration_minutes"]<0:
            raise ValueError("Invalid duration")
        if (r["activity"]=="digital_incomplete") != (r["failure_reason"] in REASONS):
            raise ValueError("Invalid failure reason")
        cases[r["case_id"]].append(r)
    for events in cases.values():
        events.sort(key=lambda r:(r["timestamp"],r["event_id"]))
        if len({r["policy_id"] for r in events})!=1 or events[0]["activity"]!="request_received" or sum(r["activity"]=="request_received" for r in events)!=1:
            raise ValueError("Invalid servicing case")
        failures=[r for r in events if r["activity"]=="digital_incomplete"]
        contacts=[r for r in events if r["activity"]=="contact_received"]
        if len(failures)>1 or len(contacts)>1 or bool(failures)!=bool(contacts) or (failures and (events[0]["channel"]!="web" or failures[0]["timestamp"]>=contacts[0]["timestamp"])):
            raise ValueError("Invalid digital fallback")
        resolved=[i for i,r in enumerate(events) if r["activity"]=="resolved"]
        if resolved and resolved!=[len(events)-1]:
            raise ValueError("Invalid resolution order")
    return cases

def service_summary(book,records,product="all"):
    if product not in ("all","home","motor"):
        raise ValueError("Unknown product")
    cases=validate_linked(book,records)
    policies={p["id"]:p for p in book["policies"]}
    def blank():
        return {"cases":0,"digital_starts":0,"incomplete":0,"resolved":0,"fallback_minutes":0}
    by_month=defaultdict(blank);by_product=defaultdict(blank);by_support=defaultdict(blank)
    by_policy=defaultdict(blank)
    for events in cases.values():
        first=events[0]
        if product!="all" and first["product"]!=product:
            continue
        month=first["timestamp"][:7]
        for group in (by_month[month],by_product[first["product"]],
                      by_support["support" if first["support_required"] else "other"],by_policy[first["policy_id"]]):
            group["cases"]+=1
            group["digital_starts"]+=first["channel"]=="web"
            group["incomplete"]+=any(r["activity"]=="digital_incomplete" for r in events)
            group["resolved"]+=events[-1]["activity"]=="resolved"
            group["fallback_minutes"]+=sum(r["duration_minutes"] for r in events if r["activity"]=="contact_received")
    def decorate(r):
        return {**r,"incomplete_rate":r["incomplete"]/r["digital_starts"] if r["digital_starts"] else None,
                "resolution_rate":r["resolved"]/r["cases"] if r["cases"] else None}
    total=blank()
    for r in by_policy.values():
        for k in total:
            total[k]+=r[k]
    return {"product":product,"totals":decorate(total),"linked_policies":len(by_policy),
            "linked_customers":len({policies[k]["customer_id"] for k in by_policy}),
            "monthly":[{"month":k,**decorate(v)} for k,v in sorted(by_month.items())],
            "products":[{"product":k,**decorate(v)} for k,v in sorted(by_product.items())],
            "cohorts":[{"cohort":k,**decorate(v)} for k,v in sorted(by_support.items())],
            "policy_preview":[{"policy_id":k,"customer_id":policies[k]["customer_id"],
                               "product":policies[k]["product"],**decorate(v)}
                              for k,v in sorted(by_policy.items(),key=lambda item:(-item[1]["fallback_minutes"],item[0]))[:20]],
            "limitations":["Fictional service cases share actual synthetic customer and policy keys.",
                           "Service contacts are distinct from the source billing contact records; do not sum them as unique customer contacts.",
                           "Monthly data describes case start dates, not an intervention time series."]}
