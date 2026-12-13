"""Supplemental fictional transaction and claim history; never source cash or actual outcomes."""
import argparse
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import random
from .interchange import check_book
from .snapshot import manifest_for

SCHEMA = "insurflow-market-history-v1"
AS_OF = "2025-12-31"
MOTOR_PAID_MEAN = 490000  # ABI 2024 private motor paid-claim average, historical anchor.
HOME_PAID_MEAN = 350000  # Illustrative only; not an industry statistic.
MOTOR_SOURCE = "https://www.abi.org.uk/media-hub/news-post/motor-claims-hit-record-117-billion-in-2024"


def payment_history(policy, payments, cutoff, seed):
    """Original-term charges and synthetic receipts; preserve source first attempts."""
    start, end, scheduled = (date.fromisoformat(policy[k]) for k in ("start", "end", "scheduled_end"))
    span = (scheduled-start).days
    premium = policy["annual_premium_pence"]
    earned = premium*(end-start).days//span
    due = []
    for i in range(12):
        when = start+timedelta(days=span*i//12)
        if when >= end:
            break
        due.append((when, premium//12+(premium%12 if i==11 else 0)))
    adjustment = earned-sum(v for _,v in due)
    rng = random.Random(f"{seed}:payments:{policy['id']}")
    stressed = any(r["status"]=="failed" for r in payments)
    for i,(when, amount) in enumerate(due):
        if when > cutoff:
            break
        iid = f"{policy['id']}-H{i+1:02d}"
        def row(event_id, at, kind, value, origin):
            return {"id":event_id,"policy_id":policy["id"],"product":policy["product"],"invoice_id":iid,
                    "date":str(at),"kind":kind,"amount_pence":value,"origin":origin}
        charge = amount+(adjustment if i==len(due)-1 else 0)
        yield row(iid, when, "charge", charge, "generated_schedule")
        if i==0:
            for payment in payments:
                at = date.fromisoformat(payment["date"])
                if at<=cutoff:
                    yield row(payment["id"], at, "failed" if payment["status"]=="failed" else "recovery" if "retry_of" in payment else "receipt", payment["amount_pence"], "original_synthetic_source")
            continue
        # Later payment behaviour is an explicit fictional scenario, not a projection of all-paid receipts.
        fail = rng.random()<(.22 if stressed else .045)
        recovered = rng.random()<(.62 if stressed else .86)
        retry_at = when+timedelta(days=rng.randint(2,14))
        yield row(iid+"-attempt", when, "failed" if fail else "receipt", charge, "supplemental_scenario")
        if fail and recovered and retry_at<end and retry_at<=cutoff:
            yield row(iid+"-retry", retry_at, "recovery", charge, "supplemental_scenario")


def claim_history(policy, claim, cutoff, seed):
    reported = date.fromisoformat(claim["reported_date"])
    if reported>cutoff:
        return None
    rng = random.Random(f"{seed}:claims:{claim['id']}")
    product = policy["product"]
    decision = reported+timedelta(days=rng.randint(2,60))
    accepted = rng.random()<(.68 if product=="home" else .95)
    settled = decision+timedelta(days=rng.randint(1,90))
    severity = rng.choices((20,50,100,250,800), weights=(30,30,25,12,3))[0]
    amount = (MOTOR_PAID_MEAN if product=="motor" else HOME_PAID_MEAN)*severity//100
    status = "open" if decision>cutoff else "declined" if not accepted else "accepted_pending" if settled>cutoff else "settled"
    return {"id":claim["id"],"policy_id":policy["id"],"product":product,
            "reported_date":str(reported),"decision_date":str(decision) if decision<=cutoff else None,
            "settled_date":str(settled) if status=="settled" else None,"status":status,
            "payout_pence":amount if status=="settled" else 0,"origin":"supplemental_scenario"}


def report(book, as_of=AS_OF, seed=42, *, emit=None):
    if type(seed) is not int or not isinstance(as_of,str) or date.fromisoformat(as_of).isoformat()!=as_of:
        raise ValueError("Invalid history cutoff or seed")
    cutoff = date.fromisoformat(as_of)
    check_book(book)
    source_id = manifest_for(book)["snapshot_id"]
    payments = defaultdict(list)
    claims = defaultdict(list)
    for row in book["payments"]:
        payments[row["policy_id"]].append(row)
    for row in book["claims"]:
        claims[row["policy_id"]].append(row)
    def blank():
        return dict(payment_rows=0,charges=0,original_payment_rows=0,supplemental_payment_rows=0,failed_attempts=0,
                    receipts=0,recoveries=0,billed_pence=0,collected_pence=0,outstanding_pence=0,credit_pence=0,
                    reported_claims=0,open=0,declined=0,accepted_pending=0,settled=0,payout_pence=0)
    groups = {p:blank() for p in ("home","motor")}
    h = sha256()
    def publish(table, row):
        raw = json.dumps({"table":table,"row":row},sort_keys=True,separators=(",",":"),allow_nan=False)
        h.update(raw.encode()+b"\n")
        if emit is not None:
            emit(raw+"\n")
    h.update(json.dumps([SCHEMA,source_id,as_of,seed],separators=(",",":")).encode()+b"\n")
    for p in book["policies"]:
        totals = groups[p["product"]]
        billed=collected=0
        for row in payment_history(p,payments[p["id"]],cutoff,seed):
            publish("payment_history",row)
            totals["payment_rows"]+=1
            kind,amount=row["kind"],row["amount_pence"]
            if kind=="charge":
                totals["charges"]+=1
                billed+=amount
            else:
                totals["original_payment_rows" if row["origin"]=="original_synthetic_source" else "supplemental_payment_rows"]+=1
                if kind=="failed":
                    totals["failed_attempts"]+=1
                else:
                    totals["receipts"]+=1
                    totals["recoveries"]+=int(kind=="recovery")
                    collected+=amount
        totals["billed_pence"]+=billed
        totals["collected_pence"]+=collected
        totals["outstanding_pence"]+=max(0,billed-collected)
        totals["credit_pence"]+=max(0,collected-billed)
        for c in claims[p["id"]]:
            row=claim_history(p,c,cutoff,seed)
            if row is None:
                continue
            publish("claim_history",row)
            totals["reported_claims"]+=1
            totals[row["status"]]+=1
            totals["payout_pence"]+=row["payout_pence"]
    totals={k:sum(g[k] for g in groups.values()) for k in blank()}
    for g in [totals,*groups.values()]:
        if g["billed_pence"]-g["collected_pence"]!=g["outstanding_pence"]-g["credit_pence"]:
            raise ValueError("Historical scenario balance does not reconcile")
        if g["reported_claims"]!=sum(g[s] for s in ("open","declined","accepted_pending","settled")):
            raise ValueError("Claim status totals do not reconcile")
        g["mean_settled_payout_pence"]=g["payout_pence"]/g["settled"] if g["settled"] else None
    return {"schema":SCHEMA,"source_snapshot_id":source_id,"history_id":h.hexdigest(),"as_of":as_of,"seed":seed,
            "totals":totals,"by_product":groups,"motor_paid_claim_anchor_pence":MOTOR_PAID_MEAN,"motor_anchor_source":MOTOR_SOURCE,
            "boundary":"Generated historical scenario, original policy terms only. Later receipts and claim outcomes are invented, not source observations. Motor paid-claim mean anchor is historical ABI 2024; home severity and all behavioural rates are illustrative. No actual cash, reserves, amendment repricing, renewal transactions or regulatory value measure is established."}


def main():
    from .market_population import generate_population
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--customers",type=int,default=75000)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--as-of",default=AS_OF)
    p.add_argument("--output",type=Path,help="Optional supplemental JSONL transaction and claim rows")
    a=p.parse_args()
    book=generate_population(a.customers,a.seed)
    if a.output:
        with a.output.open("x",encoding="utf-8",newline="\n") as stream:
            result=report(book,a.as_of,a.seed,emit=stream.write)
    else:
        result=report(book,a.as_of,a.seed)
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
