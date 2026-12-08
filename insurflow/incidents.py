"""Controlled fault injection against an immutable fictional insurance book."""
from .integration import response
from .ingestion import ingest, IngestionError

FAULTS=("healthy","truncated","duplicate","orphan","changed_total")

def investigate(book, fault="healthy"):
    if fault not in FAULTS:
        raise ValueError("Unknown incident")
    requests=[]
    def get(path):
        code, page=response(book,path)
        if code!=200:
            raise IngestionError("Mock source returned "+str(code))
        requests.append(path)
        if path.startswith("/v1/policies?") and page["items"]:
            items=[dict(r) for r in page["items"]]
            if fault=="truncated":
                items.pop()
            elif fault=="duplicate" and len(items)>1:
                items[1]=dict(items[0])
            elif fault=="orphan":
                items[0]["quote_id"]="missing-quote"
            elif fault=="changed_total" and page["offset"]>0:
                page["total"]+=1
            page["items"]=items
        return page
    try:
        _, manifest=ingest(get,limit=10)
    except IngestionError as exc:
        return {"fault":fault,"status":"blocked","detail":str(exc),"requests":len(requests),
                "analytics_released":False,"manifest":None,"source":"synthetic fault injection"}
    return {"fault":fault,"status":"reconciled" if fault=="healthy" else "fault_not_detected",
            "detail":"Import passed reconciliation","requests":len(requests),
            "analytics_released":fault=="healthy","manifest":manifest,"source":"synthetic fault injection"}
