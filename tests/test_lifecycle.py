import unittest
from insurflow.lifecycle import generate_book, validate_book

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.book=generate_book(1000)
    def test_reproducible(self):
        self.assertEqual(self.book,generate_book(1000))
    def test_valid(self):
        counts=validate_book(self.book)
        self.assertEqual(counts["customers"],1000)
        self.assertEqual(counts["policies"],sum(q["purchased"] for q in self.book["quotes"]))
    def test_empty(self):
        self.assertEqual(sum(validate_book(generate_book(0)).values()),0)
    def test_duplicate(self):
        self.book["customers"].append(self.book["customers"][0])
        with self.assertRaises(ValueError):
            validate_book(self.book)
    def test_orphan_claim(self):
        self.book["claims"][0]["policy_id"]="missing"
        with self.assertRaises(ValueError):
            validate_book(self.book)
    def test_claim_outside_cover(self):
        self.book["claims"][0]["incident_date"]="1900-01-01"
        with self.assertRaises(ValueError):
            validate_book(self.book)
    def test_invalid_retry(self):
        retry=next(p for p in self.book["payments"] if "retry_of" in p)
        retry["amount_pence"]+=1
        with self.assertRaises(ValueError):
            validate_book(self.book)
    def test_cancelled_renewal(self):
        p=next(p for p in self.book["policies"] if p["status"]=="cancelled")
        self.book["renewals"].append(dict(id="invalid",policy_id=p["id"],offer_date=p["start"]))
        with self.assertRaises(ValueError):
            validate_book(self.book)
