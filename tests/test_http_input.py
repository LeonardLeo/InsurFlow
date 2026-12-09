import unittest
from email.message import Message
from insurflow.http_input import read_object,content_length

class HTTPInputTests(unittest.TestCase):
    def test_strict_object(self):
        self.assertEqual(read_object(b'{"x":{"y":1}}'),{"x":{"y":1}})
        for raw in (b'{"x":1,"x":2}',b'{"x":{"y":1,"y":2}}',b'{"x":NaN}',b'{"x":Infinity}',b'[]',b'null',b'{"x":"\xff"}',b'{}{}'):
            with self.subTest(raw=raw),self.assertRaises(ValueError):read_object(raw)
    def test_request_framing(self):
        for pairs in ([],[("Content-Length","3"),("Content-Length","3")],[("Content-Length","3"),("Transfer-Encoding","chunked")],
                      [("Content-Length","+3")],[("Content-Length","0")],[("Content-Length","8193")],[("Content-Length","3, 3")]):
            h=Message()
            for k,v in pairs:h[k]=v
            with self.subTest(pairs=pairs),self.assertRaises(ValueError):content_length(h,8192)
        h=Message();h["Content-Length"]="3"
        self.assertEqual(content_length(h,8192),3)
