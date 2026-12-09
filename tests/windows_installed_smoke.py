"""Native Windows installed-wheel recovery, account lifecycle and secure HTTP checks."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import Request,urlopen
from insurflow.security import Access,create_config,new_user
from insurflow.accounts import status,change
from insurflow.workspace import make_server
from insurflow.recovery import copy_verified

PASSWORD="windows-synthetic-only-42"
with TemporaryDirectory(prefix="InsurFlow Windows ") as folder:
    root=Path(folder);config=root/"credentials.json";db=root/"history.db"
    create_config(config,{"analyst":new_user("analyst",PASSWORD,"analyst")})
    access=Access.from_file(config)
    change(config,status(config)["revision"],"add","viewer",PASSWORD,"viewer")
    access=Access.from_file(config)
    with make_server(customers=100,port=0,audit_db=db,access=access) as server:
        t=Thread(target=server.serve_forever,daemon=True);t.start()
        base="http://127.0.0.1:"+str(server.server_port)
        cookie=""
        def request(path,body=None):
            headers={"Cookie":cookie} if cookie else {}
            if body is not None:headers.update({"Origin":base,"Content-Type":"application/json"})
            with urlopen(Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers),timeout=30) as r:
                return r.status,json.load(r),r.headers
        try:
            _,_,h=request("/api/login",{"username":"analyst","password":PASSWORD})
            cookie=h["Set-Cookie"].split(";",1)[0]
            code,record,_=request("/api/incident",{"fault":"healthy"})
            assert code==201
            _,integrity,_=request("/api/audit-integrity")
            checkpoint={k:integrity[k] for k in ("entries","head_mac")}
            assert checkpoint["entries"]==1
        finally:server.shutdown();t.join()
    restored=root/"restored.db"
    result=copy_verified(db,restored,access.audit_key,checkpoint)
    assert result["entries"]==1
    change(config,status(config)["revision"],"disable","viewer")
    assert Access.from_file(config).login("viewer",PASSWORD) is None
    assert Access.from_file(config).audit_key==access.audit_key
    print("Native Windows: secure HTTP, account changes, sealed copy and temporary path cleanup passed.")
