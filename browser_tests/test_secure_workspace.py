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

PASSWORD="synthetic-browser-test-42"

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
                page.locator('button[data-view="joint"]').click()
                expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                page.get_by_role("button",name="Preview investment evidence").click()
                expect(page.locator("#investment-evidence-result")).to_have_attribute("data-state","loaded",timeout=30000)
                page.get_by_role("button",name="Record investment case").click()
                expect(page.locator(".investment-evidence [role=status]")).to_contain_text("Recorded investment #",timeout=30000)
                page.locator('button[data-view="integration"]').click()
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
                page.locator('button[data-view="verification"]').click()
                expect(page.get_by_role("button",name="Record independent review")).to_be_enabled(timeout=30000)
                expect(page.get_by_role("button",name="Record pilot evidence")).to_be_disabled()
                page.locator("#review-note").fill("Review required before any operational use.")
                page.get_by_role("button",name="Record independent review").click()
                expect(page.locator(".review-panel [role=status]")).to_contain_text("Recorded review #",timeout=30000)
                expect(page.locator(".review-panel")).to_contain_text("reviewer / reviewer")
                page.screenshot(path=str(out/"secure-review-desktop.png"),full_page=True)
                page.get_by_role("button",name="Sign out").click()
                expect(page.get_by_role("heading",name="Sign in",exact=True)).to_be_visible()
                page.set_viewport_size({"width":390,"height":844})
                page.screenshot(path=str(out/"secure-login-mobile.png"))
                login(page,base,"viewer")
                page.locator('button[data-view="integration"]').click()
                expect(page.get_by_role("button",name="Run reconciliation")).to_be_disabled()
                expect(page.get_by_role("heading",name="Investigation integrity")).to_be_visible()
                assert page.request.post(base+"/api/incident",data={"fault":"healthy"},headers={"Origin":base}).status==403
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(out/"secure-viewer-mobile.png"),full_page=True)
                page.locator('button[data-view="staffing"]').click()
                expect(page.get_by_role("button",name="Compare intraday rosters")).to_be_disabled()
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown();thread.join()
