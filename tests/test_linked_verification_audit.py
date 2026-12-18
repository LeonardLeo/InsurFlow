import copy
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked, validate_linked, service_summary, policy_detail
from insurflow.verification import evaluate_pilot, simulate_pilot
from insurflow.audit import AuditStore, dataset_identity

class LinkedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=generate_book(1000)
        cls.records=generate_linked(cls.book,1000)
    def test_reproducibility_and_case_count(self):
        self.assertEqual(self.records,generate_linked(self.book,1000))
        self.assertEqual(len(validate_linked(self.book,self.records)),1000)
    def test_product_reconciliation(self):
        all_report=service_summary(self.book,self.records)
        home=service_summary(self.book,self.records,"home")
        motor=service_summary(self.book,self.records,"motor")
        for k in ("cases","digital_starts","incomplete","resolved","fallback_minutes"):
            self.assertEqual(all_report["totals"][k],home["totals"][k]+motor["totals"][k])
            self.assertEqual(all_report["totals"][k],sum(r[k] for r in all_report["monthly"]))
            self.assertEqual(all_report["totals"][k],sum(r[k] for r in all_report["cohorts"]))
    def test_wrong_owner(self):
        rows=copy.deepcopy(self.records)
        rows[0]["customer_id"]="wrong"
        with self.assertRaises(ValueError):
            validate_linked(self.book,rows)
    def test_wrong_support(self):
        rows=copy.deepcopy(self.records)
        rows[0]["support_required"]=not rows[0]["support_required"]
        with self.assertRaises(ValueError):
            validate_linked(self.book,rows)
    def test_outside_cover(self):
        rows=copy.deepcopy(self.records)
        rows[0]["timestamp"]="2000-01-01T00:00:00+00:00"
        with self.assertRaises(ValueError):
            validate_linked(self.book,rows)
    def test_duplicate_event(self):
        with self.assertRaises(ValueError):
            validate_linked(self.book,self.records+[self.records[0]])
    def test_invalid_fallback(self):
        rows=[r for r in self.records if r["event_id"]!=next_contact(self.records)["event_id"]]
        with self.assertRaises(ValueError):
            validate_linked(self.book,rows)
    def test_policy_detail_and_markers(self):
        p=self.records[0]["policy_id"]
        report=policy_detail(self.book,self.records,p)
        self.assertEqual(report["policy"]["id"],p)
        expected={r["case_id"] for r in self.records if r["policy_id"]==p}
        self.assertEqual({r["case_id"] for r in report["service_cases"]},expected)
        versions=report["version_markers"]
        self.assertEqual(versions[0]["effective_from"],report["policy"]["start"])
        self.assertEqual(versions[-1]["effective_to"],report["policy"]["end"])
        self.assertTrue(all(a["effective_to"]==b["effective_from"] for a,b in zip(versions,versions[1:])))
        self.assertEqual({i for v in versions for i in v["adjustment_ids"]},
                         {r["id"] for r in self.book["adjustments"] if r["policy_id"]==p and r["status"]=="completed"})
    def test_invalid_filters_and_empty(self):
        with self.assertRaises(ValueError):
            service_summary(self.book,self.records,"travel")
        with self.assertRaises(ValueError):
            policy_detail(self.book,self.records,"unknown")
        self.assertEqual(generate_linked(generate_book(0),0),[])
        self.assertIsNone(service_summary(generate_book(0),[])["totals"]["incomplete_rate"])

def next_contact(rows):
    return next(r for r in rows if r["activity"]=="contact_received")

def pilot_rows(n, benefit=True, harm=False):
    return [{"policy_id":f"{support}-{arm}-{i}","arm":arm,"support_required":support,
             "fallback_contact":arm=="control" or not benefit,
             "resolved":not (harm and arm=="treatment" and support),
             "handling_minutes":5 if arm=="treatment" else 10}
            for support in (False,True) for arm in ("control","treatment") for i in range(n)]

class VerificationTests(unittest.TestCase):
    def test_insufficient(self):
        self.assertEqual(evaluate_pilot(pilot_rows(10))["status"],"insufficient_evidence")
    def test_benefit_and_safety(self):
        r=evaluate_pilot(pilot_rows(1000))
        self.assertEqual(r["status"],"benefit_demonstrated_under_assumptions")
        self.assertEqual(r["cohorts"]["all"]["fallback"]["change_pp"],-100)
    def test_support_harm(self):
        self.assertEqual(evaluate_pilot(pilot_rows(1000,harm=True))["status"],"customer_outcomes_review")
    def test_no_benefit(self):
        self.assertEqual(evaluate_pilot(pilot_rows(1000,benefit=False))["status"],"benefit_not_demonstrated")
    def test_duplicate_policy(self):
        rows=pilot_rows(1)
        with self.assertRaises(ValueError):
            evaluate_pilot(rows+[rows[0]])
    def test_empty_and_invalid_threshold(self):
        self.assertEqual(evaluate_pilot([])["status"],"insufficient_evidence")
        with self.assertRaises(ValueError):
            evaluate_pilot([],min_benefit_pp=float("nan"))
    def test_simulation_reconciles(self):
        book=generate_book(1000)
        rows=generate_linked(book,1000)
        r=simulate_pilot(book,rows)
        self.assertEqual(r,simulate_pilot(book,rows))
        eligible={x["policy_id"] for x in rows if x["failure_reason"]=="address_lookup"}
        self.assertEqual(r["eligible_policies"],len(eligible))
        a=r["cohorts"]["all"]
        self.assertEqual(a["treatment_n"]+a["control_n"],len(eligible))
        self.assertEqual(a["fallback"]["control_rate"],1)
        self.assertEqual(sum(r["cohorts"][k]["treatment_n"] for k in ("support","other")),a["treatment_n"])

class AuditTests(unittest.TestCase):
    def test_persistence_and_dataset_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"history.sqlite3"
            a=AuditStore(path)
            one=a.record("a"*64,"integration",{"status":"blocked","fault":"duplicate"})
            a.record("b"*64,"integration",{"status":"reconciled"})
            a.record("a"*64,"verification",{"status":"insufficient_evidence"})
            a.close()
            b=AuditStore(path)
            try:
                self.assertEqual(len(b.history("a"*64)),2)
                self.assertEqual(b.history("a"*64,"integration")[0]["id"],one["id"])
                self.assertEqual(b.history("a"*64,"integration")[0]["result"]["fault"],"duplicate")
                self.assertEqual(len(b.history("b"*64)),1)
            finally:
                b.close()
    def test_concurrent_recording(self):
        a=AuditStore()
        try:
            with ThreadPoolExecutor(max_workers=4) as pool:
                ids=list(pool.map(lambda i:a.record("a"*64,"integration",{"status":"blocked","index":i})["id"],range(20)))
            self.assertEqual(len(set(ids)),20)
            self.assertEqual(len(a.history("a"*64,limit=100)),20)
            self.assertEqual(len(a.history("a"*64,limit=3)),3)
        finally:
            a.close()
    def test_fingerprint(self):
        book=generate_book(100)
        rows=generate_linked(book,100)
        self.assertEqual(dataset_identity(book,rows),dataset_identity(book,generate_linked(book,100)))
        self.assertNotEqual(dataset_identity(book,rows),dataset_identity(book,generate_linked(book,100,seed=43)))
