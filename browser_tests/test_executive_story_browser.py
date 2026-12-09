"""Check the actual standalone executive story in Chromium."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from insurflow.executive_story import build_story,render_story
import json

def test_executive_story():
    out=Path("browser-artifacts")
    out.mkdir(exist_ok=True)
    story=build_story()
    path=out/"executive-story.html"
    path.write_text(render_story(story),encoding="utf-8")
    (out/"executive-story.json").write_text(json.dumps(story,indent=2,allow_nan=False),encoding="utf-8")
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for name,width,height in (("desktop",1440,1000),("mobile",390,844)):
            page=browser.new_page(viewport={"width":width,"height":height})
            page.goto(path.resolve().as_uri())
            expect(page.get_by_role("heading",name="Should we invest in this servicing change?")).to_be_visible()
            expect(page.locator("table")).to_have_count(4)
            expect(page.locator("footer")).to_contain_text(story["story_id"])
            expect(page.locator(".lead")).to_contain_text("Do not progress to deployment")
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            assert page.locator(".measures div").evaluate_all("(els)=>els.every(e=>e.scrollWidth<=e.clientWidth+1)")
            page.screenshot(path=str(out/f"{name}-executive-story.png"),full_page=True)
            page.screenshot(path=str(out/f"{name}-executive-story-first.png"))
            page.close()
        browser.close()
