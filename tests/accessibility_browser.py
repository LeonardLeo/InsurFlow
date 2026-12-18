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
from insurflow.market_population import PROFILE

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
EXPORTS=("executive-story","investment-planning","investment-with-pilot","decision-pending","decision-outdated")
REQUIRED_STATES.update("export/"+name+"/"+size for name in EXPORTS for size in ("desktop","mobile"))
REQUIRED_STATES.update("market/"+view+"/"+size for view in ("overview","history","risk") for size in ("desktop","mobile"))
REQUIRED_STATES.update("market/"+view+"/"+size for view in ("history-chart","history-last-page","risk-categories","risk-reserves","risk-demand") for size in ("desktop","mobile"))
TAGS=["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa","best-practice"]

def export_documents():
    from insurflow.executive_story import build_story,render_story
    from insurflow.executive import render_brief
    from insurflow.investment_evidence import build_investment_evidence,assess_supplied_pilot,demo_csv
    from insurflow.lifecycle import generate_book
    from insurflow.linked import generate_linked
    from insurflow.decision_record import bundle,review,html_brief
    from test_investment_evidence import example_plan
    story=build_story();plan=story["plan"]
    book=generate_book(1000);records=generate_linked(book,1000)
    legacy=build_investment_evidence(book,records,example_plan(),runs=3)
    pilot=assess_supplied_pilot(legacy,demo_csv(legacy["plan_id"],"small"))
    initial={"id":2,"actor":"analyst","recorded_at":"2026-01-01T00:00:00Z","result":story["benchmark_fixtures"]["safe"]}
    adverse={"id":4,"actor":"analyst","recorded_at":"2026-01-01T00:02:00Z","result":story["benchmark_fixtures"]["harm"]}
    assessment=review(plan,1,[initial],2,"needs_work","Synthetic acceptance only.","reviewer","analyst")
    entry={"id":3,"actor":"reviewer","recorded_at":"2026-01-01T00:01:00Z","result":assessment}
    outdated=bundle(plan,1,[initial,adverse],[entry],"analyst")
    assert outdated["status"]=="review_outdated"
    return {"executive-story":render_story(story),"investment-planning":render_brief(legacy),
            "investment-with-pilot":render_brief(legacy,pilot),
            "decision-pending":html_brief(bundle(plan,1,[],[],"analyst")),
            "decision-outdated":html_brief(outdated)}

def audit_exports(browser,axe,results,output):
    docs=export_documents()
    assert set(docs)==set(EXPORTS)
    output.mkdir(parents=True,exist_ok=True)
    for name,html in docs.items():
        (output/(name+".html")).write_text(html,encoding="utf-8")
        for size,viewport in (("desktop",{"width":1440,"height":1000}),("mobile",{"width":320,"height":720})):
            page=browser.new_page(viewport=viewport)
            page.set_content(html,wait_until="load")
            page.add_script_tag(path=str(axe.resolve()))
            audit(page,"export/"+name+"/"+size,results)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),name
            regions=page.locator('.report-table')
            assert regions.count()==page.locator("table").count()
            names=regions.evaluate_all("els=>els.map(e=>e.getAttribute('aria-label'))")
            assert len(names)==len(set(names)) and all(names)
            # Capture the unscrolled reading state before focus and animated keyboard input.
            assert regions.evaluate_all("els=>els.every(e=>e.scrollLeft===0)"),name
            page.screenshot(path=str(output/(name+"-"+size+".png")),full_page=True)
            results[-1]["initial_table_scroll_offsets"]=regions.evaluate_all("els=>els.map(e=>e.scrollLeft)")
            contrast=[]
            keyboard_scrolled=0
            for region in regions.all():
                assert region.locator("caption").inner_text()==region.get_attribute("aria-label")
                # Check explicit colours including clipped cells and short values.
                ratios=region.locator("caption,th,td").evaluate_all("""els=>{
                  const linear=v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4};
                  const luminance=s=>{const a=s.match(/[0-9.]+/g).map(Number);return .2126*linear(a[0])+.7152*linear(a[1])+.0722*linear(a[2])};
                  return els.map(e=>{const c=getComputedStyle(e),a=luminance(c.color),b=luminance(c.backgroundColor);
                    return {ratio:(Math.max(a,b)+.05)/(Math.min(a,b)+.05),background:c.backgroundColor}});
                }""")
                for item in ratios:
                    assert item["background"].startswith("rgb("),item
                    assert item["ratio"]>=4.5,item
                contrast.extend(item["ratio"] for item in ratios)
                assert region.locator("thead th:not([scope=col])").count()==0
                region.focus();expect(region).to_be_focused()
                if size=="mobile" and region.evaluate("e=>e.scrollWidth>e.clientWidth"):
                    assert region.evaluate("e=>e.scrollLeft===0"),name
                    page.keyboard.press("ArrowRight")
                    page.wait_for_function("e=>e.scrollLeft>0",arg=region.element_handle(),timeout=3000)
                    keyboard_scrolled+=1
            results[-1]["keyboard_scrolled_regions"]=keyboard_scrolled
            results[-1]["explicit_cell_contrast"]={"cells":len(contrast),"minimum_ratio":min(contrast)}
            if size=="mobile":
                assert page.locator(".report-scroll-hint:visible").count()==regions.count()
            else:assert page.locator(".report-scroll-hint:visible").count()==0
            page.close()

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
            with make_server(customers=1000,port=0,population_profile=PROFILE) as server:
                thread=Thread(target=server.serve_forever,daemon=True);thread.start()
                try:
                    for size,viewport in (("desktop",{"width":1440,"height":1000}),("mobile",{"width":320,"height":720})):
                        page=browser.new_page(viewport=viewport)
                        page.add_init_script(path=str(args.axe.resolve()))
                        page.goto(f"http://127.0.0.1:{server.server_port}/");loaded(page)
                        audit(page,"market/overview/"+size,results)
                        page.locator("#workspace-focus").select_option("group:history")
                        panel=page.locator(".market-history")
                        expect(panel.locator(":scope > p[role=status]")).to_contain_text("dated financial rows",timeout=60000)
                        panel.get_by_label("Product",exact=True).select_option("motor")
                        audit(page,"market/history/"+size,results)
                        panel.get_by_text("View closing balance chart",exact=True).click()
                        audit(page,"market/history-chart/"+size,results)
                        panel.get_by_text("View closing balance chart",exact=True).click()
                        for _ in range(2):
                            panel.get_by_role("button",name="Next",exact=True).click()
                        audit(page,"market/history-last-page/"+size,results)
                        page.locator("#workspace-focus").select_option("group:risk")
                        panel=page.locator(".market-risk")
                        expect(panel.locator(":scope > p[role=status]")).to_contain_text("reported claims",timeout=60000)
                        audit(page,"market/risk/"+size,results)
                        for value,name in (("1","risk-categories"),("2","risk-reserves"),("3","risk-demand")):
                            panel.get_by_label("Analysis section").select_option(value)
                            audit(page,"market/"+name+"/"+size,results)
                            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                        page.close()
                finally:server.shutdown();thread.join()
            audit_exports(browser,args.axe,results,args.output.parent/"report-accessibility-artifacts")
            browser.close()
    finally:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps({"schema":"insurflow-accessibility-audit-v3","gate":GATE,"tags":TAGS,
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
