"""SAA resource refresh preserves known upstream layout, not a scroll offset."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect,sync_playwright


spec=importlib.util.spec_from_file_location("fixture",Path(__file__).with_name("study-resources-browser.py"))
fixture=importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
PAGE=fixture.base.ORIGIN+"/saa.html"
KEY="studyLabSaaResourcesOutlineOpen"
MARKS="()=>localStorage.getItem('study-lab:read:v1:saa')"
RECT="""e=>{
    const r=e.getBoundingClientRect(),o=document.querySelector('.reader-outline');
    return {y:r.top,absolute:r.top+scrollY,outline:o.getBoundingClientRect().height,open:o.open};
}"""


def fixture_context(browser,width,height,scale):
    context=browser.new_context(viewport={"width":width,"height":height},
                                is_mobile=width<600,has_touch=width<600)
    context.add_init_script(fixture.base.GUEST_SDK+f"""document.addEventListener('DOMContentLoaded',()=>
        document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
    return context


def shape(page):
    return page.locator("#resources-title").evaluate(RECT)


def settled(page):
    page.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))")


def open_document(page,mode):
    if mode.startswith("cold"):
        page.goto(PAGE+"#resources")
        expect(page.locator(".reader-outline")).not_to_have_attribute("open","")
    else:
        page.goto(PAGE+"#chapters")
        expect(page.locator(".reader-outline")).to_have_attribute("open","")
        if mode=="closed-before":
            page.locator(".reader-outline > summary").press("Enter")
            expect(page.locator(".reader-outline")).not_to_have_attribute("open","")
        page.locator(".reader-reference-nav a[href='#resources']").press("Enter")
    expect(page).to_have_url(PAGE+"#resources")
    expect(page.locator("#resources-title")).to_be_in_viewport()
    settled(page)


def expected_open(page,open_,remember):
    if open_:
        expect(page.locator(".reader-outline")).to_have_attribute("open","")
    else:
        expect(page.locator(".reader-outline")).not_to_have_attribute("open","")
    page.wait_for_function("([key,keep])=>(history.state?.[key]===true)===keep",arg=[KEY,remember])


def reload_case(browser,width,height,scale,mode):
    blocked,errors=[],[]
    with fixture_context(browser,width,height,scale) as ctx:
        ctx.route("**/*",lambda r:fixture.base.intercept(r,blocked))
        page=ctx.new_page()
        page.on("pageerror",lambda error:errors.append(str(error)))
        open_document(page,mode)
        open_=mode not in ("closed-before","closed-after","cold")
        page.evaluate("history.replaceState({...history.state, testExistingState:'kept'},'')")
        if mode in ("closed-after","cold-open"):
            page.locator(".reader-outline > summary").press("Enter")
            page.locator("#resources-title").evaluate("e=>e.scrollIntoView({block:'start',behavior:'instant'})")
        expected_open(page,open_,open_ and width<=768)
        deep=page.locator("#resources a").nth(5)
        if mode=="deeper":
            deep.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
            expect(deep).to_be_in_viewport(ratio=.9)
            expect(page.locator("#resources-title")).not_to_be_in_viewport()
        before=shape(page)
        count=page.evaluate("history.length")
        marks=page.evaluate(MARKS)
        page.reload()
        expect(page).to_have_url(PAGE+"#resources")
        settled(page)
        expected_open(page,open_,open_ and width<=768)
        after=shape(page)
        assert abs(before["absolute"]-after["absolute"])<=2,(mode,before,after)
        assert abs(before["outline"]-after["outline"])<=1,(mode,before,after)
        assert page.evaluate("performance.getEntriesByType('navigation')[0].type")=="reload"
        assert page.evaluate("history.length")==count
        assert page.evaluate("history.state.testExistingState")=="kept"
        assert page.evaluate("history.scrollRestoration")=="auto"
        assert page.evaluate(MARKS)==marks
        if mode=="deeper":
            expect(deep).to_be_in_viewport(ratio=.9)
            expect(page.locator("#resources-title")).not_to_be_in_viewport()
        else:
            expect(page.locator("#resources-title")).to_be_in_viewport()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors and not blocked,(errors,blocked)
    print(f"{width}×{height} {scale}% {mode}: disclosure {after['open']}, "
          f"heading y={before['y']:.0f}→{after['y']:.0f}; native offset and existing entry data",flush=True)


