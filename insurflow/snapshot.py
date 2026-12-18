"""Versioned synthetic source adapter with content and pagination reconciliation.

The manifest is an integrity contract, not an authenticated statement of truth.
"""
from copy import deepcopy
from hashlib import sha256
import json
from urllib.parse import urlsplit
from .ingestion import TABLES, ingest, IngestionError
from .integration import response
from .lifecycle import validate_book

SCHEMA="insurflow-snapshot-v1"

def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def manifest_for(book):
    if set(book)!=set(TABLES):
        raise ValueError("Unexpected source tables")
    validate_book(book)
    tables={k:{"count":len(book[k]),"sha256":digest(book[k])} for k in TABLES}
    body={"schema":SCHEMA,"source":"synthetic","tables":tables}
    return {**body,"snapshot_id":digest(body)}

class MemorySource:
    """An immutable-by-interface, in-process adapter for the fictional API."""
    def __init__(self,book):
        self._book=deepcopy(book)
        self._manifest=manifest_for(self._book)

    def get(self,path):
        if path=="/v1/snapshot":
            return deepcopy(self._manifest)
        code,payload=response(self._book,path)
        if code!=200:
            raise IngestionError("Source returned "+str(code))
        return {**deepcopy(payload),"snapshot_id":self._manifest["snapshot_id"]}

def check_manifest(m):
    if not isinstance(m,dict) or set(m)!={"schema","source","tables","snapshot_id"} or m["schema"]!=SCHEMA or m["source"]!="synthetic":
        raise IngestionError("Invalid snapshot manifest")
    if not isinstance(m["tables"],dict) or set(m["tables"])!=set(TABLES):
        raise IngestionError("Invalid snapshot table inventory")
    for v in m["tables"].values():
        if (not isinstance(v,dict) or set(v)!={"count","sha256"} or type(v["count"]) is not int
            or not 0<=v["count"]<=100000 or not isinstance(v["sha256"],str)
            or len(v["sha256"])!=64 or any(c not in "0123456789abcdef" for c in v["sha256"])):
            raise IngestionError("Invalid table digest or count")
    if m["snapshot_id"]!=digest({k:v for k,v in m.items() if k!="snapshot_id"}):
        raise IngestionError("Manifest fingerprint mismatch")

def import_snapshot(get,limit=100):
    """Require the same source revision throughout, then verify every table."""
    before=deepcopy(get("/v1/snapshot"))
    check_manifest(before)
    def pinned(path):
        page=get(path)
        if not isinstance(page,dict) or page.get("snapshot_id")!=before["snapshot_id"]:
            raise IngestionError("Source revision changed during import")
        table=urlsplit(path).path.split("/")[-1]
        if page.get("total")!=before["tables"][table]["count"]:
            raise IngestionError("Page total differs from snapshot manifest: "+table)
        return page
    book,counts=ingest(pinned,limit)
    for k in TABLES:
        try:
            actual=digest(book[k])
        except (ValueError,TypeError) as exc:
            raise IngestionError("Invalid canonical record: "+k) from exc
        if actual!=before["tables"][k]["sha256"]:
            raise IngestionError("Content digest mismatch: "+k)
    after=get("/v1/snapshot")
    check_manifest(after)
    if before!=after:
        raise IngestionError("Source changed before import completed")
    return book,counts,{"snapshot_id":before["snapshot_id"],"schema":SCHEMA,
                       "tables":before["tables"],"status":"verified",
                       "limitations":["Content and revision verified against the source manifest.",
                       "Manifest authenticity and source correctness are not independently established."]}

class HttpSource:
    """Loopback HTTP adapter for the same synthetic contract, never a live insurer."""
    def __init__(self,port):
        if type(port) is not int or not 1<=port<=65535:
            raise ValueError("Invalid local source port")
        self.base="http://127.0.0.1:"+str(port)
    def get(self,path):
        from .ingestion import fetch_json
        return fetch_json(self.base,path)
