import json
import os
from pathlib import Path
import tempfile
import unittest
from insurflow.security import Access,create_config,new_user
from insurflow.accounts import status,change,load

class AccountTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"credentials.json"
        create_config(self.path,{"analyst":new_user("analyst","old-password-42","analyst")})
    def apply(self,action,name,password=None,role=None):
        return change(self.path,status(self.path)["revision"],action,name,password,role)
    def test_add_reset_disable_preserves_audit_key(self):
        key=Access.from_file(self.path).audit_key
        self.apply("add","reviewer","review-password-42","reviewer")
        self.assertIsNotNone(Access.from_file(self.path).login("reviewer","review-password-42"))
        self.apply("reset","analyst","new-password-42")
        a=Access.from_file(self.path)
        self.assertIsNone(a.login("analyst","old-password-42"))
        self.assertIsNotNone(a.login("analyst","new-password-42"))
        self.apply("disable","reviewer")
        a=Access.from_file(self.path)
        self.assertIsNone(a.login("reviewer","review-password-42"))
        self.assertEqual(a.audit_key,key)
        self.assertEqual(status(self.path)["accounts"],[{"username":"analyst","role":"analyst","enabled":True},{"username":"reviewer","role":"reviewer","enabled":False}])
        with self.assertRaises(ValueError):self.apply("add","reviewer","other-password-42","analyst")
        with self.assertRaises(ValueError):self.apply("reset","reviewer","other-password-42")
        if os.name!="nt":self.assertEqual(self.path.stat().st_mode&0o777,0o600)
    def test_invalid_change_leaves_bytes_unchanged(self):
        before=self.path.read_bytes()
        with self.assertRaises(ValueError):change(self.path,"0"*64,"add","viewer","viewer-password-42","viewer")
        with self.assertRaises(ValueError):self.apply("disable","analyst")
        with self.assertRaises(ValueError):self.apply("reset","analyst","new-password-42","reviewer")
        self.assertEqual(self.path.read_bytes(),before)
        self.assertFalse(self.path.with_name(self.path.name+".admin-lock").exists())
    def test_concurrent_admin_lock_and_status_redaction(self):
        lock=self.path.with_name(self.path.name+".admin-lock");lock.touch()
        before=self.path.read_bytes()
        with self.assertRaises(FileExistsError):self.apply("add","viewer","viewer-password-42","viewer")
        self.assertEqual(self.path.read_bytes(),before)
        c,_=load(self.path);raw=json.dumps(status(self.path))
        self.assertNotIn(c["audit_key"],raw);self.assertNotIn(c["users"]["analyst"]["hash"],raw)
    def test_old_running_instance_not_reloaded(self):
        a=Access.from_file(self.path);token=a.login("analyst","old-password-42")
        self.apply("reset","analyst","new-password-42")
        self.assertIsNotNone(a.identify(token))
        self.assertIsNone(Access.from_file(self.path).identify(token))
