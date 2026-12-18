"""Responsive, semantic and source-derived acceptance for the enterprise presentation."""
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright,expect
from insurflow.workspace import make_server
from insurflow.security import Access,new_user

OUT=Path("browser-artifacts")

def fit(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),page.evaluate(
        """() => ({width:innerWidth, document:document.documentElement.scrollWidth,
        offenders:[...document.querySelectorAll('main *,header *')].filter(e=>e.getClientRects().length &&
        e.getBoundingClientRect().right>innerWidth+1 && !e.closest('.tablewrap'))
        .slice(0,10).map(e=>({tag:e.tagName,id:e.id,cls:String(e.className),right:e.getBoundingClientRect().right}))})""")

def contrast(locator):
    return locator.evaluate("""el=>{
      const rgb=s=>s.match(/[0-9.]+/g).map(Number);
      const luminance=c=>c.slice(0,3).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
        .reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
      const foreground=rgb(getComputedStyle(el).color);
      let bg=el,background;
      while(bg){const c=rgb(getComputedStyle(bg).backgroundColor);if(c.length===3||c[3]===1){background=c;break;}bg=bg.parentElement;}
      const a=luminance(foreground),b=luminance(background||[255,255,255]);
      return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);
    }""")

def test_enterprise_operating_review_and_planning():
    OUT.mkdir(exist_ok=True)
    with make_server(customers=1000,port=0) as server:
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for width,height in ((1440,1000),(1024,900),(768,900),(390,844),(320,720)):
                    page=browser.new_page(viewport={"width":width,"height":height},reduced_motion="reduce")
                    errors=[];page.on("pageerror",lambda err:errors.append(str(err)))
                    base="http://127.0.0.1:"+str(server.server_port)
                    page.goto(base)
                    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                    expect(page.locator("#content")).to_have_attribute("aria-busy","false")
                    expect(page.locator("#workspace-route")).to_have_attribute("data-kind","Recorded observations")
                    expect(page.locator(".operating-metrics .metric")).to_have_count(4)
                    data=page.request.get(base+"/api/overview").json()
                    expected=[data["record_counts"]["quotes"],data["quote_conversion"]["eligible"],
                              data["renewal_acceptance"]["eligible"],data["adjustment_referrals"]["eligible"]]
                    cards=page.locator(".operating-metrics .metric-denominator")
                    for i,n in enumerate(expected):
                        assert f"{n:,}" in cards.nth(i).inner_text()
                    expect(page.locator(".executive-review .priority-item").first).to_be_visible(timeout=10000)
                    expect(page.locator(".executive-trends .visual")).to_have_count(2)
                    for selector in (".route-kind",".metric-denominator",".route-action",".finding h3",".findings .text-action"):
                        assert contrast(page.locator(selector).first)>=4.5,selector
                    if width==1440:
                        expect(page.locator("nav .nav-boundary")).to_be_visible()
                        assert contrast(page.locator(".nav-foot-label"))>=4.5
                        expect(page.locator("nav aside")).to_have_count(0)
                    if width<=720:expect(page.locator("nav .nav-boundary")).not_to_be_visible()
                    fit(page)
                    priority=page.locator(".executive-review>.priority-panel")
                    finding=page.locator(".executive-review>.findings")
                    assert priority.bounding_box()["y"]<=finding.bounding_box()["y"]+1
                    if width==1440:
                        assert priority.bounding_box()["y"]<height*.75
                        assert priority.locator(".priority-item").first.bounding_box()["y"]<height
                    if width<=720:expect(page.locator(".mobile-source-boundary")).to_be_visible()
                    page.screenshot(path=str(OUT/f"enterprise-{width}-overview.png"),full_page=True)
                    if width==1440:
                        page.locator(".skip-main").focus()
                        expect(page.locator(".skip-main")).to_be_focused()
                        page.keyboard.press("Enter")
                        expect(page.locator("#main")).to_be_focused()
                    page.get_by_role("button",name="Open decision workbench",exact=True).click()
                    expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                    expect(page.locator("#workspace-route")).to_have_attribute("data-kind","Modelled decision evidence")
                    expect(page.locator(".investigation-step[aria-current=step]")).to_contain_text("Discover")
                    page.get_by_role("button",name="Investigate address lookup",exact=True).click()
                    expect(page.locator(".investigation-step[aria-current=step]")).to_contain_text("Design")
                    expect(page.locator(".design-summary")).to_contain_text("480")
                    expect(page.locator(".design-summary")).to_contain_text("Technology and roster")
                    page.get_by_text("Edit model assumptions and teams",exact=True).click()
                    expect(page.get_by_role("group",name="Demand and contact mix")).to_be_visible()
                    expect(page.get_by_role("group",name="Decision safeguards")).to_be_visible()
                    page.get_by_label("Daily contacts",exact=True).fill("123")
                    expect(page.locator(".design-summary")).to_contain_text("123")
                    page.locator("#investigation-strategy").select_option("digital_only")
                    expect(page.locator(".design-summary")).to_contain_text("Technology only")
                    fit(page)
                    page.screenshot(path=str(OUT/f"enterprise-{width}-planning.png"),full_page=True)
                    assert not errors,errors
                    page.close()
                browser.close()
        finally:server.shutdown();thread.join()

