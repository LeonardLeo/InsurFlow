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
from .market_history_terms import term_rows, successor

SCHEMA = "insurflow-market-history-v2"
AS_OF = "2025-12-31"
MOTOR_PAID_MEAN = 490000  # ABI 2024 private motor paid-claim average, historical anchor.
HOME_PAID_MEAN = 350000  # Illustrative only; not an industry statistic.
MOTOR_SOURCE = "https://www.abi.org.uk/media-hub/news-post/motor-claims-hit-record-117-billion-in-2024"


def payment_history(policy, payments, cutoff, seed, *, adjustments=()):
    yield from term_rows(policy, payments, cutoff, seed, adjustments=adjustments)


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
    adjustments = defaultdict(list)
    offers = {r["policy_id"]:r for r in book["renewals"]}
    for row in book["adjustments"]:
        adjustments[row["policy_id"]].append(row)
    for row in book["payments"]:
        payments[row["policy_id"]].append(row)
    for row in book["claims"]:
        claims[row["policy_id"]].append(row)
    def blank():
        return dict(payment_rows=0,charges=0,renewal_terms=0,renewal_payment_rows=0,amendment_charges=0,cancellation_charges=0,original_payment_rows=0,supplemental_payment_rows=0,failed_attempts=0,
                    receipts=0,recoveries=0,billed_pence=0,collected_pence=0,outstanding_pence=0,credit_pence=0,
                    reported_claims=0,open=0,declined=0,accepted_pending=0,settled=0,payout_pence=0)
    groups = {p:blank() for p in ("home","motor")}
    monthly = defaultdict(lambda: dict(charge_pence=0,receipt_pence=0,failed_attempts=0,recoveries=0,
                                       claims_reported=0,claims_settled=0,payout_pence=0))
    h = sha256()
    def publish(table, row):
        raw = json.dumps({"table":table,"row":row},sort_keys=True,separators=(",",":"),allow_nan=False)
        h.update(raw.encode()+b"\n")
        if emit is not None:
            emit(raw+"\n")
    h.update(json.dumps([SCHEMA,source_id,as_of,seed],separators=(",",":")).encode()+b"\n")
    for p in book["policies"]:
        totals = groups[p["product"]]
        original = payment_history(p,payments[p["id"]],cutoff,seed,adjustments=adjustments[p["id"]])
        offer=offers.get(p["id"])
        renewed=successor(p,offer,seed)
        terms=[original]
        if renewed and renewed["start"]<=as_of:
            totals["renewal_terms"]+=1
            terms.append(term_rows(renewed,[],cutoff,seed,offer_id=offer["id"]))
        for term in terms:
            billed=collected=0
            for row in term:
                publish("payment_history",row)
                totals["payment_rows"]+=1
                totals["renewal_payment_rows"]+=int(row["renewal_offer_id"] is not None)
                month=monthly[(row["product"],row["date"][:7])]
                kind,amount=row["kind"],row["amount_pence"]
                if kind=="charge":
                    totals["charges"]+=1
                    billed+=amount
                    month["charge_pence"]+=amount
                    totals["amendment_charges"]+=int(row["origin"]=="generated_amendment_adjustment")
                    totals["cancellation_charges"]+=int(row["origin"]=="generated_cancellation_adjustment")
                else:
                    totals["original_payment_rows" if row["origin"]=="original_synthetic_source" else "supplemental_payment_rows"]+=1
                    if kind=="failed":
                        totals["failed_attempts"]+=1
                        month["failed_attempts"]+=1
                    else:
                        totals["receipts"]+=1
                        totals["recoveries"]+=int(kind=="recovery")
                        collected+=amount
                        month["receipt_pence"]+=amount
                        month["recoveries"]+=int(kind=="recovery")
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
            monthly[(p["product"],row["reported_date"][:7])]["claims_reported"]+=1
            if row["status"]=="settled":
                month=monthly[(p["product"],row["settled_date"][:7])]
                month["claims_settled"]+=1
                month["payout_pence"]+=row["payout_pence"]
    totals={k:sum(g[k] for g in groups.values()) for k in blank()}
    for g in [totals,*groups.values()]:
        if g["billed_pence"]-g["collected_pence"]!=g["outstanding_pence"]-g["credit_pence"]:
            raise ValueError("Historical scenario balance does not reconcile")
        if g["reported_claims"]!=sum(g[s] for s in ("open","declined","accepted_pending","settled")):
            raise ValueError("Claim status totals do not reconcile")
        g["mean_settled_payout_pence"]=g["payout_pence"]/g["settled"] if g["settled"] else None
    months=[]
    balances=defaultdict(int)
    observed_months=sorted({month for _,month in monthly})
    for product,month in ((p,m) for p in groups for m in observed_months):
        flow=monthly[(product,month)]
        opening=balances[product]
        balances[product]+=flow["charge_pence"]-flow["receipt_pence"]
        months.append(dict(product=product,month=month,opening_net_pence=opening,closing_net_pence=balances[product],**flow))
    for product,g in groups.items():
        rows=[m for m in months if m["product"]==product]
        for field,key in (("charge_pence","billed_pence"),("receipt_pence","collected_pence"),("failed_attempts","failed_attempts"),("recoveries","recoveries"),("claims_reported","reported_claims"),("claims_settled","settled"),("payout_pence","payout_pence")):
            if sum(m[field] for m in rows)!=g[key]:
                raise ValueError("Monthly history does not reconcile: "+field)
        if balances[product]!=g["outstanding_pence"]-g["credit_pence"]:
            raise ValueError("Monthly closing balance does not reconcile")
    return {"schema":SCHEMA,"monthly":months,"source_snapshot_id":source_id,"history_id":h.hexdigest(),"as_of":as_of,"seed":seed,
            "totals":totals,"by_product":groups,"motor_paid_claim_anchor_pence":MOTOR_PAID_MEAN,"motor_anchor_source":MOTOR_SOURCE,
            "boundary":"Generated historical scenario, original terms and one hypothetical accepted successor. Later receipts and claim outcomes are invented, not source observations. Signed amendment and cancellation charges use fictional contract rules on their effective dates. Motor paid-claim mean anchor is historical ABI 2024; home severity and all behavioural rates are illustrative. No actual cash, refunds, renewal claims, reserves or regulatory value measure is established."}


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
