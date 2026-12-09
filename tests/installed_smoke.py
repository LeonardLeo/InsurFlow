"""Executed outside the checkout against the installed wheel."""
from importlib.metadata import version
from pathlib import Path
from threading import Thread
from urllib.request import urlopen
from insurflow.workspace import make_server
from insurflow.evidence import fingerprint
from insurflow.demo import build

assert version("insurflow")=="0.4.0rc3"
report=build()
assert report["demo_id"]==fingerprint({k:v for k,v in report.items() if k!="demo_id"})
assert len(report["decision"]["options"])==4
with make_server(customers=100,port=0) as server:
    thread=Thread(target=server.serve_forever)
    thread.start()
    base="http://127.0.0.1:"+str(server.server_port)
    try:
        with urlopen(base+"/") as response:
            assert "Insur" in response.read().decode()
        for asset in ("style.css","enterprise.css","app.js","access.js","workforce.js","connected-workforce.js","investigation.js","rebilling.js","login.js"):
            with urlopen(base+"/"+asset) as response:
                assert response.status==200 and len(response.read())>100
        with urlopen(base+"/api/overview") as response:
            assert response.status==200
    finally:
        server.shutdown()
        thread.join()
print("Installed wheel: assets, HTTP workspace and reproducible demonstration passed.")

# Exercise the child module from the installed wheel, not the checkout.
from insurflow.isolated_calculations import IsolatedCalculations
from insurflow.workforce import compare
from insurflow.connected_workforce import example_inputs
import json
x=example_inputs()
workforce={k:x[k] for k in ("demand","baseline","proposal")}
workforce["demand"]["contacts"]=20
workforce["gates"]={"min_service":.8,"max_abandonment":.1,"max_cost_change":0,"max_missed_break_minutes":30}
runner=IsolatedCalculations(workers=1)
expected=json.loads(json.dumps(compare(**workforce,runs=20,seed=42),allow_nan=False))
assert runner.run("workforce",{},[],42,workforce)==expected
assert runner.stats()["completed"]==1 and runner.stats()["active"]==0
print("Installed wheel: isolated workforce process and exact report identity passed.")
