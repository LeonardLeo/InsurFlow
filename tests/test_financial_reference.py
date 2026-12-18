"""Hand-calculated financial examples and adversarial aggregate-preserving edits."""
import copy
import unittest
from insurflow.ledger import project,validate_projection
from insurflow.amendments import baseline,version_contract
from insurflow.rebilling import reprice
from test_interchange import independent_book

class FinancialReferenceTests(unittest.TestCase):
    def test_full_term_and_renewal(self):
        b=independent_book();b["renewals"][0]["outcome"]="accepted"
        p=project(b);totals=validate_projection(p,b)
        self.assertEqual(totals["terms"],2)
        self.assertEqual(totals["invoices"],24)
        self.assertEqual(totals["net_billed_pence"],48000)
        self.assertEqual(totals["collected_pence"],48000)
        self.assertEqual(totals["outstanding_pence"],0)
        self.assertEqual(totals["credit_balance_pence"],0)
        self.assertEqual(p["terms"][1]["start"],"2025-01-01")
        self.assertEqual(p["terms"][1]["end"],"2026-01-01")
        self.assertEqual({r["net_due_pence"] for r in p["invoices"]},{2000})
    def test_cancelled_mid_first_period(self):
        b=independent_book();p=b["policies"][0];p.update(end="2024-01-12",status="cancelled")
        b["renewals"]=[]
        projection=project(b);t=validate_projection(projection,b)
        # 10 covered days of a 365-day term at 24,000p: floor 657p.
        self.assertEqual(t["net_billed_pence"],657)
        self.assertEqual(t["collected_pence"],2000)
        self.assertEqual(t["credit_balance_pence"],1343)
        # Contract calculation uses nearest penny, not ledger floor.
        c=version_contract(p,baseline(p),[])
        r=reprice(p,c,b["payments"])
        self.assertEqual(r["revised_obligation_pence"],658)
        self.assertEqual(r["excess_recorded_receipts_pence"],1342)
    def test_aggregate_preserving_invoice_manipulation(self):
        b=independent_book();p=project(b)
        x=copy.deepcopy(p)
        for index,delta in ((1,10),(2,-10)):
            invoice=x["invoices"][index]
            invoice["charge_pence"]+=delta;invoice["net_due_pence"]+=delta
            for r in x["receipts"]:
                if r["invoice_id"]==invoice["id"]:r["amount_pence"]+=delta
        with self.assertRaises(ValueError):validate_projection(x,b)
    def test_renewal_term_manipulation(self):
        b=independent_book();b["renewals"][0]["outcome"]="accepted"
        p=project(b);p["terms"][1]["premium_pence"]=36000
        for r in p["invoices"]:
            if r["term_id"]==p["terms"][1]["id"]:r["charge_pence"]=r["net_due_pence"]=3000
        for r in p["receipts"]:
            if "-T2-" in r["invoice_id"]:r["amount_pence"]=3000
        with self.assertRaises(ValueError):validate_projection(p,b)
    def test_effective_date_known_answer(self):
        b=independent_book();p=b["policies"][0];p["annual_premium_pence"]=36500
        # 100 days at 100p/day followed by 265 days at 200p/day.
        c=version_contract(p,baseline(p),[{"id":"A1","date":"2024-04-11","changes":{"annual_premium_pence":73000}}])
        self.assertEqual(c["amended_earned_pence"],63000)
        self.assertEqual(c["net_adjustment_pence"],26500)
        r=reprice(p,c,[])
        self.assertEqual(sum(v["amount_pence"] for v in r["schedule"]),63000)
        self.assertEqual(r["recorded_receipts_pence"],0)
    def test_failed_initial_payment_and_retry_are_not_double_counted(self):
        b=independent_book();b["payments"][0]["status"]="failed"
        retry=copy.deepcopy(b["payments"][0]);retry.update(id="PY0000002",date="2024-01-05",status="paid",retry_of="PY0000001")
        b["payments"].append(retry)
        p=project(b);t=validate_projection(p,b)
        self.assertEqual(t["net_billed_pence"],24000)
        self.assertEqual(t["collected_pence"],24000)
        source=[r for r in p["receipts"] if r["origin"]=="source_payment"]
        self.assertEqual(len(source),1)
        self.assertEqual(source[0]["id"],"PY0000002")
        r=reprice(b["policies"][0],version_contract(b["policies"][0],baseline(b["policies"][0]),[]),b["payments"])
        self.assertEqual(r["recorded_receipts_pence"],2000)
        self.assertEqual(r["uncovered_by_recorded_receipts_pence"],22000)
    def test_cancelled_after_amendment(self):
        b=independent_book();p=b["policies"][0];p.update(annual_premium_pence=36500,end="2024-04-11",status="cancelled")
        # 50 days at 100p/day, 50 days at 200p/day, then no coverage.
        c=version_contract(p,baseline(p),[{"id":"A1","date":"2024-02-21","changes":{"annual_premium_pence":73000}}])
        self.assertEqual(c["base_earned_pence"],10000)
        self.assertEqual(c["amended_earned_pence"],15000)
        r=reprice(p,c,[])
        self.assertEqual(r["net_adjustment_pence"],5000)
        self.assertEqual(sum(v["amount_pence"] for v in r["schedule"]),15000)
