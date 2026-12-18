"""Owner-operated, transactional registry of verified local synthetic snapshots."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import sqlite3
from .snapshot import import_snapshot,manifest_for,MemorySource,HttpSource
from .lifecycle import generate_book

class RevisionConflict(ValueError):
    pass

class Registry:
    def __init__(self,path):
        self.path=Path(path)
        try:
            fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            os.close(fd)
        except FileExistsError:
            pass
        if os.name!="nt" and self.path.stat().st_mode&0o077:
            raise ValueError("Snapshot registry must be owner-only (chmod 600)")
        self.db=sqlite3.connect(self.path,timeout=10)
        self.db.execute("PRAGMA foreign_keys=ON")
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS snapshots (id TEXT PRIMARY KEY, manifest TEXT NOT NULL, book TEXT NOT NULL, staged_at TEXT NOT NULL)")
            self.db.execute("CREATE TABLE IF NOT EXISTS switches (id INTEGER PRIMARY KEY AUTOINCREMENT, old_id TEXT REFERENCES snapshots(id), new_id TEXT NOT NULL REFERENCES snapshots(id), action TEXT NOT NULL, recorded_at TEXT NOT NULL)")
    def __enter__(self):return self
    def __exit__(self,*args):self.db.close()
    @staticmethod
    def now():return datetime.now(timezone.utc).isoformat()
    def active(self):
        row=self.db.execute("SELECT new_id FROM switches ORDER BY id DESC LIMIT 1").fetchone()
        return row[0] if row else None
    def stage(self,source):
        book,_,evidence=import_snapshot(source.get)
        # Reject books outside the supported workspace population and billing model.
        if not 100<=len(book["customers"])<=10000 or not book["policies"]:
            raise ValueError("Registry requires 100..10000 customers and at least one policy")
        from .rebilling import portfolio_rebilling
        from .ledger import project
        portfolio_rebilling(book)
        project(book)
        m=manifest_for(book)
        if m["snapshot_id"]!=evidence["snapshot_id"]:
            raise ValueError("Snapshot identity mismatch")
        raw=json.dumps(book,sort_keys=True,separators=(",",":"),allow_nan=False)
        if len(raw.encode())>50000000:
            raise ValueError("Snapshot exceeds registry storage limit")
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO snapshots VALUES(?,?,?,?)",(m["snapshot_id"],json.dumps(m,sort_keys=True),raw,self.now()))
        # Detect corrupt pre-existing rows even on an idempotent stage.
        self.load(m["snapshot_id"])
        return m["snapshot_id"]
    def load(self,revision):
        row=self.db.execute("SELECT manifest,book FROM snapshots WHERE id=?",(revision,)).fetchone()
        if not row:
            raise ValueError("Unknown staged snapshot")
        m,book=map(json.loads,row)
        if m!=manifest_for(book) or m["snapshot_id"]!=revision:
            raise ValueError("Stored snapshot integrity failure")
        return book
    def switch(self,revision,expected,action="activate"):
        if action not in ("activate","rollback"):
            raise ValueError("Unknown switch action")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            current=self.active()
            if current!=expected:
                raise RevisionConflict("Active snapshot changed; inspect current state before retrying")
            self.load(revision)
            if revision==current:
                raise ValueError("Snapshot already active")
            if action=="rollback" and not self.db.execute("SELECT 1 FROM switches WHERE new_id=?",(revision,)).fetchone():
                raise ValueError("Rollback requires a previously active revision")
            self.db.execute("INSERT INTO switches(old_id,new_id,action,recorded_at) VALUES(?,?,?,?)",(current,revision,action,self.now()))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        return self.status()
    def status(self):
        return {"active":self.active(),"staged":[{"snapshot_id":r[0],"staged_at":r[1]} for r in self.db.execute("SELECT id,staged_at FROM snapshots ORDER BY staged_at,id")],
                "switches":[{"id":r[0],"from":r[1],"to":r[2],"action":r[3],"recorded_at":r[4]} for r in self.db.execute("SELECT * FROM switches ORDER BY id DESC LIMIT 100")]}
    def pinned_source(self):
        revision=self.active()
        if revision is None:
            raise ValueError("No active snapshot; stage and activate one first")
        # Immutable by interface for the lifetime of the consuming workspace.
        source=MemorySource(self.load(revision))
        source.registry_revision=revision
        return source

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("database")
    sub=p.add_subparsers(dest="command",required=True)
    stage=sub.add_parser("stage")
    stage.add_argument("--customers",type=int,default=1000)
    stage.add_argument("--seed",type=int,default=42)
    source_args=stage.add_mutually_exclusive_group()
    source_args.add_argument("--source-port",type=int)
    source_args.add_argument("--source-file",type=Path)
    sub.add_parser("status")
    for action in ("activate","rollback"):
        s=sub.add_parser(action)
        s.add_argument("revision")
        s.add_argument("--expected",required=True,help="Current full snapshot ID, or none for initial activation")
    a=p.parse_args()
    with Registry(a.database) as r:
        if a.command=="stage":
            if not 100<=a.customers<=10000:
                p.error("customers must be 100..10000")
            from .interchange import FileSource
            source=FileSource(a.source_file) if a.source_file else HttpSource(a.source_port) if a.source_port is not None else MemorySource(generate_book(a.customers,a.seed))
            result={"staged":r.stage(source),"active":r.active()}
        elif a.command=="status":result=r.status()
        else:result=r.switch(a.revision,None if a.expected=="none" else a.expected,a.command)
        print(json.dumps(result,indent=2))
if __name__=="__main__":main()
