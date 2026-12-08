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
            for view in ("overview","diagnosis","decisions","integration"):
                page.locator('button[data-view="'+view+'"]').click()
                expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                expect(page.locator(".visual svg").first).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(output/f"{name}-{view}.png"),full_page=True)
                if view=="decisions":
                    page.locator('input[name="reach"]').fill("0")
                    page.locator('input[name="support_reach"]').fill("0")
                    page.get_by_role("button",name="Compare custom intervention").click()
                    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                    expect(page.get_by_role("cell",name="custom",exact=True).first).to_be_visible()
                    page.screenshot(path=str(output/f"{name}-custom.png"),full_page=True)
            assert not errors, errors
            page.close()
        browser.close()
