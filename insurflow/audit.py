"""Local append-only application history, not a tamper-proof security audit."""
from datetime import datetime, timezone
import hashlib
import json
import sqlite3
import threading

def dataset_identity(book, records):
    h=hashlib.sha256()
    for value in (book,records):
        h.update(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()

class AuditStore:
    def __init__(self,path=":memory:",sealed=False):
        self.lock=threading.RLock()
        self.db=sqlite3.connect(str(path),timeout=5,check_same_thread=False)
        if not sealed and self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='evidence_seals'").fetchone():
            self.db.close()
            raise ValueError("Sealed evidence requires authenticated workspace mode")
        with self.db:
            self.db.execute("""CREATE TABLE IF NOT EXISTS investigations (
                id INTEGER PRIMARY KEY AUTOINCREMENT, recorded_at TEXT NOT NULL,
                dataset_id TEXT NOT NULL, kind TEXT NOT NULL, status TEXT NOT NULL,
                payload TEXT NOT NULL)""")
            self.db.execute("CREATE INDEX IF NOT EXISTS history_scope ON investigations(dataset_id,kind,id)")
    def record(self,dataset_id,kind,result):
        if kind not in ("integration","verification","decision","investment","supplied_pilot","investigation","investigation_pilot","investigation_sensitivity"):
            raise ValueError("Unknown investigation kind")
        if not isinstance(dataset_id,str) or len(dataset_id)!=64:
            raise ValueError("Invalid dataset fingerprint")
        payload=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)
        if len(payload)>500000:
            raise ValueError("Investigation exceeds storage limit")
        now=datetime.now(timezone.utc).isoformat()
        with self.lock,self.db:
            if kind in ("decision","investment","supplied_pilot","investigation","investigation_pilot","investigation_sensitivity"):
                existing=self.db.execute("SELECT id,recorded_at FROM investigations WHERE dataset_id=? AND kind=? AND payload=? ORDER BY id LIMIT 1",(dataset_id,kind,payload)).fetchone()
                if existing:
                    return {"id":existing[0],"recorded_at":existing[1],"dataset_id":dataset_id,"kind":kind,"status":result["status"],"already_recorded":True}
            cur=self.db.execute("INSERT INTO investigations(recorded_at,dataset_id,kind,status,payload) VALUES(?,?,?,?,?)",
                                (now,dataset_id,kind,result["status"],payload))
            return {"id":cur.lastrowid,"recorded_at":now,"dataset_id":dataset_id,"kind":kind,"status":result["status"]}
    def history(self,dataset_id,kind=None,limit=20,parent=None):
        if kind not in (None,"integration","verification","decision","investment","supplied_pilot","investigation","investigation_pilot","investigation_sensitivity") or type(limit) is not int or not 1<=limit<=100:
            raise ValueError("Invalid history query")
        query="SELECT id,recorded_at,dataset_id,kind,status,payload FROM investigations WHERE dataset_id=?"
        args=[dataset_id]
        if kind:
            query+=" AND kind=?"
            args.append(kind)
        if parent is not None:
            if kind not in ("investigation_pilot","investigation_sensitivity") or not isinstance(parent,str) or len(parent)!=64:
                raise ValueError("Invalid linked history query")
            query+=" AND json_extract(payload, '$.investment_evidence_id')=?"
            args.append(parent)
        query+=" ORDER BY id DESC LIMIT ?"
        args.append(limit)
        with self.lock:
            rows=self.db.execute(query,args).fetchall()
        return [{"id":r[0],"recorded_at":r[1],"dataset_id":r[2],"kind":r[3],"status":r[4],"result":json.loads(r[5])} for r in rows]
    def get(self,dataset_id,kind,entry_id):
        if type(entry_id) is not int or entry_id<1:
            raise ValueError("Invalid investigation ID")
        with self.lock:
            row=self.db.execute("SELECT payload FROM investigations WHERE dataset_id=? AND kind=? AND id=?",
                                (dataset_id,kind,entry_id)).fetchone()
        if not row:
            raise ValueError("Recorded investment not found in current dataset")
        return json.loads(row[0])

    def _decision_snapshot(self,dataset_id,limit,sealed=False):
        """Read a bounded decision register inside the caller's read transaction.

        Select sizes before payloads; never present truncated linked history as complete.
        """
        if type(limit) is not int or not 1<=limit<=10:
            raise ValueError("Decision register limit must be 1..10")
        if not isinstance(dataset_id,str) or len(dataset_id)!=64:
            raise ValueError("Invalid dataset identity")
        parent_rows=self.db.execute(
            "SELECT id,recorded_at,status,length(CAST(payload AS BLOB)) FROM investigations "
            "WHERE dataset_id=? AND kind='investigation' ORDER BY id DESC LIMIT ?",
            (dataset_id,limit+1)).fetchall()
        total=self.db.execute("SELECT COUNT(*) FROM investigations WHERE dataset_id=? AND kind='investigation'",(dataset_id,)).fetchone()[0]
        remaining=20_000_000
        result=[]
        def get_entries(ids):
            if not ids:return []
            markers=",".join("?" for _ in ids)
            fields="i.id,i.recorded_at,i.dataset_id,i.kind,i.status,i.payload"
            join=""
            if sealed:
                fields+=",s.actor,s.role,s.mac"
                join=" JOIN evidence_seals s ON i.id=s.entry_id"
            rows=self.db.execute("SELECT "+fields+" FROM investigations i"+join+
                                 " WHERE i.id IN ("+markers+") ORDER BY i.id DESC",ids).fetchall()
            out=[]
            for row in rows:
                item={"id":row[0],"recorded_at":row[1],"dataset_id":row[2],"kind":row[3],"status":row[4],"result":json.loads(row[5])}
                if sealed:item.update(actor=row[6],role=row[7],mac=row[8])
                out.append(item)
            return out
        for entry_id,recorded_at,status,size in parent_rows[:limit]:
            meta={"id":entry_id,"recorded_at":recorded_at}
            if size>remaining:
                result.append({**meta,"unavailable":"register_byte_budget"});continue
            remaining-=size
            entry=get_entries([entry_id])[0]
            plan=entry["result"]
            parent=plan.get("evidence_id") if isinstance(plan,dict) else None
            if not isinstance(parent,str) or len(parent)!=64:
                result.append({**meta,"unavailable":"invalid_plan_reference"});continue
            linked={}
            linked_size=0
            unavailable=None
            for kind in ("investigation_pilot","investigation_sensitivity","investigation_review"):
                if kind=="investigation_review" and not sealed:
                    linked[kind]=[];continue
                rows=self.db.execute(
                    "SELECT id,length(CAST(payload AS BLOB)) FROM investigations WHERE dataset_id=? AND kind=? "
                    "AND json_extract(payload,'$.investment_evidence_id')=? ORDER BY id DESC LIMIT 100",
                    (dataset_id,kind,parent)).fetchall()
                if len(rows)>=100:
                    unavailable="linked_history_limit";break
                linked[kind]=[r[0] for r in rows]
                linked_size+=sum(r[1] for r in rows)
            if unavailable or size+linked_size>4_000_000 or linked_size>remaining:
                result.append({**meta,"unavailable":unavailable or "register_byte_budget"});continue
            remaining-=linked_size
            result.append({**meta,"entry":entry,"pilots":get_entries(linked["investigation_pilot"]),
                           "sensitivities":get_entries(linked["investigation_sensitivity"]),
                           "reviews":get_entries(linked["investigation_review"])})
        return {"total":total,"truncated":total>limit,"rows":result,"sealed":sealed}

    def decision_snapshot(self,dataset_id,limit=10):
        with self.lock:
            self.db.execute("BEGIN")
            try:return self._decision_snapshot(dataset_id,limit)
            finally:self.db.rollback()

    def close(self):
        with self.lock:
            self.db.close()
