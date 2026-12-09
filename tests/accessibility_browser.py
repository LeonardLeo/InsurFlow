"""Independent rules-engine browser audit, not a WCAG conformance certificate.

Run with the pinned axe-core script supplied by the CI workflow. Preserve all
violations and require zero detected failures across the selected rule tags.
Incomplete checks remain for manual review. No real records.
"""
import argparse
import json
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright,expect
from insurflow.workspace import make_server
from insurflow.security import Access,new_user

GATE="all detected violations in selected tags"
TASKS={"overview":("summary","book","register"),"diagnosis":("summary","journeys"),
       "linked":("summary","monitor","policy"),"decisions":("summary","evidence"),
       "staffing":("summary","roster"),"joint":("summary","connected","stress","evidence"),
       "ledger":("summary","contracts","rebilling","temporal","records"),
       "verification":("summary","supplied"),"integration":("summary","faults","integrity"),
       "investigation":()}
VIEWS=tuple(TASKS)
REQUIRED_STATES={view+"/group:"+group for view,groups in TASKS.items() for group in groups}
REQUIRED_STATES.update(("investigation","guided/design","guided/expanded-assumptions","guided/challenge",
                       "guided/verify","mobile/overview","mobile/recorded-register","mobile/sign-in","mobile/viewer-records"))
TAGS=["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa","best-practice"]

def audit(page,name,results):
    page.wait_for_load_state("networkidle",timeout=30000)
    result=page.evaluate("""async tags => {
      if (!window.axe) throw new Error('Accessibility engine missing');
      const r=await axe.run(document,{runOnly:{type:'tag',values:tags},resultTypes:['violations','incomplete','passes']});
      const reduce=v=>({id:v.id,impact:v.impact,description:v.description,helpUrl:v.helpUrl,
        nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary,impact:n.impact}))});
      return {engine:r.testEngine,violations:r.violations.map(reduce),manual_review:r.incomplete.map(reduce),passes:r.passes.map(v=>v.id)};
    }""",TAGS)
    result["state"]=name
    result["viewport"]=page.viewport_size
    result["gated_violations"]=[v["id"] for v in result["violations"]]
    results.append(result)
    print(name,"violations:",[v["id"] for v in result["violations"]],"gated:",result["gated_violations"],flush=True)

def loaded(page):
    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axe",type=Path);parser.add_argument("output",type=Path)
    args=parser.parse_args();results=[]
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            with make_server(customers=1000,port=0) as server:
                thread=Thread(target=server.serve_forever,daemon=True);thread.start()
                try:
                    page=browser.new_page(viewport={"width":1440,"height":1000})
                    page.add_init_script(path=str(args.axe.resolve()))
                    base=f"http://127.0.0.1:{server.server_port}"
                    page.goto(base);loaded(page)
                    for view in VIEWS:
                        page.locator(f'nav button[data-view="{view}"]').click();loaded(page)
                        picker=page.locator("#workspace-focus")
                        groups=picker.locator("option").evaluate_all("els=>els.map(e=>e.value).filter(v=>v.startsWith('group:'))") if picker.count() else []
                        expected={"group:"+name for name in TASKS[view]}
                        if set(groups)!=expected or len(groups)!=len(expected):
                            raise AssertionError(f"{view}: task coverage changed: {groups}")
                        if groups:
                            for group in groups:
                                picker.select_option(group)
                                audit(page,view+"/"+group,results)
                        else:audit(page,view,results)
                    page.get_by_role("button",name="Investigate address lookup",exact=True).click()
                    audit(page,"guided/design",results)
                    page.get_by_text("Edit model assumptions and teams",exact=True).click()
                    audit(page,"guided/expanded-assumptions",results)
                    page.get_by_label("Daily contacts",exact=True).fill("40")
                    page.get_by_role("button",name="Run planning and stress tests").click()
                    expect(page.locator(".investigation-step[aria-current=step]")).to_contain_text("Challenge",timeout=60000)
                    audit(page,"guided/challenge",results)
                    page.get_by_role("button",name="Record investigation",exact=True).click()
                    expect(page.locator(".investigation-step[aria-current=step]")).to_contain_text("Verify",timeout=60000)
                    audit(page,"guided/verify",results)
                    page.set_viewport_size({"width":320,"height":720})
                    page.locator("#mobile-workspace").select_option("overview");loaded(page)
                    page.locator("#workspace-focus").select_option("group:summary")
                    audit(page,"mobile/overview",results)
                    page.get_by_role("button",name="Review recorded decisions",exact=True).click()
                    expect(page.locator("#decision-register-result")).to_have_attribute("data-state","loaded")
                    audit(page,"mobile/recorded-register",results)
                    page.close()
                finally:server.shutdown();thread.join()
            password="synthetic-accessibility-test-only"
            access=Access({"schema":1,"audit_key":"22"*32,"users":{"viewer":new_user("viewer",password,"viewer")}})
            with make_server(customers=1000,port=0,access=access) as server:
                thread=Thread(target=server.serve_forever,daemon=True);thread.start()
                try:
                    page=browser.new_page(viewport={"width":320,"height":720})
                    page.add_init_script(path=str(args.axe.resolve()))
                    page.goto(f"http://127.0.0.1:{server.server_port}/")
                    audit(page,"mobile/sign-in",results)
                    page.get_by_label("Username").fill("viewer")
                    page.get_by_label("Password").fill(password)
                    page.get_by_role("button",name="Sign in",exact=True).click();loaded(page)
                    page.get_by_role("button",name="Open decision workbench",exact=True).click();loaded(page)
                    audit(page,"mobile/viewer-records",results)
                    page.close()
                finally:server.shutdown();thread.join()
            browser.close()
    finally:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps({"schema":"insurflow-accessibility-audit-v2","gate":GATE,"tags":TAGS,
            "required_states":sorted(REQUIRED_STATES),
            "states":results,"state_count":len(results),
            "limitations":["Automated checks do not establish WCAG conformance.",
                           "Incomplete checks, screen-reader and human task evaluation remain outstanding."]},indent=2)+"\n",encoding="utf-8")
    failed=[(r["state"],r["gated_violations"]) for r in results if r["gated_violations"]]
    actual=[r["state"] for r in results]
    if len(actual)!=len(REQUIRED_STATES) or set(actual)!=REQUIRED_STATES:
        raise SystemExit("Incomplete or duplicated accessibility audit coverage")
    if failed:raise SystemExit("Accessibility gate failed: "+str(failed))
if __name__=="__main__":main()
