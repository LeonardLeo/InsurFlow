"""Explicit synthetic policy journal: knowledge-time replay and dated obligations.

The original source has no recording timestamps. Never infer them from that source.
This is a separate fictional accounting experiment, not an administration system.
"""
from datetime import date, timedelta
from fractions import Fraction
from collections import defaultdict
from copy import deepcopy
import argparse
import json
from pathlib import Path
from .amendments import baseline, version_contract, rounded_pence, FIELDS
from .rebilling import distribute
from .evidence import fingerprint

SCHEMA = "insurflow-temporal-billing-v1"


def day(value):
    if not isinstance(value, str):
        raise ValueError("Expected ISO calendar date")
    try:
        d = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Expected ISO calendar date") from exc
    if str(d) != value:
        raise ValueError("Expected canonical YYYY-MM-DD date")
    return d


def code(value):
    return isinstance(value, str) and 1 <= len(value) <= 80 and all(
        c.isascii() and (c.isalnum() or c in "-_") for c in value)


def amount(value):
    return type(value) is int and 0 <= value <= 100000000


def validate(policy, events, cash):
    if not isinstance(policy, dict) or set(policy) != {"id", "product", "start", "scheduled_end", "annual_premium_pence"}:
        raise ValueError("Expected explicit inception policy")
    if not code(policy["id"]) or policy["product"] not in ("home", "motor") or not amount(policy["annual_premium_pence"]):
        raise ValueError("Invalid inception values")
    start, scheduled = day(policy["start"]), day(policy["scheduled_end"])
    if not 12 <= (scheduled-start).days <= 366:
        raise ValueError("Scheduled term must be 12..366 days")
    if not isinstance(events, list) or not isinstance(cash, list) or len(events)>100 or len(cash)>1000:
        raise ValueError("Journal size outside prototype bounds")
    seen = set()
    for row in events:
        if not isinstance(row, dict) or set(row) != {"id", "kind", "effective", "recorded", "changes"}:
            raise ValueError("Invalid contract journal row")
        if not code(row["id"]) or row["id"] in seen:
            raise ValueError("Duplicate or invalid journal identity")
        seen.add(row["id"])
        effective, recorded = day(row["effective"]), day(row["recorded"])
        if not start <= effective < scheduled or recorded < start:
            raise ValueError("Invalid contract journal dates")
        if row["kind"] == "amendment":
            changes = row["changes"]
            if not isinstance(changes, dict) or not changes or set(changes)-set(FIELDS):
                raise ValueError("Invalid amendment changes")
            # Validate individual fields independently of unrelated future events.
            for k,v in changes.items():
                if k == "annual_premium_pence" and not amount(v):
                    raise ValueError("Invalid annual premium")
                if k in ("excess_pence","cover_limit_pence") and (
                    type(v) is not int or not 0 <= v <= 100000000000 or (k=="cover_limit_pence" and not v)):
                    raise ValueError("Invalid cover or excess")
                if k=="risk_zone" and v not in ("A","B","C"):
                    raise ValueError("Invalid risk zone")
                if k=="contact_channel" and v not in ("email","phone","post"):
                    raise ValueError("Invalid contact channel")
        elif row["kind"] == "cancellation":
            if effective <= start or row["changes"] != {}:
                raise ValueError("Cancellation must shorten a nonempty term without changes")
        else:
            raise ValueError("Unsupported contract event")
    for row in cash:
        if not isinstance(row, dict) or set(row) != {"id","kind","date","recorded","amount_pence","receipt_id"}:
            raise ValueError("Invalid cash journal row")
        if not code(row["id"]) or row["id"] in seen or not amount(row["amount_pence"]) or row["amount_pence"] == 0:
            raise ValueError("Invalid cash identity or amount")
        seen.add(row["id"])
        effective, recorded = day(row["date"]), day(row["recorded"])
        if not start <= effective <= recorded:
            raise ValueError("Cash cannot be recorded before its occurrence")
        if row["kind"] == "refund":
            if not code(row["receipt_id"]):
                raise ValueError("Refund requires original receipt identity")
        elif row["kind"] not in ("paid","failed") or row["receipt_id"] is not None:
            raise ValueError("Invalid cash entry kind or receipt reference")
    return start, scheduled


