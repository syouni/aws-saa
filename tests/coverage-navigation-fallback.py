"""The coverage page shows one practice route normally, with accessible fallbacks."""
import importlib.util
import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect,sync_playwright

spec=importlib.util.spec_from_file_location("fixture",Path(__file__).with_name("practice-ui-smoke.py"))
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)

def paths(slug):
    return (("/saa-coverage.html","/practice.html") if slug=="saa" else
            (f"/track-coverage.html?course={slug}",f"/track-practice.html?course={slug}"))

def native_links(page):
    return page.locator(".coverage-route-fallback a[href]")

def normal(browser,slug,w,h,theme):
    blocked,errors=[],[]
    coverage,practice=paths(slug)
    with browser.new_context(viewport={"width":w,"height":h},color_scheme=theme,
                             is_mobile=w<600,has_touch=w<600) as c:
        c.route("**/*",lambda r:base.intercept(r,blocked))
        c.add_init_script(base.GUEST_SDK)
        p=c.new_page();p.on("pageerror",lambda err:errors.append(str(err)))
        p.goto(base.ORIGIN+coverage)
        expect(p.locator("#coverage-query")).to_be_visible()
        nav=p.locator('[data-exam-nav]')
        expect(nav.locator(f'[data-exam="{slug}"]')).to_have_attribute("aria-current","true")
        expect(nav.locator('[data-view="coverage"]')).to_have_attribute("aria-current","page")
        expect(p.locator(".coverage-route-fallback")).to_be_hidden()
        button=nav.locator('[data-view="practice"]')
        assert urlsplit(button.get_attribute("href")).path.lstrip("./")==urlsplit(practice).path.lstrip("/")
        assert button.evaluate("e=>e.href")==base.ORIGIN+practice
        for native in native_links(p).all():
            allowed={"practice":practice,"mock":"/mock.html"}
            suffix="mock" if "/mock.html" in native.evaluate("e=>e.href") else "practice"
            expected=base.ORIGIN+allowed[suffix]
            assert native.evaluate("e=>e.href")==expected
            alt=nav.locator(f'[data-view="{suffix}"]')
            expect(alt).to_be_visible()
            assert alt.evaluate("e=>e.href")==expected
            expect(native).to_be_hidden()
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        query=p.locator("#coverage-query")
        assert query.bounding_box()["height"]>=44
        y=query.bounding_box()["y"]
        button.press("Enter")
        expect(p).to_have_url(base.ORIGIN+practice)
        expect(p.locator("#round-start")).to_be_enabled()
        p.go_back()
        expect(p).to_have_url(base.ORIGIN+coverage)
        expect(query).to_be_visible()
        expect(p.locator(".coverage-route-fallback")).to_be_hidden()
    assert not errors and not blocked,(errors,blocked)
    print(f"{slug} {w}×{h} {theme}: no duplicate tab stop, exact practice and native Back, search y={y:.0f}",flush=True)

def degraded(browser,scenario):
    course="saa" if scenario=="saa-nav" else "dop"
    coverage,practice=paths(course)
    blocked,errors,held=[],[],[]
    with browser.new_context(viewport={"width":320,"height":667},color_scheme="dark") as c:
        def intercept(r):
            u=urlsplit(r.request.url)
            if scenario.endswith('-nav') and u.path=="/exam-nav.js":
                return r.fulfill(status=503,content_type="text/plain",body="local degraded navigation")
            if scenario in ("slow","map") and u.path=="/qa-coverage-dop.json":
                if scenario=="slow":
                    held.append(r)
                    return
                return r.fulfill(status=503,json={"error":"offline mapping fixture"})
            return base.intercept(r,blocked)
        c.route("**/*",intercept)
        c.add_init_script(base.GUEST_SDK)
        p=c.new_page();p.on("pageerror",lambda err:errors.append(str(err)))
        p.goto(base.ORIGIN+coverage,wait_until="domcontentloaded")
        alt=p.locator(".coverage-route-fallback a[href]").first
        expect(alt).to_be_visible()
        assert alt.evaluate("e=>e.href")==base.ORIGIN+practice
        if scenario=="saa-nav":
            expect(p.locator("#coverage-query")).to_be_visible()
            expect(p.locator('[data-exam-nav]')).to_be_hidden()
            mock=p.locator(".coverage-route-fallback a[href]").nth(1)
            expect(mock).to_be_visible()
            assert mock.evaluate("e=>e.href").endswith("/mock.html")
        elif scenario=="dop-nav":
            expect(p.locator("#coverage-query")).to_be_visible()
            expect(p.locator('[data-exam-nav]')).to_be_hidden()
            expect(p.locator("#coverage-official")).to_be_visible()
        elif scenario=="map":
            expect(p.locator("#coverage-status")).to_contain_text("暂未发布或未载入")
            expect(p.locator(".coverage-route-fallback")).to_be_visible()
            expect(p.locator("#coverage-official")).to_be_visible()
            expect(p.locator("#coverage-query")).to_be_hidden()
        elif scenario=="slow":
            # Simulate a learner already on the available link during loading.
            expect(p.locator("#coverage-status")).to_have_text("正在载入考纲…")
            alt.focus()
            expect(alt).to_be_focused()
            for _ in range(100):
                if held:break
                p.wait_for_timeout(15)
            assert len(held)==1
            base.intercept(held.pop(),blocked)
            expect(p.locator("#coverage-query")).to_be_visible()
            expect(alt).to_be_focused()
            expect(alt).to_be_visible()
            p.keyboard.press("Tab")
            expect(p.locator("#coverage-official")).to_be_focused()
            expect(p.locator(".coverage-route-fallback")).to_be_hidden()
            assert not errors and not blocked,(errors,blocked)
            print(f"{scenario}: no lost focus on hydration; removes duplicate only on leaving the focused link",flush=True)
            return
        alt.press("Enter")
        expect(p).to_have_url(base.ORIGIN+practice)
        expect(p.locator("#round-start")).to_be_enabled()
    assert not errors and not blocked,(errors,blocked)
    print(f"{scenario}: native same-course shortcut still works",flush=True)

if __name__=="__main__":
    with sync_playwright() as pw,pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as b:
        for args in (("saa",320,667,"light"),("saa",320,667,"dark"),("dva",390,780,"dark"),
                     ("sap",1280,850,"light"),("dop",320,667,"dark")):
            normal(b,*args)
        for condition in ("saa-nav","dop-nav","map","slow"):
            degraded(b,condition)
