"""Late resource cards should not discard the reader's current official-guide link."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect,sync_playwright


spec=importlib.util.spec_from_file_location("fixture",Path(__file__).with_name("study-resources-browser.py"))
fixture=importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
TRACKS=(("dva","section-dva-lesson-2"),("sap","section-hybrid"),("dop","section-sdlc"))
RECT="e=>e.getBoundingClientRect().top"
MARKS="()=>Object.fromEntries(Object.entries(localStorage).filter(([key])=>key.startsWith('study-lab:read:v1:')))"


def setup(ctx,blocked,held,scale):
    ui=fixture.ui
    def intercept(route):
        u=urlsplit(route.request.url)
        if u.hostname=="cdn.jsdelivr.net" and u.path in ui.cdn_assets:
            name,mime=ui.cdn_assets[u.path]
            return route.fulfill(path=ui.assets/name,content_type=mime)
        if u.netloc=="127.0.0.1:8089" and u.path=="/study-resources.json":
            held.append(route)
            return
        return fixture.base.intercept(route,blocked)
    ctx.route("**/*",intercept)
    ctx.add_init_script(fixture.base.GUEST_SDK+f"""document.addEventListener('DOMContentLoaded',()=>
        document.documentElement.style.setProperty('font-size','{scale}%','important'));""")


def settle(page):
    page.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))")


def begin(page,slug,entry):
    origin=fixture.base.ORIGIN
    route=origin+fixture.reader(slug)
    if entry=="cold":
        page.goto(route+"#resources")
        # The URL is a cold reference rather than a chapter navigation. As an
        # assistive technology can, focus the already-visible incoming link.
        page.locator("#track-resource-fallback").focus()
    elif entry=="practice":
        page.goto(origin+fixture.practice(slug))
        page.locator("#practice-course-resources").press("Enter")
        for _ in range(85):
            if page.locator("#track-resource-fallback").evaluate("e=>document.activeElement===e"):
                break
            page.keyboard.press("Tab")
    else:
        page.goto(route+"#chapters")
        page.locator(".reader-reference-nav").get_by_role("link",name="中文资料",exact=True).press("Enter")
        page.keyboard.press("Tab")
    expect(page).to_have_url(route+"#resources")
    fallback=page.locator("#track-resource-fallback")
    expect(fallback).to_be_focused()
    expect(fallback).to_be_in_viewport(ratio=.95)
    return route,fallback


def success(browser,slug,width,scale,scheme,entry):
    blocked,held,errors=[],[],[]
    with browser.new_context(viewport={"width":width,"height":720 if width<600 else 850},
                             color_scheme=scheme,is_mobile=width<600,has_touch=width<600) as ctx:
        setup(ctx,blocked,held,scale)
        page=ctx.new_page()
        page.on("pageerror",lambda e:errors.append(str(e)))
        route,fallback=begin(page,slug,entry)
        href=fallback.get_attribute("href")
        y=fallback.evaluate(RECT)
        marks=page.evaluate(MARKS)
        assert len(held)==1,len(held)
        fixture.base.intercept(held[0],blocked)
        official=page.locator(f'#resources .beginner-resource-list a[href="{href}"]')
        expect(official).to_be_focused()
        expect(official).to_be_in_viewport(ratio=.95)
        settle(page)
        assert abs(official.evaluate(RECT)-y)<=2,(slug,entry,y,official.evaluate(RECT))
        expect(official).to_have_attribute("target","_blank")
        expect(official).to_have_attribute("rel","noopener noreferrer")
        expect(page).to_have_url(route+"#resources")
        page.keyboard.press("Tab")
        expect(page.locator("#resources .beginner-resource-list a").nth(1)).to_be_focused()
        assert page.evaluate(MARKS)==marks
        if entry!="cold":
            page.go_back()
            previous=route+"#chapters" if entry=="reader" else fixture.base.ORIGIN+fixture.practice(slug)
            expect(page).to_have_url(previous)
    assert not blocked and not errors,(blocked,errors)
    print(f"{slug} {width}px {scale}% ({entry}): exact official href and y={y:.1f}→same; native Tab and Back remain",flush=True)


def guarded(browser,kind):
    blocked,held,errors=[],[],[]
    slug,chapter=TRACKS[0]
    with browser.new_context(viewport={"width":320,"height":720},has_touch=True,is_mobile=True) as ctx:
        setup(ctx,blocked,held,100)
        page=ctx.new_page()
        page.on("pageerror",lambda e:errors.append(str(e)))
        route,old=begin(page,slug,"reader")
        href=old.get_attribute("href")
        original_marks=page.evaluate(MARKS)
        observed=old
        manifest=list(fixture.resources[slug])
        if kind=="changed-anchor":
            outline=page.locator(".reader-outline")
            if not outline.evaluate("e=>e.open"):
                outline.locator(":scope > summary").press("Enter")
            outline.locator(f'a[href="#{chapter}"]').press("Enter")
            observed=page.locator("#"+chapter+" > h2")
            expect(observed).to_be_focused()
            expect(page).to_have_url(route+"#"+chapter)
        elif kind=="different-control":
            observed=page.get_by_role("searchbox",name="搜索术语")
            page.keyboard.press("Tab")
            expect(observed).to_be_focused()
        elif kind=="scrolled-away":
            page.mouse.move(160,300)
            page.mouse.wheel(0,-1200)
            expect(old).not_to_be_in_viewport()
            expect(old).to_be_focused()
            expect(page).to_have_url(route+"#resources")
        elif kind=="no-link-match":
            manifest=[m for m in manifest if m["url"]!=href]
            observed=page.locator("#track-resources-title")
        y=observed.evaluate(RECT) if kind!="scrolled-away" else page.evaluate("scrollY")
        if kind=="network-failure":
            held[0].fulfill(status=503,json={"delayed":"fixture failure"})
            expect(old).to_be_focused()
            expect(old).to_be_in_viewport(ratio=.95)
        else:
            held[0].fulfill(json={slug:manifest})
            expect(page.locator('#resources .beginner-resource-list > li')).to_have_count(len(manifest))
        settle(page)
        same=page.locator(f'#resources .beginner-resource-list a[href="{href}"]')
        if kind in ("changed-anchor","different-control"):
            expect(observed).to_be_focused()
        if kind=="scrolled-away":
            expect(same).not_to_be_focused()
            assert abs(page.evaluate("scrollY")-y)<=2
        elif kind=="no-link-match":
            expect(same).to_have_count(0)
            assert page.evaluate("document.activeElement===document.body")
            assert abs(observed.evaluate(RECT)-y)<=2,(y,observed.evaluate(RECT))
        else:
            assert abs(observed.evaluate(RECT)-y)<=2,(kind,y,observed.evaluate(RECT))
        assert page.evaluate(MARKS)==original_marks
    assert not blocked and not errors,(blocked,errors)
    print(f"{kind}: no stolen focus, position change, or read-state mutation",flush=True)


if __name__=="__main__":
    with sync_playwright() as p,p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as b:
        for slug,_ in TRACKS:
            success(b,slug,320,100,"light","reader")
            success(b,slug,390,200,"dark","reader")
            success(b,slug,1024,100,"light","practice")
        success(b,"dva",320,100,"light","cold")
        for kind in ("changed-anchor","different-control","scrolled-away","no-link-match","network-failure"):
            guarded(b,kind)
