"""Task defaults and all-panel reachability for each specialist workspace."""
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright,expect
from insurflow.workspace import make_server

def test_task_navigation():
    out=Path("browser-artifacts");out.mkdir(exist_ok=True)
    with make_server(customers=1000,port=0) as server:
        t=Thread(target=server.serve_forever,daemon=True);t.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for name,width,height in (("desktop",1440,1000),("mobile",390,844)):
                    page=browser.new_page(viewport={"width":width,"height":height})
                    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto("http://127.0.0.1:"+str(server.server_port))
                    for view in ("overview","diagnosis","linked","decisions","staffing","joint","ledger","verification","integration"):
                        if name=="mobile":page.locator("#mobile-workspace").select_option(view)
                        else:page.locator('nav button[data-view="'+view+'"]').click()
                        expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                        outline=page.locator("#workspace-outline");focus=page.locator("#workspace-focus")
                        expect(outline).to_have_attribute("data-focus","group:summary")
                        expect(focus).to_have_value("group:summary")
                        assert page.locator("#content > [hidden]").count()>0
                        assert page.locator("#content > :not([hidden])").count()>0
                        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), page.evaluate("""() => ({viewport:innerWidth, document:document.documentElement.scrollWidth, workspace:document.body.dataset.workspace, focus:document.querySelector('#workspace-outline')?.dataset.focus, offenders:[...document.querySelectorAll('main *')].filter(e=>e.getClientRects().length && e.getBoundingClientRect().right>innerWidth+1 && !e.closest('.tablewrap')).slice(0,12).map(e=>({tag:e.tagName,id:e.id,cls:String(e.className),right:Math.round(e.getBoundingClientRect().right)}))})""")
                        page.screenshot(path=str(out/f"{name}-task-{view}.png"),full_page=True)
                        task_values=focus.locator('optgroup[label="Task sections"] option').evaluate_all("(els)=>els.map(e=>e.value)")
                        for value in task_values:
                            if name=="desktop":outline.locator('button[data-focus="'+value+'"]').click()
                            else:focus.select_option(value)
                            expect(outline).to_have_attribute("data-focus",value)
                            assert page.locator("#content > :not([hidden])").count()>0
                            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), page.evaluate("""() => ({viewport:innerWidth, document:document.documentElement.scrollWidth, workspace:document.body.dataset.workspace, focus:document.querySelector('#workspace-outline')?.dataset.focus, offenders:[...document.querySelectorAll('main *')].filter(e=>e.getClientRects().length && e.getBoundingClientRect().right>innerWidth+1 && !e.closest('.tablewrap')).slice(0,12).map(e=>({tag:e.tagName,id:e.id,cls:String(e.className),right:Math.round(e.getBoundingClientRect().right)}))})""")
                        focus.select_option("all")
                        expect(outline).to_have_attribute("data-focus","all")
                        assert page.locator("#content > [hidden]").count()==0
                    if name=="mobile":page.locator("#mobile-workspace").select_option("ledger")
                    else:page.locator('nav button[data-view="ledger"]').click()
                    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                    page.locator("#workspace-focus").select_option("group:summary")
                    expect(page.get_by_role("heading",name="Invoice preview (first 30)")).to_be_hidden()
                    page.locator("#workspace-focus").select_option("group:records")
                    expect(page.get_by_role("heading",name="Invoice preview (first 30)")).to_be_visible()
                    page.locator("#workspace-focus").select_option("group:temporal")
                    expect(page.get_by_role("heading",name="As-of policy and billing replay")).to_be_visible()
                    assert page.locator("#temporal-cutoff").evaluate("(e)=>e.getBoundingClientRect().right <= innerWidth")
                    if name=="mobile":
                        page.set_viewport_size({"width":320,"height":844})
                        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), page.evaluate("""() => ({viewport:innerWidth, document:document.documentElement.scrollWidth, workspace:document.body.dataset.workspace, focus:document.querySelector('#workspace-outline')?.dataset.focus, offenders:[...document.querySelectorAll('main *')].filter(e=>e.getClientRects().length && e.getBoundingClientRect().right>innerWidth+1 && !e.closest('.tablewrap')).slice(0,12).map(e=>({tag:e.tagName,id:e.id,cls:String(e.className),right:Math.round(e.getBoundingClientRect().right)}))})""")
                        page.set_viewport_size({"width":width,"height":height})
                    page.get_by_role("button",name="Replay known events").click()
                    result=page.locator("#temporal-billing-result")
                    expect(result).to_have_attribute("data-state","loaded",timeout=10000)
                    expect(result.get_by_text("£365.00",exact=True)).to_be_visible()
                    page.locator("#temporal-cutoff").select_option("2024-06-21")
                    expect(result).not_to_have_attribute("data-state","loaded")
                    page.get_by_role("button",name="Replay known events").click()
                    expect(result).to_have_attribute("data-state","loaded",timeout=10000)
                    expect(result.get_by_text("credit note",exact=True)).to_be_visible()
                    expect(result.get_by_text("£250.00",exact=True).first).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), page.evaluate("""() => ({viewport:innerWidth, document:document.documentElement.scrollWidth, workspace:document.body.dataset.workspace, focus:document.querySelector('#workspace-outline')?.dataset.focus, offenders:[...document.querySelectorAll('main *')].filter(e=>e.getClientRects().length && e.getBoundingClientRect().right>innerWidth+1 && !e.closest('.tablewrap')).slice(0,12).map(e=>({tag:e.tagName,id:e.id,cls:String(e.className),right:Math.round(e.getBoundingClientRect().right)}))})""")
                    page.screenshot(path=str(out/f"{name}-temporal-billing.png"),full_page=True)
                    if name=="mobile":page.locator("#mobile-workspace").select_option("overview")
                    else:page.locator('nav button[data-view="overview"]').click()
                    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                    page.locator("#workspace-focus").select_option("group:summary")
                    page.get_by_role("button",name="Investigate address lookup").click()
                    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                    expect(page.locator("#workspace-focus")).to_have_value("group:evidence")
                    expect(page.get_by_role("button",name="Build evidence dossier")).to_be_visible()
                    assert not errors,errors
                    page.close()
                browser.close()
        finally:server.shutdown();t.join()
