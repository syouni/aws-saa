"""SAA enlarged mobile glossary: room to type, native focus and Clear kept."""
import importlib.util
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("glossary", Path(__file__).with_name("reader-glossary-search.py"))
gl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gl)

GEOMETRY = """() => {
  const search = document.querySelector('#glossary input[type=search]');
  const row = search.closest('.reader-term-controls');
  const clear = row.querySelector('button');
  const rect = element => {
    const r = element.getBoundingClientRect();
    return [r.x,r.y,r.width,r.height].map(v=>Math.round(v*10)/10);
  };
  return {field:rect(search),clear:rect(clear),row:rect(row),
          display:getComputedStyle(row).display, size:getComputedStyle(search).fontSize,
          overflow:document.documentElement.scrollWidth-innerWidth};
}"""

READ_STATE = """() => Object.fromEntries(Object.entries(localStorage)
  .filter(([key])=>/^study-lab:read|^saa-practice-v1:/.test(key)))"""


def run(browser, course, width, height, scale, theme, baseline=False):
    blocked, errors = [], []
    with browser.new_context(viewport={"width":width,"height":height},color_scheme=theme,
                             is_mobile=True,has_touch=True) as ctx:
        gl.hook(ctx,blocked)
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
          document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
        page=ctx.new_page()
        page.on("pageerror",lambda err:errors.append(str(err)))
        url=gl.base.ORIGIN+gl.path(course)+"#glossary"
        page.goto(url)
        field=page.get_by_role("searchbox",name="搜索术语")
        clear=page.get_by_role("button",name="清除",exact=True)
        expect(clear).to_be_disabled()
        expect(field).to_be_visible()
        gl.settle(page)
        coords=page.evaluate(GEOMETRY)
        assert coords["overflow"]==0
        assert min(coords["field"][2:])>=44
        assert min(coords["clear"][2:])>=44
        stack=course=="saa" and scale==200 and not baseline
        if stack:
            assert coords["display"]=="grid" and abs(coords["field"][2]-coords["row"][2])<=1
            assert coords["clear"][1]>=coords["field"][1]+coords["field"][3]
        else:
            assert coords["display"]=="flex" and coords["clear"][0]>coords["field"][0]+coords["field"][2]

        before=page.evaluate(READ_STATE)
        expect(field).not_to_be_focused()
        if course=="saa":
            page.keyboard.press("Tab")
        else:
            field.focus()
        expect(field).to_be_focused()
        expect(field).to_be_in_viewport(ratio=.95)
        field.fill("IAM")
        expect(page.locator("#term-iam")).to_be_visible()
        expect(clear).to_be_enabled()
        coords_enabled=page.evaluate(GEOMETRY)
        assert coords_enabled["field"][2:]==coords["field"][2:]
        page.keyboard.press("Tab")
        expect(clear).to_be_focused()
        expect(clear).to_be_in_viewport(ratio=.95)
        page.keyboard.press("Enter")
        expect(field).to_be_focused()
        expect(field).to_have_value("")
        expect(field).to_be_in_viewport(ratio=.95)
        assert page.url==url
        # Real fragment navigation and browser Back retain the original route.
        # Existing tests separately assert exact per-term focus on inline links.
        if course=="saa":
            page.evaluate("location.hash='term-iam'")
            expect(page.locator("#term-iam")).to_be_in_viewport()
            page.go_back()
            expect(page).to_have_url(url)
            expect(field).to_be_visible()
        assert page.evaluate(READ_STATE)==before
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not blocked and not errors,(blocked,errors)
    print(json.dumps({"course":course,"viewport":[width,height],"scale":scale,
                      "theme":theme,**coords},ensure_ascii=False),flush=True)


if __name__=="__main__":
    baseline=os.environ.get("STUDY_GLOSSARY_LAYOUT_LEGACY")=="1"
    with sync_playwright() as p,p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for width,height in ((320,667),(390,780)):
            for scale in (100,200):
                for theme in ("dark","light"):
                    run(browser,"saa",width,height,scale,theme,baseline)
                for course in ("dva","sap","dop"):
                    run(browser,course,width,height,scale,"dark",baseline)
