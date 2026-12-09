import json
import socket
from http.server import BaseHTTPRequestHandler
from threading import Thread
from time import monotonic,sleep
import unittest
from urllib.request import urlopen
from insurflow.http_runtime import BoundedHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body=b'{"ok":true}'
        self.send_response(200);self.send_header("Content-Length",str(len(body)))
        self.end_headers();self.wfile.write(body)
    def log_message(self,*args):pass

class HTTPRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.server=BoundedHTTPServer(("127.0.0.1",0),Handler,connection_limit=2,idle_timeout=.8)
        self.thread=Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.addCleanup(self.close)
        self.address=self.server.server_address
    def close(self):
        self.server.shutdown();self.thread.join();self.server.server_close()
    def wait_active(self,count):
        deadline=monotonic()+5
        while monotonic()<deadline:
            if self.server.connection_stats()["active"]==count:return
            sleep(.01)
        self.fail("Expected connection count: "+str(count))
    def test_overload_and_recovery(self):
        with socket.create_connection(self.address,timeout=2) as a,socket.create_connection(self.address,timeout=2) as b:
            self.wait_active(2)
            with socket.create_connection(self.address,timeout=2) as c:
                c.sendall(b"GET / HTTP/1.0\r\n\r\n")
                with c.makefile("rb") as stream:
                    status=stream.readline()
                    headers={}
                    while True:
                        line=stream.readline()
                        if line==b"\r\n":break
                        k,v=line.decode().split(":",1);headers[k.lower()]=v.strip()
                    self.assertIn(b"503",status)
                    self.assertEqual(headers["retry-after"],"2")
                    self.assertEqual(json.loads(stream.read(int(headers["content-length"]))),{"error":"Connection capacity reached"})
            stats=self.server.connection_stats()
            self.assertEqual(stats["peak"],2);self.assertEqual(stats["rejected"],1)
        self.wait_active(0)
        with urlopen("http://127.0.0.1:"+str(self.address[1]),timeout=3) as r:
            self.assertEqual(json.load(r),{"ok":True})
        self.wait_active(0)
    def test_idle_connection_releases_slot(self):
        with socket.create_connection(self.address,timeout=3) as c:
            c.sendall(b"GET / HTTP/1.0\r\nHost: ")
            self.wait_active(1)
            self.assertEqual(c.recv(1),b"")
            self.wait_active(0)
    def test_invalid_settings(self):
        for kw in ({"connection_limit":True},{"connection_limit":1},{"idle_timeout":float("nan")},{"idle_timeout":0}):
            with self.assertRaises(ValueError):BoundedHTTPServer(("127.0.0.1",0),Handler,**kw)
