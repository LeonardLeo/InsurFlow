import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from insurflow.sealed_audit import SealedAudit,AuditIntegrityError
from insurflow.recovery import copy_verified

KEY=b"k"*32
DATA="a"*64
class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.source=self.root/"audit.db";self.target=self.root/"backup.db"
        s=SealedAudit(self.source,KEY)
        try:
            s.record(DATA,"integration",{"status":"healthy"},"analyst","analyst")
            s.record(DATA,"integration",{"status":"healthy"},"analyst","analyst")
            r=s.verify();self.checkpoint={k:r[k] for k in ("entries","head_mac")}
        finally:s.close()
    def test_backup_restore_and_append(self):
        r=copy_verified(self.source,self.target,KEY,self.checkpoint)
        self.assertEqual(r["entries"],2)
        restored=self.root/"restored.db"
        copy_verified(self.target,restored,KEY,self.checkpoint)
        s=SealedAudit(restored,KEY)
        try:
            self.assertEqual(len(s.history(DATA)),2)
            s.record(DATA,"integration",{"status":"healthy"},"analyst","analyst")
            self.assertEqual(s.verify()["entries"],3)
            self.assertEqual(s.verify_checkpoint(**self.checkpoint)["status"],"checkpoint_matched")
        finally:s.close()
        s=SealedAudit(self.source,KEY)
        try:self.assertEqual(s.verify()["entries"],2)
        finally:s.close()
    def test_wrong_key_checkpoint_and_existing_destination(self):
        for key,checkpoint in ((b"x"*32,self.checkpoint),(KEY,{"entries":0,"head_mac":"0"*64})):
            with self.assertRaises(AuditIntegrityError):copy_verified(self.source,self.target,key,checkpoint)
            self.assertFalse(self.target.exists())
        self.target.write_bytes(b"do not overwrite")
        with self.assertRaises(FileExistsError):copy_verified(self.source,self.target,KEY,self.checkpoint)
        self.assertEqual(self.target.read_bytes(),b"do not overwrite")
    def test_suffix_deletion_detected(self):
        with sqlite3.connect(self.source) as db:
            db.execute("DELETE FROM evidence_seals WHERE entry_id=2")
            db.execute("DELETE FROM investigations WHERE id=2")
        with self.assertRaises(AuditIntegrityError):copy_verified(self.source,self.target,KEY,self.checkpoint)
        self.assertFalse(self.target.exists())
    def test_modified_payload_detected(self):
        with sqlite3.connect(self.source) as db:db.execute("UPDATE investigations SET payload='{}' WHERE id=1")
        with self.assertRaises(AuditIntegrityError):copy_verified(self.source,self.target,KEY,self.checkpoint)
        self.assertFalse(self.target.exists())
