import unittest
from email.message import Message
from insurflow.http_input import read_object,content_length,request_target,json_content_type

class HTTPInputTests(unittest.TestCase):
    def test_strict_object(self):
        self.assertEqual(read_object(b'{"x":{"y":1}}'),{"x":{"y":1}})
        for raw in (b'{"x":1,"x":2}',b'{"x":{"y":1,"y":2}}',b'{"x":NaN}',b'{"x":Infinity}',b'{"x":1e999}',b'{"x":{"y":-1e999}}',b'[]',b'null',b'{"x":"\xff"}',b'{}{}'):
            with self.subTest(raw=raw),self.assertRaises(ValueError):read_object(raw)
    def test_request_framing(self):
        for pairs in ([],[("Content-Length","3"),("Content-Length","3")],[("Content-Length","3"),("Transfer-Encoding","chunked")],
                      [("Content-Length","+3")],[("Content-Length","0")],[("Content-Length","8193")],[("Content-Length","3, 3")]):
            h=Message()
            for k,v in pairs:h[k]=v
            with self.subTest(pairs=pairs),self.assertRaises(ValueError):content_length(h,8192)
        h=Message();h["Content-Length"]="3"
        self.assertEqual(content_length(h,8192),3)

    def test_target_and_media_type(self):
        self.assertEqual(request_target("/api/overview?x=1").path,"/api/overview")
        for target in ("http://other.example/api/overview","http://[invalid/api/overview","//other.example/a",
                       "/api/overview#fragment","api/overview","/api/over\nview"):
            with self.subTest(target=target),self.assertRaises(ValueError):request_target(target)
        for values in ([],["application/json","text/plain"],["application/json, text/plain"],
                       ["application/json; charset=iso-8859-1"],["application/json; charset=utf-8; charset=utf-8"]):
            h=Message()
            for v in values:h["Content-Type"]=v
            with self.subTest(values=values),self.assertRaises(ValueError):json_content_type(h)
        for value in ("application/json","application/json; charset=UTF-8"):
            h=Message();h["Content-Type"]=value;json_content_type(h)

class WorkspaceBoundaryTests(unittest.TestCase):
    def test_malformed_requests_are_rejected_and_leave_no_records(self):
        import json
        import socket
        from threading import Thread
        from insurflow.workspace import make_server
        with make_server(customers=100,port=0) as server:
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            host=f"127.0.0.1:{server.server_port}"
            def raw(method,target,headers=(),body=b""):
                request=(f"{method} {target} HTTP/1.0\r\nHost: {host}\r\n"+
                         "".join(k+": "+v+"\r\n" for k,v in headers)+"\r\n").encode()+body
                with socket.create_connection(server.server_address,timeout=5) as sock:
                    sock.sendall(request)
                    with sock.makefile("rb") as stream:
                        status=stream.readline().split()
                        self.assertGreaterEqual(len(status),2)
                        response={}
                        while True:
                            line=stream.readline()
                            if line==b"\r\n":break
                            self.assertTrue(line)
                            k,v=line.decode().split(":",1);response[k.lower()]=v.strip()
                        return int(status[1]),json.loads(stream.read(int(response["content-length"])))
            try:
                for target in ("http://other.example/api/overview","http://[invalid/api/overview","/api/overview#fragment"):
                    self.assertEqual(raw("GET",target)[0],400)
                body=b'{"fault":"healthy"}'
                headers=[("Content-Type","application/json"),("Content-Length",str(len(body)))]
                self.assertEqual(raw("POST","http://other.example/api/incident",headers,body)[0],400)
                self.assertEqual(raw("POST","/api/incident",headers+[("Content-Type","text/plain")],body)[0],422)
                self.assertEqual(raw("POST","/api/incident",headers+[("Origin",f"http://localhost:{server.server_port}")],body)[0],403)
                overflow=b'{"fault":"healthy","unused":1e999}'
                self.assertEqual(raw("POST","/api/incident",[("Content-Type","application/json"),("Content-Length",str(len(overflow)))],overflow)[0],422)
                self.assertEqual(raw("GET","/api/history")[1]["entries"],[])
                self.assertEqual(raw("GET","/api/overview")[0],200)
                self.assertEqual(raw("POST","/api/incident",headers+[("Origin","http://"+host)],body)[0],201)
                entries=raw("GET","/api/history")[1]["entries"]
                self.assertEqual(len(entries),1)
                self.assertEqual(entries[0]["kind"],"integration")
            finally:server.shutdown();thread.join()
