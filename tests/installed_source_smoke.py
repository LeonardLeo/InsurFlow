"""Independent source acceptance against the installed wheel, outside checkout."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import urlopen
from insurflow.interchange import FileSource
from insurflow.snapshot import import_snapshot
from insurflow.revisions import Registry
from insurflow.workspace import make_server
from insurflow.business import analyse_book
from insurflow.evidence import fingerprint
from insurflow.audit import dataset_identity
from insurflow.linked import generate_linked
import hashlib

# Independent producer: fixed, explicitly constructed records and standard-library
# JSON/SHA-256 only. Do not call generate_book, pack, manifest_for or integration.response.
def reference_package():
    book={k:[] for k in ("customers","quotes","policies","payments","adjustments","claims","contacts","renewals")}
    for i in range(120):
        customer=f"CU{i:07d}";quote=f"QU{i:07d}";policy=f"PO{i:07d}"
        product="home" if i%2==0 else "motor"
        premium=24000+i*120
        book["customers"].append({"id":customer,"support_required":i%5==0})
        book["quotes"].append({"id":quote,"customer_id":customer,"date":"2024-01-01","product":product,"premium_pence":premium,"purchased":i<100})
        if i>=100:continue
        book["policies"].append({"id":policy,"quote_id":quote,"customer_id":customer,"product":product,"start":"2024-01-02","end":"2025-01-01","scheduled_end":"2025-01-01","status":"expired","annual_premium_pence":premium})
        payment=f"PY{i:07d}"
        book["payments"].append({"id":payment,"policy_id":policy,"date":"2024-01-02","amount_pence":premium//12,"status":"paid"})
        book["renewals"].append({"id":f"RE{i:07d}","policy_id":policy,"offer_date":"2024-12-04","outcome":"accepted" if i%4==0 else "declined"})
        if i%10==0:book["adjustments"].append({"id":f"AD{i:07d}","policy_id":policy,"date":"2024-07-01","kind":"address","status":"completed"})
    def digest(obj):
        return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    manifest={"schema":"insurflow-snapshot-v1","source":"synthetic","tables":{k:{"count":len(v),"sha256":digest(v)} for k,v in book.items()}}
    manifest["snapshot_id"]=digest(manifest)
    envelope={"schema":"insurflow-interchange-v1","classification":"synthetic-only","manifest":manifest,"book":book}
    envelope["package_id"]=digest(envelope)
    return envelope

def check_workspace(source,package,expected_registry=None):
    with make_server(customers=120,port=0,source=source) as server:
        t=Thread(target=server.serve_forever,daemon=True);t.start()
        base="http://127.0.0.1:"+str(server.server_port)
        def read(path):
            with urlopen(base+path,timeout=30) as r:return json.load(r)
        try:
            overview=read("/api/overview")
            assert overview["record_counts"]["customers"]==120
            assert overview["record_counts"]["policies"]==100
            assert overview["quote_conversion"]["count"]==100
            assert overview["renewal_acceptance"]["count"]==25
            assert overview==analyse_book(package["book"])
            integration=read("/api/integration")
            assert integration["snapshot"]["snapshot_id"]==package["manifest"]["snapshot_id"]
            assert integration["registry_revision"]==expected_registry
            assert integration["source_adapter"]["kind"]==("registry" if expected_registry else "portable_file")
            assert integration["source_adapter"]["package_id"]==(None if expected_registry else package["package_id"])
            linked=read("/api/linked")
            assert linked["dataset_id"]==dataset_identity(package["book"],generate_linked(package["book"],120,42))
            assert read("/api/investigation")["dataset_id"]==linked["dataset_id"]
            before=read("/api/temporal-billing?as_of=2024-04-10")
            after=read("/api/temporal-billing?as_of=2024-06-21")
            from insurflow.temporal_billing import verify
            assert verify(before) and verify(after)
            assert before["totals"]["projected_term_obligation_pence"]==36500
            assert after["totals"]["projected_term_obligation_pence"]==25000
            assert after["modelled_charges"][-1]["amount_pence"]==-1126
            return {"temporal_report_ids":[before["report_id"],after["report_id"]],"snapshot_id":integration["snapshot"]["snapshot_id"],"dataset_id":linked["dataset_id"],
                    "source_adapter":integration["source_adapter"],"counts":overview["record_counts"]}
        finally:server.shutdown();t.join()

def main():
    package=reference_package()
    with TemporaryDirectory() as folder:
        path=Path(folder)/"reference.json"
        path.write_text(json.dumps(package),encoding="utf-8")
        source=FileSource(path)
        assert import_snapshot(source.get)[0]==package["book"]
        direct=check_workspace(source,package)
        with Registry(Path(folder)/"registry.db") as registry:
            revision=registry.stage(source)
            registry.switch(revision,None)
            restored=check_workspace(registry.pinned_source(),package,revision)
        assert direct["dataset_id"]==restored["dataset_id"]
        assert direct["temporal_report_ids"]==restored["temporal_report_ids"]
    result={"schema":"insurflow-installed-source-acceptance-v1","package_id":package["package_id"],"direct":direct,"registry":restored,
            "limitations":["Independent synthetic producer fixture, not an external insurer integration.","Servicing events are still generated by the workspace."]}
    result["report_id"]=fingerprint(result)
    Path("installed-source-acceptance.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("Installed wheel: independent source, registry activation, workspace counts and dataset identity passed.")
if __name__=="__main__":main()
