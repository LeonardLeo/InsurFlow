"""Import the local synthetic insurance API and reject inconsistent snapshots."""
import argparse
import json
import time
from urllib.request import urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from .lifecycle import validate_book
from .business import analyse_book

TABLES=("customers","quotes","policies","payments","adjustments","claims","contacts","renewals")

class IngestionError(RuntimeError):
    pass

def fetch_json(base, path, attempts=3, timeout=5, opener=urlopen, sleep=time.sleep):
    if not isinstance(attempts,int) or not 1 <= attempts <= 5:
        raise ValueError("attempts must be 1..5")
    for i in range(attempts):
        try:
            with opener(base.rstrip("/")+path,timeout=timeout) as r:
                raw=r.read(5_000_001)
                if len(raw)>5_000_000:
                    raise IngestionError("Response exceeds size limit")
                return json.loads(raw)
        except HTTPError as exc:
            if exc.code not in (408,429,500,502,503,504):
                raise IngestionError("Non-retryable HTTP status: "+str(exc.code)) from exc
        except (URLError, TimeoutError):
            pass
        except (ValueError, UnicodeError) as exc:
            raise IngestionError("Invalid JSON response") from exc
        if i+1<attempts:
            sleep(.1*2**i)
    raise IngestionError("Retry limit exhausted")

def ingest(get, limit=100, max_records=100000):
    if not isinstance(limit,int) or not 1<=limit<=500 or max_records<0:
        raise ValueError("Invalid ingestion limits")
    book={}
    manifest={}
    for table in TABLES:
        rows=[]
        seen=set()
        total=None
        pages=0
        while True:
            offset=len(rows)
            data=get("/v1/"+table+"?"+urlencode({"offset":offset,"limit":limit}))
            if not isinstance(data,dict):
                raise IngestionError("Invalid page: "+table)
            items=data.get("items")
            count=data.get("total")
            if type(count) is not int or not 0<=count<=max_records:
                raise IngestionError("Invalid total: "+table)
            if total is None:
                total=count
            expected=min(limit,total-offset)
            if (count!=total or data.get("offset")!=offset or data.get("limit")!=limit
                or not isinstance(items,list) or expected<0 or len(items)!=expected
                or data.get("source")!="synthetic"):
                raise IngestionError("Page reconciliation failed: "+table)
            for item in items:
                if not isinstance(item,dict) or not isinstance(item.get("id"),str) or not item["id"] or item["id"] in seen:
                    raise IngestionError("Invalid or duplicate ID: "+table)
                seen.add(item["id"])
            rows.extend(items)
            pages+=1
            next_offset=data.get("next_offset")
            if len(rows)==total:
                if next_offset is not None:
                    raise IngestionError("Unexpected continuation: "+table)
                break
            if next_offset!=len(rows):
                raise IngestionError("Invalid continuation: "+table)
        book[table]=rows
        manifest[table]={"reported":total,"received":len(rows),"pages":pages}
    try:
        validate_book(book)
    except (ValueError,KeyError,TypeError) as exc:
        raise IngestionError("Cross-table validation failed: "+str(exc)) from exc
    return book,manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8080)
    p.add_argument("--limit",type=int,default=100)
    a=p.parse_args()
    if not 1<=a.port<=65535:
        p.error("Invalid port")
    base="http://127.0.0.1:"+str(a.port)
    book,manifest=ingest(lambda path:fetch_json(base,path),a.limit)
    print(json.dumps({"manifest":manifest,"analytics":analyse_book(book)},indent=2))

if __name__=="__main__":
    main()
