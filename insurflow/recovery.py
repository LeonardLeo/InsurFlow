"""Offline sealed-history copy and checkpoint verification, synthetic local use."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
from .security import Access
from .sealed_audit import SealedAudit,AuditIntegrityError
from .http_input import read_object

def copy_verified(source,destination,key,checkpoint):
    """Copy a stopped workspace's SQLite database, then verify its exact trusted head.

    Destination must not exist. Neither credentials nor audit keys are copied.
    A successful copy can serve as backup or a new restore path.
    """
    src=Path(source);dst=Path(destination)
    if not src.is_file() or src.is_symlink() or src.resolve()==dst.resolve():
        raise ValueError("Expected a separate regular source database")
    if os.name!="nt" and (src.stat().st_mode&0o077 or src.stat().st_uid!=os.geteuid()):
        raise ValueError("Source must belong to owner and be owner-only")
    if not isinstance(checkpoint,dict) or set(checkpoint)!={"entries","head_mac"} or type(checkpoint["entries"]) is not int or checkpoint["entries"]<0:
        raise ValueError("Expected independently retained checkpoint")
    if not isinstance(key,bytes) or len(key)!=32:raise ValueError("Invalid audit key")
    fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
    try:
        # SQLite backup includes committed WAL content; do not copy raw DB bytes.
        source_db=sqlite3.connect(src.resolve().as_uri()+"?mode=ro",uri=True,timeout=5)
        try:
            names={r[0] for r in source_db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"investigations","evidence_seals"}<=names:raise AuditIntegrityError("Source is not sealed history")
            dest_db=sqlite3.connect(dst,timeout=5)
            try:
                source_db.backup(dest_db,pages=64,sleep=.05)
                if dest_db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
                    raise AuditIntegrityError("Database integrity check failed")
            finally:dest_db.close()
        finally:source_db.close()
        audit=SealedAudit(dst,key)
        try:
            state=audit.verify()
            if state["entries"]!=checkpoint["entries"] or state["head_mac"]!=checkpoint["head_mac"]:
                raise AuditIntegrityError("Copied history does not match exact retained checkpoint")
        finally:audit.close()
        return {"status":"verified_copy","entries":state["entries"],"head_mac":state["head_mac"],
                "limitations":["Offline copy only; stop writers before capturing checkpoint and copying.",
                               "Retain the trusted checkpoint and credential key separately. No encryption or external authenticity.",
                               "Recovery does not overwrite or activate an existing database."]}
    except BaseException:
        dst.unlink(missing_ok=True)
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("destination",type=Path)
    p.add_argument("--access-config",required=True,type=Path)
    p.add_argument("--checkpoint",required=True,type=Path)
    p.add_argument("--offline",required=True,action="store_true")
    a=p.parse_args()
    with a.checkpoint.open("rb") as f:raw=f.read(4097)
    if len(raw)>4096:p.error("Checkpoint exceeds 4 KB")
    print(json.dumps(copy_verified(a.source,a.destination,Access.from_file(a.access_config).audit_key,read_object(raw)),indent=2))
if __name__=="__main__":main()
