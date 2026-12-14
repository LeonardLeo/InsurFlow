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
                    history_requests=[]
                    risk_requests=[]
                    page.on("request",lambda r:risk_requests.append(r.url) if "/api/market-risk" in r.url else None)
                    page.on("request",lambda r:history_requests.append(r.url) if "/api/market-history" in r.url else None)
                    page.goto(base)
                    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=60000)
                    data = page.request.get(base+"/api/overview").json()["population"]
                    assert data["record_counts"]["customers"] == 75000
                    expect(page.locator(".operating-metrics")).to_contain_text("75,000")
                    expect(page.locator(".operating-metrics")).to_contain_text(f'{data["record_counts"]["policies"]:,}')
                    expect(page.locator(".operating-metrics")).to_contain_text(f'{data["service_events"]:,}')
                    expect(page.locator(".operating-metrics")).to_contain_text("historical premium anchors only")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    expect(page.locator(".population-strip")).to_be_visible()
                    expect(page.locator(".operating-metrics .metric")).to_have_count(4)
                    if width==1440:
                        assert page.locator(".executive-review>.priority-panel").bounding_box()["y"] < height*.75
                    page.screenshot(path=str(out/f"market-75000-{width}.png"),full_page=True)
                    assert not history_requests and not risk_requests
                    page.locator("#workspace-focus").select_option("group:history")
                    panel=page.locator(".market-history")
                    expect(panel.get_by_role("status")).to_contain_text("dated financial rows",timeout=120000)
                    h=page.request.get(base+"/api/market-history",timeout=120000).json()
                    expect(panel).to_contain_text(f'{h["totals"]["charges"]:,}')
                    expect(panel).to_contain_text(f'{h["totals"]["settled"]:,}')
                    expect(panel).to_contain_text("Later receipts and claim outcomes are invented")
                    expect(panel).to_contain_text(f'{h["totals"]["renewal_terms"]:,}')
                    picker=panel.get_by_label("Product",exact=True)
                    expect(picker).to_have_value("all")
                    monthly=panel.get_by_role("region",name="Monthly movement detail table")
                    expect(monthly.locator("tbody tr")).to_have_count(24)
                    for product in ("home","motor"):
                        picker.select_option(product)
                        closing=[m for m in h["monthly"] if m["product"]==product][-1]["closing_net_pence"]
                        expect(monthly.locator("tbody tr").last.locator("td").last).to_have_text(f'£{closing/100:,.2f}')
                    picker.select_option("all")
                    closing=h["totals"]["outstanding_pence"]-h["totals"]["credit_pence"]
                    expect(monthly.locator("tbody tr").last.locator("td").last).to_have_text(f'£{closing/100:,.2f}')
                    assert len(history_requests)==1
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.screenshot(path=str(out/f"market-history-75000-{width}.png"),full_page=True)
                    assert not risk_requests
                    page.locator("#workspace-focus").select_option("group:risk")
                    risk_panel=page.locator(".market-risk")
                    expect(risk_panel.get_by_role("status")).to_contain_text("reported claims",timeout=120000)
                    r=page.request.get(base+"/api/market-risk",timeout=120000).json()
                    expect(risk_panel.get_by_role("region",name="Claims by category table").locator("tbody tr")).to_have_count(10)
                    expect(risk_panel.get_by_role("region",name="Paired demand scenarios table").locator("tbody tr")).to_have_count(12)
                    expect(risk_panel).to_contain_text(f'£{r["claims"]["totals"]["case_reserve_pence"]/100:,.2f}')
                    expect(risk_panel).to_contain_text("no IBNR")
                    assert len(risk_requests)==1
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.screenshot(path=str(out/f"market-risk-75000-{width}.png"),full_page=True)
                    assert not errors, errors
                    page.close()
                browser.close()
        finally:
            server.shutdown()
            worker.join()
