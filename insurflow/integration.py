"""Local mock insurance API. Not a Guidewire implementation or production service."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from .lifecycle import generate_book, validate_book

def response(book, target):
    url = urlsplit(target)
    parts = url.path.strip("/").split("/")
    if parts == ["health"]:
        return 200, {"status":"ok","source":"synthetic"}
    if len(parts) not in (2,3) or parts[0] != "v1" or parts[1] not in book:
        return 404, {"error":"not_found"}
    rows=book[parts[1]]
    if len(parts)==3:
        row=next((r for r in rows if r["id"]==parts[2]),None)
        return (200, row) if row is not None else (404, {"error":"not_found"})
    try:
        q=parse_qs(url.query,keep_blank_values=True)
        if set(q)-{"offset","limit","policy_id"} or any(len(v)!=1 for v in q.values()):
            raise ValueError()
        offset=int(q.get("offset",["0"])[0])
        limit=int(q.get("limit",["100"])[0])
        if offset<0 or not 1<=limit<=500:
            raise ValueError()
    except ValueError:
        return 400, {"error":"invalid_query"}
    if "policy_id" in q:
        rows=[r for r in rows if r.get("policy_id")==q["policy_id"][0]]
    return 200, {"items":rows[offset:offset+limit],"total":len(rows),"offset":offset,"limit":limit,
                 "next_offset":offset+limit if offset+limit<len(rows) else None,"source":"synthetic"}

def make_server(book, port=8080):
    from .snapshot import MemorySource
    from .ingestion import IngestionError
    source=MemorySource(book)
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                payload=source.get(self.path)
                code=200
            except IngestionError:
                code,payload=response(book,self.path)
                if code==200:
                    code,payload=503,{"error":"snapshot_unavailable"}
            data=json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--customers",type=int,default=1000)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--port",type=int,default=8080)
    a=p.parse_args()
    with make_server(generate_book(a.customers,a.seed),a.port) as server:
        server.serve_forever()

if __name__=="__main__":
    main()
