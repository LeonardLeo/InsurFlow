"""Executed outside the checkout against the installed wheel."""
from importlib.metadata import version
from pathlib import Path
from threading import Thread
from urllib.request import urlopen
from insurflow.workspace import make_server
from insurflow.evidence import fingerprint
from insurflow.demo import build

assert version("insurflow")=="0.3.0.dev0"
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
        for asset in ("style.css","app.js","access.js","workforce.js","connected-workforce.js","investigation.js","rebilling.js","login.js"):
            with urlopen(base+"/"+asset) as response:
                assert response.status==200 and len(response.read())>100
        with urlopen(base+"/api/overview") as response:
            assert response.status==200
    finally:
        server.shutdown()
        thread.join()
print("Installed wheel: assets, HTTP workspace and reproducible demonstration passed.")
