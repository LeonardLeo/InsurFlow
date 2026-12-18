"""Portable, synthetic-only source contract. No live insurer connector."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
from .http_input import read_object
from .snapshot import MemorySource,manifest_for,check_manifest,import_snapshot
from .ingestion import TABLES,IngestionError
from .lifecycle import generate_book,validate_book
from .evidence import fingerprint

SCHEMA="insurflow-interchange-v1"
MAX_BYTES=50_000_000
FIELDS={
 "customers":"id support_required",
 "quotes":"id customer_id date product premium_pence purchased",
 "policies":"id quote_id customer_id product start end scheduled_end status annual_premium_pence",
 "payments":"id policy_id date amount_pence status",
 "adjustments":"id policy_id date kind status",
 "claims":"id policy_id incident_date reported_date status",
 "contacts":"id policy_id payment_id date reason minutes",
 "renewals":"id policy_id offer_date outcome"}
PREFIX=dict(zip(TABLES,("CU","QU","PO","PY","AD","CL","CO","RE")))
IDENTIFIER=re.compile(r"[A-Z]{2}[0-9]{7}(?:-[a-z0-9]{1,20})?")
ENUMS={"product":("home","motor"),"kind":("address","contact_details","cover_change"),
       "reason":("payment_failure",),"outcome":("accepted","declined")}
STATUS={"policies":("cancelled","expired"),"payments":("paid","failed"),
        "adjustments":("completed","referred"),"claims":("reported")}

def check_book(book):
    if not isinstance(book,dict) or set(book)!=set(TABLES):
        raise ValueError("Unexpected interchange tables")
    for table,rows in book.items():
        if not isinstance(rows,list) or len(rows)>100000:
            raise ValueError("Invalid table inventory: "+table)
        required=set(FIELDS[table].split())
        for r in rows:
            if not isinstance(r,dict) or set(r) not in (required,required|{"retry_of"}) or ("retry_of" in r and table!="payments"):
                raise ValueError("Unexpected or missing fields: "+table)
            for k,v in r.items():
                if k=="id" or k.endswith("_id") or k=="retry_of":
                    if not isinstance(v,str) or not IDENTIFIER.fullmatch(v):
                        raise ValueError("Invalid synthetic identifier: "+table)
                    prefix=PREFIX[table] if k=="id" else {"customer_id":"CU","quote_id":"QU","policy_id":"PO","payment_id":"PY","retry_of":"PY"}[k]
                    if not v.startswith(prefix):raise ValueError("Incorrect identifier type: "+table)
                elif k in ("support_required","purchased"):
                    if type(v) is not bool:raise ValueError("Expected Boolean: "+k)
                elif k.endswith("_pence") or k=="minutes":
                    if type(v) is not int or not 1<=v<=(1440 if k=="minutes" else 100000000):
                        raise ValueError("Invalid positive integer: "+k)
                elif k in ("date","start","end","scheduled_end","incident_date","reported_date","offer_date"):
                    if not isinstance(v,str) or len(v)!=10 or date.fromisoformat(v).isoformat()!=v:
                        raise ValueError("Expected ISO calendar date: "+k)
                elif k=="status":
                    if v not in STATUS[table]:raise ValueError("Invalid status: "+table)
                elif k in ENUMS:
                    if v not in ENUMS[k]:raise ValueError("Invalid category: "+k)
    validate_book(book)
    # The current ledger assumes one purchased quote per policy and one renewal offer.
    for table,key in (("policies","quote_id"),("renewals","policy_id")):
        values=[r[key] for r in book[table]]
        if len(set(values))!=len(values):raise ValueError("Duplicate relationship: "+table)
    purchased={r["id"] for r in book["quotes"] if r["purchased"]}
    if purchased!={r["quote_id"] for r in book["policies"]}:
        raise ValueError("Purchased quote coverage does not reconcile")
    # The current projection supports the first instalment and a linked retry,
    # not a complete historical payment ledger. Reject unsupported records.
    policies={p["id"]:p for p in book["policies"]}
    if any((date.fromisoformat(p["scheduled_end"])-date.fromisoformat(p["start"])).days<12 for p in policies.values()):
        raise ValueError("Scheduled term too short for twelve-period ledger")
    originals=[r for r in book["payments"] if "retry_of" not in r]
    if len({r["policy_id"] for r in originals})!=len(originals) or any(r["date"]!=policies[r["policy_id"]]["start"] for r in originals):
        raise ValueError("Portable source supports one original initial instalment per policy")
    retries=[r["retry_of"] for r in book["payments"] if "retry_of" in r]
    if len(set(retries))!=len(retries):raise ValueError("Duplicate payment retry")
    for r in book["payments"]:
        if "retry_of" in r and r["status"]!="paid":raise ValueError("Unsupported retry outcome")
    return book

def pack(book):
    check_book(book)
    result={"schema":SCHEMA,"classification":"synthetic-only","manifest":manifest_for(book),"book":book}
    result["package_id"]=fingerprint(result)
    return result

class FileSource(MemorySource):
    """Read one bounded JSON file, validate its declared content, and pin it."""
    def __init__(self,path):
        with open(path,"rb") as f:raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError("Interchange file exceeds 50 MB")
        try:
            data=read_object(raw)
            if set(data)!={"schema","classification","manifest","book","package_id"} or data["schema"]!=SCHEMA or data["classification"]!="synthetic-only":
                raise ValueError("Invalid synthetic interchange envelope")
            if data["package_id"]!=fingerprint({k:v for k,v in data.items() if k!="package_id"}):
                raise ValueError("Package fingerprint mismatch")
            check_manifest(data["manifest"])
            check_book(data["book"])
            if manifest_for(data["book"])!=data["manifest"]:raise ValueError("Package manifest differs from records")
        except (IngestionError,TypeError,KeyError,OverflowError,RecursionError) as exc:
            raise ValueError("Invalid interchange content") from exc
        super().__init__(data["book"])
        self.package_id=data["package_id"]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    e=sub.add_parser("generate");e.add_argument("path",type=Path);e.add_argument("--customers",type=int,default=1000);e.add_argument("--seed",type=int,default=42)
    v=sub.add_parser("verify");v.add_argument("path",type=Path)
    a=p.parse_args()
    if a.command=="generate":
        if not 100<=a.customers<=10000:p.error("customers must be 100..10000")
        data=pack(generate_book(a.customers,a.seed))
        with a.path.open("x",encoding="utf-8") as f:json.dump(data,f,indent=2,allow_nan=False)
        print(json.dumps({"package_id":data["package_id"],"snapshot_id":data["manifest"]["snapshot_id"]}))
    else:
        source=FileSource(a.path);_,counts,snapshot=import_snapshot(source.get)
        print(json.dumps({"package_id":source.package_id,"snapshot":snapshot,"counts":counts},indent=2))

if __name__=="__main__":main()
