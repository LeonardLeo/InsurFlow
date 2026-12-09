"""Independent known-answer examples for knowledge-time policy replay."""
import copy
from datetime import date,timedelta
from fractions import Fraction
import unittest
from insurflow.temporal_billing import replay,verify,example
from insurflow.evidence import fingerprint


class TemporalBillingTests(unittest.TestCase):
    def setUp(self):
        self.data=example()

    def report(self,cutoff):
        return replay(**self.data,as_of=cutoff)

    def test_cutoff_excludes_late_amendment(self):
        r=self.report("2024-04-10")
        self.assertEqual(r["known_contract_events"],[])
        self.assertEqual(r["totals"]["projected_term_obligation_pence"],36500)
        self.assertEqual(r["totals"]["earned_to_cutoff_pence"],10000)
        self.assertEqual(r["totals"]["modelled_charges_to_cutoff_pence"],12168)
        self.assertEqual(r["totals"]["net_receipts_pence"],6084)
        self.assertEqual(r["totals"]["failed_attempts"],1)

    def test_backdated_amendment_restates_earnings_preserves_charges(self):
        previous=self.report("2024-04-10")
        r=self.report("2024-04-11")
        # 50 days at 100p/day and 315 days at 200p/day.
        self.assertEqual(r["totals"]["projected_term_obligation_pence"],68000)
        self.assertEqual(r["totals"]["earned_to_cutoff_pence"],15200)
        self.assertEqual(r["modelled_charges"],previous["modelled_charges"])
        self.assertEqual(r["revisions"][0]["preserved_charge_pence"],12168)
        self.assertEqual(r["revisions"][0]["future_charge_pence"],55832)

    def test_late_cancellation_and_refund(self):
        before=self.report("2024-06-20")
        after=self.report("2024-06-21")
        # 50 days at 100p/day and 100 at 200p/day; no coverage afterward.
        self.assertEqual(after["totals"]["projected_term_obligation_pence"],25000)
        self.assertEqual(after["totals"]["earned_to_cutoff_pence"],25000)
        self.assertEqual(after["known_cover_end_exclusive"],"2024-05-30")
        self.assertEqual(after["future_projected_charges"],[])
        self.assertEqual(after["modelled_charges"][:-1],before["modelled_charges"])
        self.assertEqual(after["modelled_charges"][-1],{"date":"2024-06-20","kind":"credit_note","amount_pence":-1126})
        self.assertEqual(self.report("2024-06-24")["totals"]["refunded_pence"],0)
        r=self.report("2024-06-25")
        self.assertEqual(r["totals"]["net_receipts_pence"],5084)
        self.assertEqual(r["totals"]["modelled_charge_balance_pence"],19916)

    def test_future_event_does_not_change_historical_report(self):
        before=self.report("2024-04-10")
        self.data["events"].reverse()
        self.data["cash"].reverse()
        self.data["events"][0]["changes"]={}  # cancellation remains valid
        self.assertEqual(self.report("2024-04-10"),before)
        self.data["events"]=[]
        self.data["cash"]=[r for r in self.data["cash"] if r["id"]!="R1"]
        self.assertEqual(self.report("2024-04-10"),before)

    def test_future_cancellation_does_not_earn_future_cover(self):
        self.data["events"]=[{"id":"C","kind":"cancellation","effective":"2024-07-01","recorded":"2024-01-02","changes":{}}]
        self.data["cash"]=[]
        r=self.report("2024-01-03")
        self.assertEqual(r["totals"]["projected_term_obligation_pence"],18200)
        self.assertEqual(r["totals"]["earned_to_cutoff_pence"],200)
        self.assertEqual(r["totals"]["projected_unearned_pence"],18000)
        self.assertTrue(all(x["date"]<"2024-07-01" for x in r["future_projected_charges"]))

    def test_refund_overpayment_and_missing_receipt(self):
        for value in (4000,):
            self.data["cash"][-1]["amount_pence"]=value
            with self.assertRaisesRegex(ValueError,"exceeds"):self.report("2024-07-01")
        self.data["cash"][-1]["receipt_id"]="UNKNOWN"
        with self.assertRaisesRegex(ValueError,"already known"):self.report("2024-07-01")

    def test_conflicting_cancellation_is_explicit(self):
        self.data["events"].append({"id":"A2","kind":"amendment","effective":"2024-06-01","recorded":"2024-06-02",
                                    "changes":{"annual_premium_pence":10000}})
        self.report("2024-06-20")
        with self.assertRaisesRegex(ValueError,"conflicts"):self.report("2024-06-21")

    def test_invalid_inputs(self):
        for field,value in (("annual_premium_pence",True),("start","20240101"),("product","unknown")):
            with self.subTest(field=field):
                d=copy.deepcopy(self.data);d["policy"][field]=value
                with self.assertRaises(ValueError):replay(**d,as_of="2024-07-01")
        d=copy.deepcopy(self.data);d["cash"].append(d["cash"][0])
        with self.assertRaises(ValueError):replay(**d,as_of="2024-07-01")

    def test_reproduction_rejects_rehashed_financial_edit(self):
        r=self.report("2024-07-01")
        self.assertTrue(verify(r))
        r["totals"]["earned_to_cutoff_pence"]+=1
        r["report_id"]=fingerprint({k:v for k,v in r.items() if k!="report_id"})
        with self.assertRaises(ValueError):verify(r)

    def test_day_by_day_independent_earned_oracle(self):
        start=date(2024,1,1)
        for i in range(0,400,7):
            cutoff=start+timedelta(days=i)
            r=self.report(str(cutoff))
            # Explicit independent daily calculation, no contract helper.
            premium_changed=cutoff>date(2024,4,10)
            known_end=date(2024,5,30) if cutoff>date(2024,6,20) else date(2024,12,31)
            total=0
            for j in range(max(0,(min(known_end,cutoff)-start).days)):
                total+=200 if premium_changed and j>=50 else 100
            self.assertEqual(r["totals"]["earned_to_cutoff_pence"],total)
            t=r["totals"]
            self.assertEqual(t["modelled_charges_to_cutoff_pence"]+t["future_projected_charges_pence"],t["projected_term_obligation_pence"])
            self.assertEqual(t["modelled_charge_balance_debit_pence"]-t["modelled_charge_balance_credit_pence"],t["modelled_charge_balance_pence"])


class TemporalWorkspaceTests(unittest.TestCase):
    def test_fixed_read_only_endpoint_and_invalid_queries(self):
        from threading import Thread
        from urllib.request import urlopen
        from urllib.error import HTTPError
        import json
        from insurflow.workspace import make_server
        with make_server(customers=100,port=0) as server:
            t=Thread(target=server.serve_forever,daemon=True);t.start()
            base="http://127.0.0.1:"+str(server.server_port)+"/api/temporal-billing"
            try:
                with urlopen(base+"?as_of=2024-06-21",timeout=10) as response:
                    r=json.load(response)
                self.assertEqual(r,replay(**example(),as_of="2024-06-21"))
                self.assertTrue(verify(r))
                for query in ("?as_of=2024-04-31","?as_of=2024-01-01&as_of=2024-02-01","?policy_id=P1","?as_of=2023-12-31"):
                    with self.subTest(query=query), self.assertRaises(HTTPError) as error:
                        urlopen(base+query,timeout=10)
                    self.assertEqual(error.exception.code,422)
                    error.exception.close()
            finally:server.shutdown();t.join()
