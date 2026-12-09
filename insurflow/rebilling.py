"""Recalculate fictional instalments after effective-date contractual amendments.

A forecast of obligations, not an executed invoice or payment ledger.
"""
from collections import defaultdict
from datetime import date,timedelta
from .amendments import baseline,version_contract,projected_contract
from .lifecycle import validate_book

def distribute(total,dates):
    if total<0 or not dates:
        raise ValueError("Invalid instalment allocation")
    # Spread residual pennies deterministically, never create negative instalments.
    return [{"date":str(day),"amount_pence":total//len(dates)+(i<total%len(dates)),
             "kind":"instalment"} for i,day in enumerate(dates)]

def reprice(policy,contract,payments=()):
    start,end,scheduled=(date.fromisoformat(policy[k]) for k in ("start","end","scheduled_end"))
    if contract["policy_id"]!=policy["id"] or contract["initial"]!=baseline(policy):
        raise ValueError("Contract does not match policy baseline")
    # Reconstruct from explicit changes rather than trust a supplied earned total.
    changes=[]
    for row in contract["adjustments"]:
        changes.append({"id":"|".join(row["amendment_ids"]),"date":row["effective_date"],
                        "changes":{k:v for k,v in row["after"].items() if row["before"][k]!=v} or
                                  {"annual_premium_pence":row["after"]["annual_premium_pence"]}})
    checked=version_contract(policy,baseline(policy),changes)
    def without_ids(rows):
        return [{k:v for k,v in row.items() if k!="amendment_ids"} for row in rows]
    if (any(checked[k]!=contract[k] for k in ("base_earned_pence","amended_earned_pence","net_adjustment_pence","covered_days","scheduled_days"))
        or without_ids(checked["versions"])!=without_ids(contract["versions"])
        or without_ids(checked["adjustments"])!=without_ids(contract["adjustments"])):
        raise ValueError("Contract premium totals do not reconcile")
    span=(scheduled-start).days
    dates=sorted({start+timedelta(days=span*i//12) for i in range(12) if start+timedelta(days=span*i//12)<end})
    base=contract["base_earned_pence"]
    target=base
    future=distribute(base,dates)
    posted=[]
    revisions=[]
    for amendment in checked["adjustments"]:
        when=amendment["effective_date"]
        # Same-day amendment precedes that day's projected charge.
        frozen=[r for r in future if r["date"]<when]
        posted.extend(frozen)
        future=[r for r in future if r["date"]>=when]
        previous=list(future)
        old_target=target
        target+=amendment["adjustment_pence"]
        remaining=target-sum(r["amount_pence"] for r in posted)
        future_dates=[date.fromisoformat(r["date"]) for r in future if r["kind"]=="instalment"]
        # Immediate signed correction if no future instalments or previously
        # projected charges already exceed the new total obligation.
        correction=min(0,remaining) if future_dates else remaining
        if correction:
            posted.append({"date":when,"amount_pence":correction,"kind":"credit_note" if correction<0 else "additional_charge"})
        future=distribute(max(0,remaining),future_dates) if future_dates else []
        revisions.append({"effective_date":when,"previous_target_pence":old_target,"new_target_pence":target,
                          "delta_pence":amendment["adjustment_pence"],"frozen_pence":sum(r["amount_pence"] for r in posted)-correction,
                          "previous_future":previous,"revised_future":list(future),"immediate_correction_pence":correction})
    schedule=sorted(posted+future,key=lambda r:(r["date"],r["kind"]))
    if sum(r["amount_pence"] for r in schedule)!=contract["amended_earned_pence"]:
        raise ValueError("Repriced obligations do not reconcile")
    receipts=[]
    seen=set()
    for p in payments:
        if p["policy_id"]!=policy["id"] or p["id"] in seen or type(p["amount_pence"]) is not int or p["amount_pence"]<0 or p["status"] not in ("paid","failed") or not policy["start"]<=p["date"]<policy["end"]:
            raise ValueError("Invalid source payment")
        seen.add(p["id"])
        if p["status"]=="paid":
            receipts.append({"id":p["id"],"date":p["date"],"amount_pence":p["amount_pence"],"origin":"source_payment"})
    received=sum(r["amount_pence"] for r in receipts)
    balance=target-received
    return {"policy_id":policy["id"],"base_obligation_pence":base,"revised_obligation_pence":target,
            "net_adjustment_pence":target-base,"schedule":schedule,"revisions":revisions,"source_receipts":receipts,
            "recorded_receipts_pence":received,"uncovered_by_recorded_receipts_pence":max(0,balance),
            "excess_recorded_receipts_pence":max(0,-balance),
            "limitations":["Projection of original term only. Known cancellation end is used from the outset; not a historical invoice reconstruction.",
                           "Future instalments are redistributed equally, with nearest-penny contract reconciliation. Same-day amendment precedes charge.",
                           "Previously scheduled charges are frozen; signed credits or additional charges are modelled when necessary.",
                           "Only recorded paid source transactions count as receipts. Uncovered obligations are not arrears or collection forecasts.",
                           "No tax, fees, premium finance, refund execution or real insurer rules. Original records are unchanged."]}

def portfolio_rebilling(book):
    validate_book(book)
    adjustments=defaultdict(list)
    payments=defaultdict(list)
    for a in book["adjustments"]:adjustments[a["policy_id"]].append(a)
    for p in book["payments"]:payments[p["policy_id"]].append(p)
    reports=[reprice(p,projected_contract(p,adjustments[p["id"]]),payments[p["id"]]) for p in book["policies"]]
    fields=("base_obligation_pence","revised_obligation_pence","net_adjustment_pence","recorded_receipts_pence",
            "uncovered_by_recorded_receipts_pence","excess_recorded_receipts_pence")
    totals={k:sum(r[k] for r in reports) for k in fields}
    totals.update(policies=len(reports),amended_policies=sum(bool(r["revisions"]) for r in reports))
    return {"totals":totals,"reports":reports}
