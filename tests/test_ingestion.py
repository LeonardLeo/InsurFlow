import unittest
import threading
from urllib.error import URLError, HTTPError
from insurflow.lifecycle import generate_book
from insurflow.integration import response, make_server
from insurflow.ingestion import ingest, fetch_json, IngestionError

class IngestionTests(unittest.TestCase):
    def setUp(self):
        self.book=generate_book(300)
    def get(self,path):
        return response(self.book,path)[1]
    def test_reconcile(self):
        book,manifest=ingest(self.get,limit=17)
        self.assertEqual(book,self.book)
        self.assertEqual(manifest["customers"]["received"],300)
    def test_empty(self):
        book,_=ingest(lambda p:response(generate_book(0),p)[1])
        self.assertEqual(book,generate_book(0))
    def test_truncated(self):
        def get(path):
            data=self.get(path)
            data["items"]=data["items"][:-1]
            return data
        with self.assertRaises(IngestionError):
            ingest(get)
    def test_duplicate(self):
        def get(path):
            data=self.get(path)
            if len(data["items"])>1:
                data["items"][1]=data["items"][0]
            return data
        with self.assertRaises(IngestionError):
            ingest(get)
    def test_changed_total(self):
        def get(path):
            data=self.get(path)
            if data["offset"]>0:
                data["total"]+=1
            return data
        with self.assertRaises(IngestionError):
            ingest(get,limit=17)
    def test_orphan(self):
        self.book["policies"][0]["quote_id"]="missing"
        with self.assertRaises(IngestionError):
            ingest(self.get)
    def test_retry_exhaustion(self):
        calls=[]
        def opener(*args,**kwargs):
            calls.append(1)
            raise URLError("temporary")
        with self.assertRaises(IngestionError):
            fetch_json("http://127.0.0.1","/health",opener=opener,sleep=lambda _:None)
        self.assertEqual(len(calls),3)
    def test_http_ingestion(self):
        with make_server(self.book,0) as server:
            thread=threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                base="http://127.0.0.1:"+str(server.server_port)
                book,_=ingest(lambda path:fetch_json(base,path))
                self.assertEqual(book,self.book)
            finally:
                server.shutdown()
                thread.join()
