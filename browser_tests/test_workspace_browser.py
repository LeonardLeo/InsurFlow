"""Browser acceptance checks; run with pytest and Playwright installed."""
from pathlib import Path
import threading
import pytest
from playwright.sync_api import sync_playwright, expect
from insurflow.workspace import make_server

@pytest.fixture(scope="module")
def base_url():
    with make_server(customers=1000, port=0) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            yield "http://127.0.0.1:"+str(server.server_port)
        finally:
            server.shutdown()
            thread.join()

def test_workspaces(base_url):
    output=Path("browser-artifacts")
    output.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch()
        for width,height,name in [(1440,1000,"desktop"),(390,844,"mobile")]:
            page=browser.new_page(viewport={"width":width,"height":height})
            errors=[]
            page.on("pageerror",lambda error:errors.append(str(error)))
            page.goto(base_url)
            if name=="mobile":
                assert page.locator("nav").bounding_box()["height"] <= 80
            for view in ("overview","diagnosis","decisions","integration"):
                page.locator('button[data-view="'+view+'"]').click()
                expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                expect(page.locator(".visual svg").first).to_be_visible()
                assert page.locator(".plot-mark").evaluate_all("(els)=>els.every(e=>e.getBoundingClientRect().width<=e.parentElement.clientWidth+1)")
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(output/f"{name}-{view}.png"),full_page=True)
                if view=="decisions":
                    page.locator("#custom-settings summary").click()
                    page.locator('input[name="reach"]').fill("0")
                    page.locator('input[name="support_reach"]').fill("0")
                    page.get_by_role("button",name="Compare custom intervention").click()
                    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                    expect(page.get_by_role("cell",name="custom",exact=True).first).to_be_visible()
                    page.screenshot(path=str(output/f"{name}-custom.png"),full_page=True)
            page.locator("#incident-fault").select_option("duplicate")
            page.get_by_role("button",name="Run reconciliation").click()
            expect(page.locator("#incident-result")).to_have_attribute("data-state","blocked",timeout=30000)
            expect(page.locator("#incident-result")).to_contain_text("Import blocked")
            page.screenshot(path=str(output/f"{name}-incident-blocked.png"),full_page=True)
            page.locator("#incident-fault").select_option("healthy")
            page.get_by_role("button",name="Run reconciliation").click()
            expect(page.locator("#incident-result")).to_have_attribute("data-state","reconciled",timeout=30000)
            page.screenshot(path=str(output/f"{name}-incident-recovered.png"),full_page=True)
            page.locator('button[data-view="diagnosis"]').click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            before=page.locator(".journey-steps").inner_text()
            page.locator("#journey-path").select_option(index=1)
            assert page.locator(".journey-steps").inner_text()!=before
            page.locator('button[data-view="overview"]').click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            page.get_by_role("button",name="Inspect integration reliability").click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            expect(page.locator("#incident-fault")).to_be_visible()
            page.locator('button[data-view="staffing"]').click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            expect(page.get_by_role("cell",name="8 agents",exact=True)).to_be_visible()
            page.locator('input[name="agents"]').fill("6,9")
            page.locator('input[name="contacts"]').fill("300")
            page.get_by_role("button",name="Run staffing comparison").click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            expect(page.get_by_role("cell",name="6 agents",exact=True)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(output/f"{name}-staffing.png"),full_page=True)
            page.locator('button[data-view="joint"]').click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            expect(page.get_by_role("cell",name="digital only",exact=True).first).to_be_visible()
            page.locator('#content input[name="reach"]').fill("0")
            page.locator('#content input[name="support_reach"]').fill("0")
            page.locator('#content select[name="profile"]').select_option("morning_peak")
            page.get_by_role("button",name="Compare investment strategies").click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            expect(page.get_by_role("cell",name="digital only",exact=True).first).to_be_visible()
            row=page.get_by_role("row").filter(has=page.get_by_role("cell",name="digital only",exact=True)).first
            expect(row.get_by_role("cell").nth(2)).to_have_text("0")
            page.screenshot(path=str(output/f"{name}-investment.png"),full_page=True)
            page.locator('button[data-view="ledger"]').click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            expect(page.get_by_role("heading",name="Invoice preview (first 30)")).to_be_visible()
            assert page.locator(".metric strong").evaluate_all("(els)=>els.every(e=>e.scrollWidth<=e.clientWidth+1)")
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(output/f"{name}-billing.png"),full_page=True)
            page.locator('button[data-view="linked"]').click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            page.locator("#linked-product").select_option("home")
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            expect(page.locator("#linked-product")).to_have_value("home")
            page.get_by_role("button",name="Inspect policy timeline").click()
            expect(page.locator("#policy-detail")).to_have_attribute("data-state","loaded",timeout=30000)
            expect(page.get_by_role("heading",name="Cross-system policy timeline")).to_be_visible()
            page.screenshot(path=str(output/f"{name}-policy-journey.png"),full_page=True)
            page.locator('button[data-view="verification"]').click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            expect(page.locator(".pilot-verdict")).to_be_visible()
            page.get_by_role("button",name="Record pilot evidence").click()
            expect(page.locator("#pilot-save")).to_contain_text("Recorded pilot #",timeout=30000)
            expect(page.get_by_role("heading",name="Recorded investigations")).to_be_visible()
            with page.expect_download() as download:
                page.get_by_role("button",name="Export investigation history").click()
            assert download.value.suggested_filename=="verification-history.json"
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(output/f"{name}-verification.png"),full_page=True)
            page.locator('button[data-view="overview"]').click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            page.get_by_role("button",name="Investigate address lookup").click()
            expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
            expect(page.locator("#reason")).to_have_value("address_lookup")
            page.locator("#evidence-option").select_option("assisted_digital")
            page.get_by_role("button",name="Build evidence dossier").click()
            expect(page.locator("#evidence-result")).to_have_attribute("data-state","loaded",timeout=30000)
            page.get_by_role("button",name="Record dossier",exact=True).click()
            expected="Recorded dossier #" if name=="desktop" else "Already recorded as #"
            expect(page.locator(".evidence-panel [role=status]")).to_contain_text(expected,timeout=30000)
            history=page.request.get(base_url+"/api/history?kind=decision").json()
            assert len(history["entries"])==1
            assert history["entries"][0]["result"]["option"]=="assisted_digital"
            with page.expect_download() as download:
                page.get_by_role("button",name="Export dossier JSON").click()
            assert download.value.suggested_filename.startswith("insurflow-evidence-")
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(output/f"{name}-evidence.png"),full_page=True)
            assert not errors, errors
            page.close()
        browser.close()
