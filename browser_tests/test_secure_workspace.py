"""Real Chromium role and session acceptance on a separate secure workspace."""
from pathlib import Path
import json
import threading
import tempfile
from insurflow.revisions import Registry
from insurflow.snapshot import MemorySource
from insurflow.lifecycle import generate_book
from playwright.sync_api import sync_playwright,expect
from insurflow.security import Access,new_user
from insurflow.workspace import make_server
from insurflow.evidence import fingerprint

PASSWORD="synthetic-browser-test-42"

def navigate(page,view):
    selector=page.locator("#mobile-workspace")
    if selector.is_visible():
        selector.select_option(view)
        expect(selector).to_have_value(view)
    else:
        page.locator('button[data-view="'+view+'"]').click()
    # Full-report legacy regression continues to exercise every original panel.
    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
    focus=page.locator("#workspace-focus")
    if focus.is_visible():focus.select_option("all")


def login(page,base,role):
    page.goto(base)
    expect(page.get_by_role("heading",name="Sign in",exact=True)).to_be_visible()
    page.get_by_label("Username").fill(role)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button",name="Sign in").click()
    expect(page.locator("#session-context")).to_contain_text(role)
    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)

def test_authenticated_workflow():
    out=Path("browser-artifacts")
    out.mkdir(exist_ok=True)
    config={"schema":1,"audit_key":"ab"*32,"users":{r:new_user(r,PASSWORD,r) for r in ("analyst","reviewer","viewer")}}
    with tempfile.TemporaryDirectory() as folder:
        with Registry(Path(folder)/"snapshots.sqlite3") as registry:
            revision=registry.stage(MemorySource(generate_book(1000)))
            registry.switch(revision,None)
            source=registry.pinned_source()
    with make_server(customers=1000,port=0,access=Access(config),source=source) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        base="http://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                page=browser.new_page(viewport={"width":1440,"height":1000})
                errors=[]
                page.on("pageerror",lambda error:errors.append(str(error)))
                page.goto(base)
                page.screenshot(path=str(out/"secure-login-desktop.png"))
                assert page.request.get(base+"/api/overview").status==401
                login(page,base,"analyst")
                navigate(page,"joint")
                expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                page.get_by_role("button",name="Preview investment evidence").click()
                expect(page.locator("#investment-evidence-result")).to_have_attribute("data-state","loaded",timeout=30000)
                page.get_by_role("button",name="Record investment case").click()
                expect(page.locator(".investment-evidence [role=status]")).to_contain_text("Recorded investment #",timeout=30000)
                navigate(page,"investigation")
                expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                page.locator(".investigation-priority").locator("button").first.click()
                page.get_by_role("button",name="Run planning and stress tests").click()
                expect(page.get_by_role("heading",name="Challenge the selected strategy")).to_be_visible(timeout=30000)
                page.get_by_role("button",name="Record investigation",exact=True).click()
                expect(page.get_by_role("heading",name="Verify and preserve the evidence")).to_be_visible(timeout=30000)
                with page.expect_download() as fixture:
                    page.get_by_role("button",name="Download synthetic pilot fixture").click()
                page.locator("#investigation-csv").set_input_files(str(fixture.value.path()))
                page.get_by_role("button",name="Evaluate supplied pilot").click()
                expect(page.locator("#investigation-pilot-result")).to_have_attribute("data-state","loaded",timeout=30000)
                page.get_by_role("button",name="Record investigation pilot").click()
                expect(page.locator("#investigation-pilot-status")).to_contain_text("Recorded pilot #",timeout=30000)
                page.get_by_text("Challenge recorded model assumptions",exact=True).click()
                for scenario in ("base","compound_pressure"):
                    page.locator("#plan-sensitivity-scenario").select_option(scenario)
                    page.get_by_role("button",name="Run recorded sensitivity").click()
                    expect(page.locator("#plan-sensitivity-result")).to_have_attribute("data-state","loaded",timeout=60000)
                    page.get_by_role("button",name="Record sensitivity evidence").click()
                    expect(page.locator(".plan-sensitivity [role=status]")).to_contain_text("Recorded sensitivity #",timeout=30000)
                expect(page.locator(".guided-review-panel")).to_contain_text("2 recorded",timeout=30000)
                navigate(page,"integration")
                expect(page.get_by_role("heading",name="Active registry snapshot")).to_be_visible()
                expect(page.locator(".registry-panel")).to_contain_text(revision)
                expect(page.get_by_role("button",name="Export audit checkpoint")).to_be_visible()
                with page.expect_download() as download:
                    page.get_by_role("button",name="Export audit checkpoint").click()
                checkpoint=download.value.path()
                page.locator(".assurance-panel input[type=file]").set_input_files(str(checkpoint))
                page.get_by_role("button",name="Check retained checkpoint").click()
                expect(page.locator(".assurance-panel")).to_contain_text("checkpoint matched")
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=str(out/"secure-audit-desktop.png"),full_page=True)
                page.get_by_role("button",name="Sign out").click()
                expect(page.get_by_role("heading",name="Sign in",exact=True)).to_be_visible()
                assert page.request.get(base+"/api/overview").status==401
                login(page,base,"reviewer")
                navigate(page,"verification")
                expect(page.get_by_role("button",name="Record independent review")).to_be_enabled(timeout=30000)
                expect(page.get_by_role("button",name="Record pilot evidence")).to_be_disabled()
                page.locator("#review-note").fill("Review required before any operational use.")
                page.get_by_role("button",name="Record independent review").click()
                expect(page.locator(".review-panel [role=status]")).to_contain_text("Recorded review #",timeout=30000)
                expect(page.locator(".review-panel")).to_contain_text("reviewer / reviewer")
                page.screenshot(path=str(out/"secure-review-desktop.png"),full_page=True)
                navigate(page,"investigation")
                expect(page.locator(".investigation-priority button")).to_have_count(0)
                page.get_by_role("button",name="Open recorded investigation").click()
                expect(page.get_by_role("button",name="Record guided review")).to_be_enabled(timeout=30000)
                expect(page.get_by_role("button",name="Record investigation pilot")).to_have_count(0)
                expect(page.locator("#investigation-csv")).to_have_count(0)
                page.locator("#guided-review-note").fill("Further work required: synthetic harm fixture.")
                page.get_by_role("button",name="Record guided review").click()
                expect(page.locator(".guided-review-panel")).to_contain_text("Review state: needs work",timeout=30000)
                with page.expect_download() as decision:
                    page.get_by_role("button",name="Export complete decision record").click()
                report=json.loads(decision.value.path().read_text(encoding="utf-8"))
                assert report["plan"]["numerical_profile"]=="decimal-log-v1"
                assert report["bundle_id"]==fingerprint({k:v for k,v in report.items() if k!="bundle_id"})
                assert report["reviews"][0]["actor"]=="reviewer"
                assert len(report["sensitivities"])==2
                assert all(e["actor"]=="analyst" for e in report["sensitivities"])
                assert len(report["reviews"][0]["result"]["sensitivity_refs"])==2
                assert report["reviews"][0]["result"]["reviewed_bundle_id"]
                assert report["sensitivity_status"]=="sensitivity_review_required"
                decision.value.save_as(str(out/"secure-guided-decision.json"))
                with page.expect_download() as brief:
                    page.get_by_role("button",name="Download management brief").click()
                assert report["bundle_id"] in brief.value.path().read_text(encoding="utf-8")
                brief.value.save_as(str(out/"secure-guided-brief.html"))
                page.screenshot(path=str(out/"secure-guided-review.png"),full_page=True)
                page.get_by_role("button",name="Sign out").click()
                expect(page.get_by_role("heading",name="Sign in",exact=True)).to_be_visible()
                page.set_viewport_size({"width":390,"height":844})
                page.screenshot(path=str(out/"secure-login-mobile.png"))
                login(page,base,"viewer")
                navigate(page,"integration")
                expect(page.get_by_role("button",name="Run reconciliation")).to_have_count(0)
                expect(page.get_by_role("heading",name="Recorded integration investigations")).to_be_visible()
                expect(page.get_by_role("heading",name="Investigation integrity")).to_be_visible()
                assert page.request.post(base+"/api/incident",data={"fault":"healthy"},headers={"Origin":base}).status==403
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(out/"secure-viewer-mobile.png"),full_page=True)
                navigate(page,"staffing")
                expect(page.get_by_role("button",name="Compare intraday rosters")).to_have_count(0)
                expect(page.get_by_role("button",name="Run staffing comparison")).to_have_count(0)
                navigate(page,"joint")
                expect(page.get_by_role("button",name="Compare investment strategies")).to_have_count(0)
                expect(page.get_by_role("button",name="Run connected comparison")).to_have_count(0)
                expect(page.get_by_role("heading",name="Recorded investment cases")).to_be_visible()
                navigate(page,"investigation")
                page.get_by_role("button",name="Open recorded investigation").click()
                expect(page.locator(".guided-review-panel")).to_contain_text("Review state: needs work",timeout=30000)
                expect(page.get_by_role("button",name="Record guided review")).to_have_count(0)
                expect(page.get_by_role("button",name="Evaluate supplied pilot")).to_have_count(0)
                expect(page.locator("#investigation-csv")).to_have_count(0)
                expect(page.get_by_role("button",name="Download management brief")).to_be_enabled()
                expect(page.locator(".plan-sensitivity")).to_have_count(0)
                expect(page.get_by_role("button",name="Run recorded sensitivity")).to_have_count(0)
                assert page.request.post(base+"/api/plan-sensitivity",data={"investigation_id":report["investigation_id"],"scenario":"base"},headers={"Origin":base}).status==403
                expect(page.locator(".guided-review-panel")).to_contain_text("2 recorded")
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(out/"secure-guided-viewer.png"),full_page=True)
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown();thread.join()
