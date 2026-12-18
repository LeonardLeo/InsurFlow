"""Installed-wheel acceptance of an isolated three-role decision lifecycle.

Run outside the checkout with a generated synthetic executive-story.json.
The in-memory audit database and disposable accounts contain no actual study results.
"""
import json
import sys
from pathlib import Path
from threading import Thread
from urllib.request import Request, build_opener, HTTPCookieProcessor
from urllib.error import HTTPError
from http.cookiejar import CookieJar
from insurflow.workspace import make_server
from insurflow.security import Access,new_user
from insurflow.investigation import template
from insurflow.executive_story import check_story

def main(path):
    story=json.loads(Path(path).read_text(encoding="utf-8"));check_story(story)
    plan=story["plan"];password="synthetic-local-evaluation-only"
    roles=("analyst","reviewer","viewer")
    access=Access({"schema":1,"audit_key":"11"*32,"users":{r:new_user(r,password,r) for r in roles}})
    with make_server(customers=story["customers"],seed=story["seed"],port=0,access=access,
                     isolated_calculations=True,calculation_workers=1) as server:
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        base=f"http://127.0.0.1:{server.server_port}"
        sessions={r:build_opener(HTTPCookieProcessor(CookieJar())) for r in (*roles,"anon")}
        def req(role,path,body=None,expected=200):
            data=json.dumps(body).encode() if body is not None else None
            request=Request(base+path,data=data,headers={"Origin":base,"Content-Type":"application/json"} if data else {})
            try:
                with sessions[role].open(request,timeout=100) as response:
                    status=response.status;value=json.loads(response.read())
            except HTTPError as exc:
                status=exc.code;value=json.loads(exc.read())
            assert status==expected,(role,path,status)
            return value
        try:
            req("anon","/api/decision-register",expected=401)
            for role in roles:req(role,"/api/login",{"username":role,"password":password})
            for view in ("overview","diagnosis","linked","decisions","staffing","joint","ledger","verification","integration","investigation"):
                req("viewer","/api/"+view)
            assert req("viewer","/api/decision-register")["returned"]==0
            body={k:plan[k] for k in ("inputs","strategy","stress","numerical_profile")}
            req("viewer","/api/investigation-plan",body,403)
            got=req("analyst","/api/investigation-plan",body)
            assert got["evidence_id"]==plan["evidence_id"]
            saved=req("analyst","/api/investigation-plan",{**body,"evidence_id":got["evidence_id"]},201);i=saved["audit"]["id"]
            r=req("viewer","/api/decision-register")["rows"][0]
            assert r["id"]==i and r["state"]=="action_required"
            brief=req("reviewer",f"/api/investigation-brief?id={i}&format=json")
            assert brief["bundle_id"]==r["bundle_id"]
            review={"investigation_id":i,"pilot_id":None,"verdict":"needs_work",
                    "note":"Installed synthetic acceptance only","expected_bundle_id":brief["bundle_id"]}
            req("analyst","/api/investigation-review",review,403)
            req("reviewer","/api/investigation-review",review,201)
            r=req("viewer","/api/decision-register")["rows"][0]
            assert r["review_status"]=="needs_work" and r["review_current"]
            pilot={"investigation_id":i,"csv":template(plan,"harm")}
            result=req("analyst","/api/investigation-pilot",pilot)
            req("analyst","/api/investigation-pilot",{**pilot,"evidence_id":result["evidence_id"]},201)
            r=req("viewer","/api/decision-register")["rows"][0]
            assert r["review_status"]=="review_outdated" and "pilot_checks_unmet" in r["blockers"]
            req("reviewer","/api/investigation-review",review,422)
            assert req("viewer","/api/audit-integrity")["status"]=="verified"
            print("Installed decision lifecycle: ten viewer reports, isolated plan identity, separate author/reviewer, adverse evidence invalidation and sealed integrity passed.")
        finally:server.shutdown();thread.join()
if __name__=="__main__":main(sys.argv[1])
