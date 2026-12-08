import copy
import unittest
from dataclasses import replace
from insurflow.diagnosis import synthetic_records
from insurflow.staffing import Demand
from insurflow.options import illustrative_options
from insurflow.portfolio import joint_experiment
from insurflow.lifecycle import generate_book
from insurflow.ledger import project, validate_projection

class JointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records=list(synthetic_records(1000,42))
    def test_zero_reach(self):
        config=replace(illustrative_options()["digital_repair"],reach=0,support_reach=0,
                       investment=1000,monthly_cost=0)
        r=joint_experiment(self.records,"address_lookup",runs=3,intervention=config)
        base,_,digital,_=r["options"]
        self.assertEqual(digital["metrics"]["contacts_diverted"]["mean"],0)
        self.assertEqual(base["metrics"]["service_level"],digital["metrics"]["service_level"])
        self.assertAlmostEqual(digital["metrics"]["annual_cost_change"]["mean"],1000)
    def test_zero_transfer_share(self):
        r=joint_experiment(self.records,"address_lookup",runs=3,servicing_share=0)
        self.assertEqual(r["options"][2]["metrics"]["offered"],r["options"][0]["metrics"]["offered"])
        self.assertEqual(r["options"][2]["metrics"]["contacts_diverted"]["mean"],0)
    def test_pairing(self):
        r=joint_experiment(self.records,"address_lookup",runs=4)
        self.assertEqual(r["options"][2]["metrics"]["contacts_diverted"],r["options"][3]["metrics"]["contacts_diverted"])
        self.assertEqual(r["options"][0]["metrics"]["annual_cost_change"]["mean"],0)
        self.assertEqual(r,joint_experiment(self.records,"address_lookup",runs=4))
    def test_invalid(self):
        with self.assertRaises(ValueError):
            joint_experiment(self.records,"address_lookup",servicing_share=1.1)
        with self.assertRaises(ValueError):
            joint_experiment(self.records,"address_lookup",current_agents=0)

class LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=generate_book(300)
    def test_money_identity(self):
        totals=validate_projection(project(self.book),self.book)
        self.assertEqual(totals["net_billed_pence"]-totals["collected_pence"],
                         totals["outstanding_pence"]-totals["credit_balance_pence"])
    def test_renewal_chain(self):
        p=project(self.book)
        self.assertEqual(sum(t["previous_term_id"] is not None for t in p["terms"]),
                         sum(r["outcome"]=="accepted" for r in self.book["renewals"]))
        original={t["id"]:t for t in p["terms"]}
        for t in p["terms"]:
            if t["previous_term_id"]:
                self.assertEqual(t["start"],original[t["previous_term_id"]]["end"])
    def test_cancelled_terms(self):
        p=project(self.book)
        cancelled={t["id"]:t for t in p["terms"] if t["status"]=="cancelled"}
        self.assertTrue(cancelled)
        self.assertTrue(all(r["due_date"]<cancelled[r["term_id"]]["end"] for r in p["invoices"] if r["term_id"] in cancelled))
    def test_corrupt_charge(self):
        p=project(self.book)
        p["invoices"][0]["charge_pence"]+=1
        with self.assertRaises(ValueError):
            validate_projection(p,self.book)
    def test_missing_source_receipt(self):
        p=project(self.book)
        p["receipts"]=[r for r in p["receipts"] if r["origin"]!="source_payment"]
        with self.assertRaises(ValueError):
            validate_projection(p,self.book)
    def test_empty_and_immutability(self):
        self.assertEqual(project(generate_book(0)),{"terms":[],"invoices":[],"receipts":[]})
        original=copy.deepcopy(self.book)
        project(self.book)
        self.assertEqual(original,self.book)
    def test_duplicate_assumed_receipt(self):
        p=project(self.book)
        receipt=next(r for r in p["receipts"] if r["origin"]=="assumed_paid")
        p["receipts"].append(dict(receipt,id="duplicate"))
        with self.assertRaises(ValueError):
            validate_projection(p,self.book)
    def test_missing_assumed_receipt(self):
        p=project(self.book)
        i=next(i for i,r in enumerate(p["receipts"]) if r["origin"]=="assumed_paid")
        p["receipts"].pop(i)
        with self.assertRaises(ValueError):
            validate_projection(p,self.book)