def contract_at(policy, known):
    cancellations = [e for e in known if e["kind"] == "cancellation"]
    if len(cancellations)>1:
        raise ValueError("Multiple cancellations or reinstatement unsupported")
    end = cancellations[0]["effective"] if cancellations else policy["scheduled_end"]
    p = {**policy, "end":end}
    changes = [{"id":e["id"],"date":e["effective"],"changes":e["changes"]}
               for e in known if e["kind"]=="amendment"]
    if any(e["date"]>=end for e in changes):
        raise ValueError("Known amendment conflicts with cancellation; resolve explicitly")
    return version_contract(p, baseline(p), changes), end


def cash_at(known):
    paid = {r["id"]:r for r in known if r["kind"]=="paid"}
    refunded = defaultdict(int)
    for r in known:
        if r["kind"]=="refund":
            original=paid.get(r["receipt_id"])
            if original is None or original["date"]>r["date"] or original["recorded"]>r["recorded"]:
                raise ValueError("Refund must link to an already known paid receipt")
            refunded[original["id"]]+=r["amount_pence"]
            if refunded[original["id"]]>original["amount_pence"]:
                raise ValueError("Refund exceeds original receipt")
    received=sum(r["amount_pence"] for r in paid.values())
    returned=sum(refunded.values())
    return {"received_pence":received,"refunded_pence":returned,"net_receipts_pence":received-returned,
            "failed_attempts":sum(r["kind"]=="failed" for r in known)}


