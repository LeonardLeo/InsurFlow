"""Controlled fault injection against an immutable fictional insurance book."""
from .snapshot import MemorySource, import_snapshot
from .ingestion import IngestionError

FAULTS=("healthy","truncated","duplicate","orphan","changed_total","changed_content","changed_revision")

def investigate(book, fault="healthy"):
    if fault not in FAULTS:
        raise ValueError("Unknown incident")
    requests=[]
    source=MemorySource(book)
    def get(path):
        page=source.get(path)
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
            elif fault=="changed_content":
                items[0]["annual_premium_pence"]+=1
            elif fault=="changed_revision":
                page["snapshot_id"]="0"*64
            page["items"]=items
        return page
    try:
        _, manifest, snapshot=import_snapshot(get,limit=10)
    except IngestionError as exc:
        return {"fault":fault,"status":"blocked","detail":str(exc),"requests":len(requests),
                "analytics_released":False,"manifest":None,"source":"synthetic fault injection"}
    return {"fault":fault,"status":"reconciled" if fault=="healthy" else "fault_not_detected",
            "detail":"Import passed reconciliation","requests":len(requests),
            "analytics_released":fault=="healthy","manifest":manifest,"snapshot":snapshot,"source":"synthetic fault injection"}
