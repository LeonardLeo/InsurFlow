import copy
import json
from pathlib import Path
import tempfile
import unittest
from insurflow.interchange import pack,FileSource,check_book
from insurflow.snapshot import import_snapshot,manifest_for
from insurflow.lifecycle import generate_book
from insurflow.revisions import Registry
from insurflow.evidence import fingerprint

def independent_book():
    # Hand-authored fixture, no calls to generate_book or integration.response.
    return {"customers":[{"id":"CU0000001","support_required":False}],
      "quotes":[{"id":"QU0000001","customer_id":"CU0000001","date":"2024-01-01","product":"home","premium_pence":24000,"purchased":True}],
      "policies":[{"id":"PO0000001","quote_id":"QU0000001","customer_id":"CU0000001","product":"home","start":"2024-01-02","end":"2025-01-01","scheduled_end":"2025-01-01","status":"expired","annual_premium_pence":24000}],
      "payments":[{"id":"PY0000001","policy_id":"PO0000001","date":"2024-01-02","amount_pence":2000,"status":"paid"}],
      "adjustments":[],"claims":[],"contacts":[],"renewals":[{"id":"RE0000001","policy_id":"PO0000001","offer_date":"2024-12-04","outcome":"declined"}]}

class InterchangeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"source.json"
    def write(self,p):
        self.path.write_text(json.dumps(p),encoding="utf-8")
    def test_independent_source_roundtrip_and_pin(self):
        b=independent_book();p=pack(b);self.write(p)
        s=FileSource(self.path);self.path.unlink()
        restored,counts,m=import_snapshot(s.get,limit=1)
        self.assertEqual(restored,b);self.assertEqual(m["snapshot_id"],p["manifest"]["snapshot_id"])
        self.assertEqual(counts["customers"]["received"],1)
    def test_tamper_even_after_outer_rehash(self):
        p=pack(independent_book());p["book"]["payments"][0]["amount_pence"]=3000
        p["package_id"]=fingerprint({k:v for k,v in p.items() if k!="package_id"})
        self.write(p)
        with self.assertRaises(ValueError):FileSource(self.path)
    def test_strict_fields_and_relationships(self):
        for table,key,value in (("customers","name","Synthetic name"),("customers","support_required",1),
            ("quotes","date","20240230"),("policies","status","active"),("payments","amount_pence",True),
            ("renewals","policy_id","PO9999999")):
            b=independent_book();b[table][0][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):check_book(b)
        b=independent_book();r=copy.deepcopy(b["renewals"][0]);r["id"]="RE0000002";b["renewals"].append(r)
        with self.assertRaises(ValueError):check_book(b)
    def test_duplicate_json_and_wrong_classification(self):
        self.path.write_text('{"schema":"x","schema":"y"}')
        with self.assertRaises(ValueError):FileSource(self.path)
        p=pack(independent_book());p["classification"]="live";self.write(p)
        with self.assertRaises(ValueError):FileSource(self.path)
    def test_registry_stage_activate_and_repeat(self):
        p=pack(generate_book(100,42));self.write(p)
        with Registry(Path(self.tmp.name)/"registry.db") as registry:
            first=registry.stage(FileSource(self.path))
            self.assertEqual(first,registry.stage(FileSource(self.path)))
            registry.switch(first,None)
            self.assertEqual(registry.active(),p["manifest"]["snapshot_id"])
            self.assertEqual(import_snapshot(registry.pinned_source().get)[0],p["book"])
    def test_unsupported_full_payment_ledger_and_short_terms(self):
        b=independent_book()
        second=copy.deepcopy(b["payments"][0]);second.update(id="PY0000002",date="2024-02-02")
        b["payments"].append(second)
        with self.assertRaisesRegex(ValueError,"one original initial instalment"):check_book(b)
        b=independent_book();b["payments"][0]["date"]="2024-01-03"
        with self.assertRaisesRegex(ValueError,"one original initial instalment"):check_book(b)
        b=independent_book();b["policies"][0].update(end="2024-01-10",scheduled_end="2024-01-10")
        b["renewals"]=[]
        with self.assertRaisesRegex(ValueError,"Scheduled term too short"):check_book(b)
