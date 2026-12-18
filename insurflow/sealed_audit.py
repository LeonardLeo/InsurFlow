"""Accountable local evidence store with keyed record-chain verification.

A secret external to SQLite is required. This is not an immutable external log.
"""
import hashlib
import hmac
import json
import re
import sqlite3
import os
from pathlib import Path
from .audit import AuditStore

GENESIS="0"*64

class AuditIntegrityError(RuntimeError):
    pass

class SealedAudit(AuditStore):
    def __init__(self,path,key):
        if not isinstance(key,bytes) or len(key)!=32:
            raise ValueError("Expected a 32-byte audit key")
        self.key=key
        if str(path)!=":memory:":
            path=Path(path)
            try:
                fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                os.close(fd)
            except FileExistsError:
                pass
            if os.name!="nt" and path.stat().st_mode & 0o077:
                raise ValueError("Secure database must be owner-only (chmod 600)")
        super().__init__(path,sealed=True)
        try:
            if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='evidence_seals'").fetchone() and self.db.execute("SELECT 1 FROM investigations LIMIT 1").fetchone():
                raise AuditIntegrityError("Legacy history is unsealed; use a new secure database")
            with self.db:
                self.db.execute("CREATE TABLE IF NOT EXISTS evidence_seals (entry_id INTEGER PRIMARY KEY, actor TEXT NOT NULL, role TEXT NOT NULL, previous_mac TEXT NOT NULL, mac TEXT NOT NULL)")
            self.verify()
        except BaseException:
            self.close()
            raise
    def _mac(self,row,actor,role,previous):
        # Exact persisted payload text is covered, including integer/float distinctions.
        data=json.dumps([*row,actor,role,previous],ensure_ascii=True,separators=(",",":")).encode()
        return hmac.new(self.key,data,hashlib.sha256).hexdigest()
    def _verify(self):
        rows=self.db.execute("""SELECT i.id,i.recorded_at,i.dataset_id,i.kind,i.status,i.payload,
                                s.actor,s.role,s.previous_mac,s.mac
                                FROM investigations i LEFT JOIN evidence_seals s ON i.id=s.entry_id ORDER BY i.id""").fetchall()
        previous=GENESIS
        for row in rows:
            actor,role,prev,mac=row[6:]
            if not actor or role not in ("analyst","reviewer") or prev!=previous or not isinstance(mac,str) or not hmac.compare_digest(mac,self._mac(row[:6],actor,role,previous)):
                raise AuditIntegrityError("Unsealed or altered history; use a new secure database or investigate the integrity failure")
            previous=mac
        if self.db.execute("SELECT COUNT(*) FROM evidence_seals").fetchone()[0]!=len(rows):
            raise AuditIntegrityError("Orphaned audit seal")
        return {"status":"verified","entries":len(rows),"head_mac":previous,
                "limitations":["Keyed chain verifies surviving records and their order.",
                               "Deleting an entire suffix is not detectable without a separately retained trusted checkpoint.",
                               "Anyone with the audit key and database access could forge records."]}
    def verify(self):
        with self.lock:
            self.db.execute("BEGIN")
            try:
                return self._verify()
            finally:
                self.db.rollback()
    def verify_checkpoint(self,entries,head_mac):
        if type(entries) is not int or entries<0 or not isinstance(head_mac,str) or not re.fullmatch(r"[0-9a-f]{64}",head_mac):
            raise ValueError("Invalid checkpoint")
        with self.lock:
            self.db.execute("BEGIN")
            try:
                state=self._verify()
                if entries==0:
                    matches=head_mac==GENESIS
                elif entries>state["entries"]:
                    matches=False
                else:
                    row=self.db.execute("SELECT mac FROM evidence_seals ORDER BY entry_id LIMIT 1 OFFSET ?",(entries-1,)).fetchone()
                    matches=bool(row and hmac.compare_digest(head_mac,row[0]))
                return {"status":"checkpoint_matched" if matches else "checkpoint_mismatch",
                        "current_entries":state["entries"],"checkpoint_entries":entries}
            finally:
                self.db.rollback()
    def author(self,dataset_id,kind,entry_id):
        if type(entry_id) is not int or entry_id<1:
            raise ValueError("Invalid investigation ID")
        with self.lock:
            self.db.execute("BEGIN")
            try:
                self._verify()
                row=self.db.execute("""SELECT s.actor FROM investigations i JOIN evidence_seals s ON i.id=s.entry_id
                    WHERE i.dataset_id=? AND i.kind=? AND i.id=?""",(dataset_id,kind,entry_id)).fetchone()
                if not row:
                    raise ValueError("Recorded evidence not found in current dataset")
                return row[0]
            finally:
                self.db.rollback()
    def record(self,dataset_id,kind,result,actor=None,role=None):
        if not isinstance(actor,str) or not re.fullmatch(r"[a-z][a-z0-9_.-]{2,31}",actor) or role not in ("analyst","reviewer"):
            raise ValueError("Authenticated author required")
        if (kind in ("review","investigation_review") and role!="reviewer") or (kind not in ("review","investigation_review") and role!="analyst"):
            raise ValueError("Role cannot record this investigation")
        # Single writer transaction covers chain verification, deduplication and seal.
        if kind not in ("integration","verification","decision","investment","supplied_pilot","investigation","investigation_pilot","investigation_sensitivity","review","investigation_review"):
            raise ValueError("Unknown investigation kind")
        if not isinstance(dataset_id,str) or not re.fullmatch(r"[0-9a-f]{64}",dataset_id):
            raise ValueError("Invalid dataset fingerprint")
        payload=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)
        if len(payload)>500000:
            raise ValueError("Investigation exceeds storage limit")
        from datetime import datetime,timezone
        now=datetime.now(timezone.utc).isoformat()
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                head=self._verify()["head_mac"]
                if kind in ("decision","investment","supplied_pilot","investigation","investigation_pilot","investigation_sensitivity","review","investigation_review"):
                    existing=self.db.execute("""SELECT i.id,i.recorded_at,s.actor,s.role,s.mac FROM investigations i JOIN evidence_seals s ON i.id=s.entry_id
                        WHERE i.dataset_id=? AND i.kind=? AND i.payload=? ORDER BY i.id LIMIT 1""",(dataset_id,kind,payload)).fetchone()
                    if existing:
                        self.db.commit()
                        return {"id":existing[0],"recorded_at":existing[1],"dataset_id":dataset_id,"kind":kind,
                                "status":result["status"],"actor":existing[2],"role":existing[3],"mac":existing[4],"already_recorded":True}
                cur=self.db.execute("INSERT INTO investigations(recorded_at,dataset_id,kind,status,payload) VALUES(?,?,?,?,?)",
                                    (now,dataset_id,kind,result["status"],payload))
                entry=cur.lastrowid
                mac=self._mac((entry,now,dataset_id,kind,result["status"],payload),actor,role,head)
                self.db.execute("INSERT INTO evidence_seals VALUES(?,?,?,?,?)",(entry,actor,role,head,mac))
                self.db.commit()
                return {"id":entry,"recorded_at":now,"dataset_id":dataset_id,"kind":kind,"status":result["status"],"actor":actor,"role":role,"mac":mac}
            except BaseException:
                self.db.rollback()
                raise
    def history(self,dataset_id,kind=None,limit=20,parent=None):
        if kind not in (None,"integration","verification","decision","investment","supplied_pilot","investigation","investigation_pilot","investigation_sensitivity","review","investigation_review") or type(limit) is not int or not 1<=limit<=100:
            raise ValueError("Invalid history query")
        with self.lock:
            self.db.execute("BEGIN")
            try:
                self._verify()
                query="""SELECT i.id,i.recorded_at,i.dataset_id,i.kind,i.status,i.payload,s.actor,s.role,s.mac
                         FROM investigations i JOIN evidence_seals s ON i.id=s.entry_id WHERE i.dataset_id=?"""
                args=[dataset_id]
                if kind:
                    query+=" AND i.kind=?";args.append(kind)
                if parent is not None:
                    if kind not in ("investigation_pilot","investigation_sensitivity","investigation_review") or not isinstance(parent,str) or not re.fullmatch(r"[0-9a-f]{64}",parent):
                        raise ValueError("Invalid linked history query")
                    query+=" AND json_extract(i.payload, '$.investment_evidence_id')=?"
                    args.append(parent)
                rows=self.db.execute(query+" ORDER BY i.id DESC LIMIT ?",[*args,limit]).fetchall()
                return [{"id":r[0],"recorded_at":r[1],"dataset_id":r[2],"kind":r[3],"status":r[4],
                         "result":json.loads(r[5]),"actor":r[6],"role":r[7],"mac":r[8]} for r in rows]
            finally:
                self.db.rollback()
    def get(self,dataset_id,kind,entry_id):
        if type(entry_id) is not int or entry_id<1:
            raise ValueError("Invalid investigation ID")
        with self.lock:
            self.db.execute("BEGIN")
            try:
                self._verify()
                row=self.db.execute("SELECT payload FROM investigations WHERE dataset_id=? AND kind=? AND id=?",
                                    (dataset_id,kind,entry_id)).fetchone()
                if not row:
                    raise ValueError("Recorded evidence not found in current dataset")
                return json.loads(row[0])
            finally:
                self.db.rollback()

    def decision_snapshot(self,dataset_id,limit=10):
        # One verified read transaction across all rows, including linked evidence.
        with self.lock:
            self.db.execute("BEGIN")
            try:
                self._verify()
                return self._decision_snapshot(dataset_id,limit,sealed=True)
            finally:self.db.rollback()
