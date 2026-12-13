"""The actual 75,000-customer presentation, at desktop and narrow mobile widths."""
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect
from insurflow.workspace import make_server
from insurflow.market_population import PROFILE

def test_market_population_dashboard():
    out = Path("browser-artifacts")
    out.mkdir(exist_ok=True)
    with make_server(customers=75000, port=0, population_profile=PROFILE) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                for width,height in ((1440,1000),(390,844)):
                    page = browser.new_page(viewport={"width":width,"height":height}, reduced_motion="reduce")
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    base = f"http://127.0.0.1:{server.server_port}"
                    page.goto(base)
                    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=60000)
                    data = page.request.get(base+"/api/overview").json()["population"]
                    assert data["record_counts"]["customers"] == 75000
                    expect(page.locator(".operating-metrics")).to_contain_text("75,000")
                    expect(page.locator(".operating-metrics")).to_contain_text(f'{data["record_counts"]["policies"]:,}')
                    expect(page.locator(".operating-metrics")).to_contain_text(f'{data["service_events"]:,}')
                    expect(page.locator(".operating-metrics")).to_contain_text("historical premium anchors only")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.screenshot(path=str(out/f"market-75000-{width}.png"),full_page=True)
                    assert not errors, errors
                    page.close()
                browser.close()
        finally:
            server.shutdown()
            worker.join()
