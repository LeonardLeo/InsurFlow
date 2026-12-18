import json
import threading
import unittest
from urllib.request import urlopen
from insurflow.lifecycle import generate_book
from insurflow.business import analyse_book
from insurflow.integration import response, make_server

class BusinessIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.book=generate_book(1000)
    def test_policy_partition(self):
        r=analyse_book(self.book)
        self.assertEqual(sum(g["policies"] for g in r["payment_policy_cohorts"].values()),len(self.book["policies"]))
    def test_contacts_reconcile(self):
        r=analyse_book(self.book)
        self.assertEqual(sum(g["contact_minutes"] for g in r["payment_policy_cohorts"].values()),sum(c["minutes"] for c in self.book["contacts"]))
    def test_cancellations_reconcile(self):
        r=analyse_book(self.book)
        self.assertEqual(sum(g["cancellation"]["count"] for g in r["payment_policy_cohorts"].values()),sum(p["status"]=="cancelled" for p in self.book["policies"]))
    def test_empty(self):
        self.assertIsNone(analyse_book(generate_book(0))["quote_conversion"]["rate"])
    def test_pagination(self):
        code,p=response(self.book,"/v1/customers?limit=10&offset=10")
        self.assertEqual(code,200)
        self.assertEqual(p["items"],self.book["customers"][10:20])
        self.assertEqual(p["next_offset"],20)
    def test_invalid_query(self):
        for query in ("limit=0","offset=-1","limit=501","limit=x","limit=1&limit=2"):
            self.assertEqual(response(self.book,"/v1/customers?"+query)[0],400)
    def test_missing(self):
        self.assertEqual(response(self.book,"/v1/policies/missing")[0],404)
    def test_filter(self):
        policy=self.book["policies"][0]["id"]
        code,p=response(self.book,"/v1/payments?policy_id="+policy)
        self.assertEqual(code,200)
        self.assertEqual(p["items"],[r for r in self.book["payments"] if r["policy_id"]==policy])
    def test_http(self):
        with make_server(self.book,0) as server:
            thread=threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with urlopen("http://127.0.0.1:%d/health"%server.server_port,timeout=5) as r:
                    self.assertEqual(json.load(r)["source"],"synthetic")
            finally:
                server.shutdown()
                thread.join()
