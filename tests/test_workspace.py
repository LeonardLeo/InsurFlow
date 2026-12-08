import json
import threading
import unittest
from urllib.request import urlopen
from urllib.error import HTTPError
from insurflow.workspace import make_server
from insurflow.lifecycle import generate_book
from insurflow.business import analyse_book

class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=make_server(customers=1000,port=0)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()
    def read(self,path):
        with urlopen(self.base+path,timeout=30) as r:
            return json.load(r)
    def test_assets(self):
        for path in ("/","/style.css","/app.js"):
            with urlopen(self.base+path,timeout=5) as r:
                self.assertEqual(r.status,200)
                self.assertTrue(r.read())
    def test_overview(self):
        self.assertEqual(self.read("/api/overview"),analyse_book(generate_book(1000)))
    def test_diagnosis(self):
        d=self.read("/api/diagnosis")
        self.assertEqual(sum(r["cases"] for r in d["reasons"]),d["failed_cases"])
    def test_integration(self):
        d=self.read("/api/integration")
        self.assertTrue(all(v["received"]==v["reported"] for v in d["manifest"].values()))
    def test_decisions(self):
        d=self.read("/api/decisions?reason=address_lookup")
        self.assertEqual(d["options"][0]["option"],"no_change")
        self.assertEqual(d["options"][0]["value"]["mean"],0)
    def test_invalid_reason(self):
        with self.assertRaises(HTTPError) as err:
            self.read("/api/decisions?reason=unknown")
        self.assertEqual(err.exception.code,400)
    def test_missing_route(self):
        with self.assertRaises(HTTPError) as err:
            self.read("/missing")
        self.assertEqual(err.exception.code,404)