def links_case(browser):
    blocked=[]
    with fixture_context(browser,320,720,100) as ctx:
        ctx.route("**/*",lambda r:fixture.base.intercept(r,blocked))
        page=ctx.new_page()
        open_document(page,"open")
        count=page.evaluate("history.length")
        before=shape(page)
        page.go_back()
        expect(page).to_have_url(PAGE+"#chapters")
        expected_open(page,True,False)
        page.go_forward()
        expect(page).to_have_url(PAGE+"#resources")
        expect(page.locator("#resources-title")).to_be_in_viewport()
        expected_open(page,True,True)
        assert abs(shape(page)["absolute"]-before["absolute"])<=2
        assert page.evaluate("history.length")==count
        page.locator(".reader-reference-nav a[href='#glossary']").press("Enter")
        expect(page).to_have_url(PAGE+"#glossary")
        expect(page.locator("#glossary > h2")).to_be_in_viewport()
        assert page.evaluate("(key)=>history.state?.[key]",KEY) is None
        page.reload()
        expect(page).to_have_url(PAGE+"#glossary")
        expected_open(page,False,False)
        expect(page.locator("#glossary > h2")).to_be_in_viewport()
    assert not blocked,blocked
    print("Native Back/Forward and a separate glossary fragment retain their old rules and state",flush=True)


def delayed(browser,move):
    blocked,held=[],[]
    with fixture_context(browser,320,720,100) as ctx:
        ctx.route("**/*",lambda r:fixture.base.intercept(r,blocked))
        page=ctx.new_page()
        open_document(page,"open")
        expected_open(page,True,True)
        ctx.route("**/saa-term-search.js?*",lambda r:held.append(r))
        page.reload(wait_until="commit")
        for _ in range(70):
            if held: break
            page.wait_for_timeout(15)
        assert len(held)==1
        expected_open(page,True,True)
        if move:
            page.locator(".reader-outline a[href='#cost']").press("Enter")
            expect(page).to_have_url(PAGE+"#cost")
        held.pop().fulfill(path=fixture.base.ROOT/"saa-term-search.js",content_type="text/javascript")
        if move:
            expect(page.locator("#cost > h2")).to_be_in_viewport()
            expect(page).to_have_url(PAGE+"#cost")
        else:
            expect(page.locator("#resources-title")).to_be_in_viewport()
            expect(page).to_have_url(PAGE+"#resources")
        settled(page)
        expected_open(page,True,not move)
    assert not blocked,blocked
    print(f"Deferred vocabulary delivery; explicit new anchor={move}, no late takeover",flush=True)


def unavailable(browser,part):
    blocked,triggered=[],[]
    armed=False
    with fixture_context(browser,320,720,100) as ctx:
        def handle(route):
            path=urlsplit(route.request.url).path
            if armed and path=="/saa.html" and part=="resource":
                triggered.append(part)
                source=(fixture.base.ROOT/"saa.html").read_text()
                assert source.count('id="resources"')==1
                return route.fulfill(body=source.replace('id="resources"','id="fixture-resource-unavailable"'),
                                     content_type="text/html; charset=UTF-8")
            if armed and path=="/study-reader.css" and part=="stylesheet":
                triggered.append(part)
                return route.abort("failed")
            return fixture.base.intercept(route,blocked)
        ctx.route("**/*",handle)
        page=ctx.new_page()
        open_document(page,"open")
        expected_open(page,True,True)
        armed=True
        page.reload()
        expect(page).to_have_url(PAGE+"#resources")
        expect(page.locator(".reader-outline")).not_to_have_attribute("open","")
        assert page.evaluate("history.scrollRestoration")=="auto"
    assert not blocked and triggered==[part],(blocked,triggered)
    print(f"Missing {part}: legacy collapsed state, native restoration not overridden",flush=True)


if __name__=="__main__":
    with sync_playwright() as p,p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as b:
        for mode in ("open","closed-before","closed-after","cold","cold-open","deeper"):
            reload_case(b,320,720,100,mode)
        reload_case(b,390,720,200,"open")
        reload_case(b,1024,850,100,"open")
        links_case(b)
        for moves in (False,True):
            delayed(b,moves)
        for part in ("resource","stylesheet"):
            unavailable(b,part)