def test_enterprise_authenticated_viewer_at_narrow_width():
    OUT.mkdir(exist_ok=True)
    password="synthetic-viewer-only-2026"
    access=Access({"schema":1,"audit_key":(b"v"*32).hex(),"users":{"viewer":new_user("viewer",password,"viewer")}})
    with make_server(customers=1000,port=0,access=access) as server:
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                page=browser.new_page(viewport={"width":320,"height":720})
                page.goto("http://127.0.0.1:"+str(server.server_port))
                page.get_by_label("Username").fill("viewer")
                page.get_by_label("Password").fill(password)
                fit(page)
                page.screenshot(path=str(OUT/"enterprise-320-login.png"),full_page=True)
                page.get_by_role("button",name="Sign in",exact=True).click()
                expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                expect(page.locator("#session-context")).to_contain_text("viewer / viewer")
                fit(page)
                page.get_by_role("button",name="Open decision workbench",exact=True).click()
                expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                expect(page.get_by_role("heading",name="Recorded investment decisions")).to_be_visible()
                expect(page.get_by_role("button",name="Investigate address lookup",exact=True)).to_have_count(0)
                fit(page)
                page.screenshot(path=str(OUT/"enterprise-320-viewer.png"),full_page=True)
                browser.close()
        finally:server.shutdown();thread.join()

def test_priority_to_recorded_decision_handoff():
    OUT.mkdir(exist_ok=True)
    with make_server(customers=1000,port=0) as server:
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                base="http://127.0.0.1:"+str(server.server_port)
                page=browser.new_page(viewport={"width":1440,"height":1000})
                errors=[];page.on("pageerror",lambda err:errors.append(str(err)))
                requests=[];page.on("request",lambda req:requests.append(req.url))
                page.goto(base)
                expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                assert not any("/api/decision-register" in url for url in requests)
                page.get_by_role("button",name="Review recorded decisions",exact=True).click()
                expect(page.locator("#workspace-focus")).to_have_value("group:register")
                expect(page.locator("#decision-register-result")).to_have_attribute("data-state","loaded")
                expect(page.get_by_text("No investigations have been recorded for this dataset.",exact=True)).to_be_visible()
                page.locator("#workspace-focus").select_option("group:summary")
                page.get_by_role("button",name="Plan investigation: address lookup",exact=True).click()
                expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                expect(page.locator(".investigation-step[aria-current=step]")).to_contain_text("Design")
                expect(page.locator(".investigation-body>h2")).to_be_focused()
                expect(page.locator(".investigation-body")).to_contain_text("address lookup")
                page.get_by_text("Edit model assumptions and teams",exact=True).click()
                page.get_by_label("Daily contacts",exact=True).fill("40")
                page.get_by_role("button",name="Run planning and stress tests").click()
                expect(page.locator(".investigation-step[aria-current=step]")).to_contain_text("Challenge",timeout=60000)
                page.get_by_role("button",name="Record investigation",exact=True).click()
                expect(page.locator(".investigation-step[aria-current=step]")).to_contain_text("Verify",timeout=60000)
                report=page.request.get(base+"/api/decision-register").json()
                assert report["returned"]==1
                entry=report["rows"][0]
                assert entry["reason"]=="address_lookup"
                assert entry["state"]=="action_required"
                assert "pilot_missing" in entry["blockers"]
                page.locator('nav button[data-view="overview"]').click()
                expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                page.get_by_role("button",name="Review recorded decisions",exact=True).click()
                expect(page.locator("#decision-register-result")).to_have_attribute("data-state","loaded")
                expect(page.locator(".register-row")).to_have_count(1)
                expect(page.locator(".register-row")).to_contain_text("pilot missing")
                fit(page)
                page.screenshot(path=str(OUT/"enterprise-connected-register.png"),full_page=True)
                # A real intervening evidence write changes the bundle after the register was loaded.
                csv=page.request.get(base+f"/api/investigation-template?id={entry['id']}&scenario=harm").text()
                headers={"Origin":base,"Content-Type":"application/json"}
                body={"investigation_id":entry["id"],"csv":csv}
                preview=page.request.post(base+"/api/investigation-pilot",data=body,headers=headers)
                assert preview.status==200
                saved=page.request.post(base+"/api/investigation-pilot",data={**body,"evidence_id":preview.json()["evidence_id"]},headers=headers)
                assert saved.status==201
                page.get_by_role("button",name=f"Open investigation #{entry['id']}",exact=True).click()
                expect(page.locator(".investigation-step[aria-current=step]")).to_contain_text("Verify",timeout=30000)
                expect(page.locator(".investigation-body")).to_contain_text(f"Recorded investigation #{entry['id']}")
                expect(page.get_by_role("button",name="Download management brief")).to_be_visible()
                expect(page.locator(".handoff-notice")).to_contain_text("Evidence changed since the register was loaded")
                page.set_viewport_size({"width":390,"height":844})
                page.locator("#mobile-workspace").select_option("overview")
                expect(page.locator("#status")).to_have_text("Report loaded.",timeout=30000)
                page.get_by_role("button",name="Review recorded decisions",exact=True).click()
                expect(page.locator(".register-row")).to_have_count(1)
                fit(page)
                page.screenshot(path=str(OUT/"enterprise-connected-register-mobile.png"),full_page=True)
                assert not errors,errors
                browser.close()
        finally:server.shutdown();thread.join()