def replay(policy, events, cash, as_of):
    """Exclusive knowledge/valuation cutoff, preserving previous modelled charge rows."""
    start, scheduled=validate(policy,events,cash)
    cutoff=day(as_of)
    if cutoff<start:
        raise ValueError("Cutoff before inception unsupported")
    known=sorted((deepcopy(r) for r in events if day(r["recorded"])<cutoff),key=lambda r:(r["recorded"],r["id"]))
    known_cash=sorted((deepcopy(r) for r in cash if day(r["recorded"])<cutoff),key=lambda r:(r["recorded"],r["id"]))
    initial=policy["annual_premium_pence"]
    span=(scheduled-start).days
    dates=[start+timedelta(days=span*i//12) for i in range(12)]
    future=distribute(initial,dates)
    frozen=[]
    revisions=[]
    applied=[]
    contract,end=contract_at(policy,applied)
    groups=defaultdict(list)
    for e in known:groups[e["recorded"]].append(e)
    for recorded,batch in sorted(groups.items()):
        frozen.extend(r for r in future if r["date"]<recorded)
        frozen_total=sum(r["amount_pence"] for r in frozen)
        prior=contract["amended_earned_pence"]
        applied.extend(batch)
        contract,end=contract_at(policy,applied)
        target=contract["amended_earned_pence"]
        remaining=target-frozen_total
        future_dates=[d for d in dates if recorded<=str(d)<end]
        correction=min(0,remaining) if future_dates else remaining
        if correction:
            frozen.append({"date":recorded,"amount_pence":correction,
                           "kind":"credit_note" if correction<0 else "additional_charge"})
        future=distribute(max(0,remaining),future_dates) if future_dates else []
        revisions.append({"recorded":recorded,"event_ids":[e["id"] for e in batch],
                          "effective_dates":sorted({e["effective"] for e in batch}),
                          "previous_obligation_pence":prior,"new_obligation_pence":target,
                          "preserved_charge_pence":frozen_total,"correction_pence":correction,
                          "future_charge_pence":sum(r["amount_pence"] for r in future)})
    schedule=sorted(frozen+future,key=lambda r:(r["date"],r["kind"]))
    posted=[r for r in schedule if r["date"]<as_of]
    pending=[r for r in schedule if r["date"]>=as_of]
    obligation=contract["amended_earned_pence"]
    posted_total=sum(r["amount_pence"] for r in posted)
    pending_total=sum(r["amount_pence"] for r in pending)
    earned_exact=sum((Fraction(v["state"]["annual_premium_pence"] *
                     max(0,(min(day(v["effective_to"]),cutoff)-day(v["effective_from"])).days),span)
                     for v in contract["versions"]),Fraction(0))
    earned=rounded_pence(earned_exact)
    cash_totals=cash_at(known_cash)
    net=cash_totals["net_receipts_pence"]
    balance=posted_total-net
    totals={**cash_totals,"projected_term_obligation_pence":obligation,
            "earned_to_cutoff_pence":earned,"projected_unearned_pence":obligation-earned,
            "modelled_charges_to_cutoff_pence":posted_total,"future_projected_charges_pence":pending_total,
            "modelled_charge_balance_pence":balance,
            "modelled_charge_balance_debit_pence":max(0,balance),
            "modelled_charge_balance_credit_pence":max(0,-balance)}
    if posted_total+pending_total!=obligation or not 0<=earned<=obligation:
        raise AssertionError("Temporal financial reconciliation failed")
    result={"schema":SCHEMA,"classification":"explicit fictional journal; no source-record reconstruction",
            "policy":deepcopy(policy),"as_of_exclusive":as_of,"known_cover_end_exclusive":end,
            "known_contract_events":known,"known_cash_events":known_cash,"contract_versions":contract["versions"],
            "revisions":revisions,"modelled_charges":posted,"future_projected_charges":pending,"totals":totals,
            "limitations":["Only records strictly before cutoff are known; day-level ordering uses atomic same-day contract changes before charges.",
                           "Retroactive changes restate earned premium, not earlier modelled charge rows. Previously calculated as-of reports remain unchanged.",
                           "Cash records are explicit fictional observations; no automatic payments, refunds or arrears conclusions.",
                           "Daily pro-rata nearest-penny model; no fees, tax, finance, reinstatement or production accounting rules.",
                           "Conflicting changes after a known cancellation require explicit resolution; no silent dropping."]}
    result["report_id"]=fingerprint(result)
    return result


def verify(report):
    if not isinstance(report,dict) or report.get("schema")!=SCHEMA:
        raise ValueError("Invalid temporal report")
    try:
        rebuilt=replay(report["policy"],report["known_contract_events"],report["known_cash_events"],report["as_of_exclusive"])
    except KeyError as exc:
        raise ValueError("Incomplete temporal report") from exc
    if rebuilt!=report:raise ValueError("Temporal report does not reproduce")
    return True


def example():
    return {"policy":{"id":"SYNTHETIC-TEMPORAL-01","product":"home","start":"2024-01-01",
                      "scheduled_end":"2024-12-31","annual_premium_pence":36500},
            "events":[{"id":"A1","kind":"amendment","effective":"2024-02-20","recorded":"2024-04-10",
                       "changes":{"annual_premium_pence":73000}},
                      {"id":"C1","kind":"cancellation","effective":"2024-05-30","recorded":"2024-06-20","changes":{}}],
            "cash":[{"id":"P1","kind":"paid","date":"2024-01-01","recorded":"2024-01-01","amount_pence":3042,"receipt_id":None},
                    {"id":"F1","kind":"failed","date":"2024-01-31","recorded":"2024-01-31","amount_pence":3042,"receipt_id":None},
                    {"id":"P2","kind":"paid","date":"2024-02-03","recorded":"2024-02-03","amount_pence":3042,"receipt_id":None},
                    {"id":"R1","kind":"refund","date":"2024-06-22","recorded":"2024-06-24","amount_pence":1000,"receipt_id":"P2"}]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--as-of",default="2024-07-01")
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    result=replay(**example(),as_of=a.as_of)
    if a.output:
        with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    else:print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":main()
