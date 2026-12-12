"""Visible current-view marker when browser forced colors removes CSS shadows."""
import importlib.util
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("reader", Path(__file__).with_name("study-site-ui.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
base = reader.base


def setup(ctx, blocked):
    def intercept(route):
        u = urlsplit(route.request.url)
        if u.hostname == "cdn.jsdelivr.net" and u.path in reader.cdn_assets:
            name, kind = reader.cdn_assets[u.path]
            return route.fulfill(path=reader.assets / name, content_type=kind)
        return base.intercept(route, blocked)

    ctx.route("**/*", intercept)
    ctx.add_init_script(base.GUEST_SDK)


def assert_nav(page, course, view, forced):
    nav = page.locator("[data-exam-nav]")
    expect(nav.locator(f'[data-exam="{course}"]')).to_have_attribute("aria-current", "true")
    current = nav.locator(f'[data-view="{view}"]')
    expect(current).to_have_attribute("aria-current", "page")
    assert nav.locator(".exam-nav__tabs > a[aria-current]").count() == 1
    assert current.evaluate("""(el,wanted) => getComputedStyle(el).textDecorationLine===wanted""",
                            "underline" if forced else "none")
    assert nav.locator(".exam-nav__tabs > a:not([aria-current])").evaluate_all(
        "nodes=>nodes.every(el=>getComputedStyle(el).textDecorationLine==='none')")
    if not forced:
        assert current.evaluate("el=>getComputedStyle(el).boxShadow!=='none'")
    # Look at navigation boxes, not a claim that all page content or native
    # browser zoom has been audited. This test explicitly doubles root text.
    assert nav.evaluate("""el=>el.scrollWidth<=el.clientWidth&&
       Array.from(el.querySelectorAll('a,strong')).every(node=>{
          const box=node.getBoundingClientRect();
          return box.left>=0 && box.right<=innerWidth + .5;
       })""")
    return nav


def switch_covered_courses(browser, width, scheme, scale):
    blocked, errors = [], []
    with browser.new_context(viewport={"width": width, "height": 820},
                             color_scheme=scheme, forced_colors="active") as ctx:
        setup(ctx, blocked)
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base.ORIGIN + "/saa-coverage.html")

        for previous, course in ((None, "saa"), ("saa", "dva"), ("dva", "sap"), ("sap", "dop")):
            if previous:
                link = page.locator(f'[data-exam="{course}"]')
                link.focus()
                expect(link).to_be_focused()
                link.press("Enter")
                expect(page).to_have_url(base.ORIGIN + "/track-coverage.html?course=" + course)
            page.evaluate("scale=>document.documentElement.style.fontSize=scale", scale)
            assert page.evaluate("matchMedia('(forced-colors: active)').matches")
            assert page.evaluate("getComputedStyle(document.documentElement).fontSize") == (
                "32px" if scale == "200%" else "16px")
            nav = assert_nav(page, course, "coverage", forced=True)
            exam_links = nav.locator(".exam-nav__exam[href]")
            first = exam_links.first
            first.focus()
            page.keyboard.press("Tab")
            expect(exam_links.nth(1)).to_be_focused()
            assert exam_links.nth(1).evaluate("a=>getComputedStyle(a).outlineStyle==='solid'")
    assert not blocked and not errors, (blocked, errors)
    print(f"{width}px {scheme} forced-colors, {scale} CSS root text: four courses switch by keyboard and mark the active view", flush=True)


def view_scope(browser):
    blocked, errors = [], []
    for forced in ("active", "none"):
        with browser.new_context(viewport={"width": 320, "height": 780}, forced_colors=forced) as ctx:
            setup(ctx, blocked)
            page = ctx.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base.ORIGIN + "/track.html?course=dva#glossary")
            assert_nav(page, "dva", "glossary", forced == "active")
            page.locator('[data-view="practice"]').press("Enter")
            expect(page).to_have_url(base.ORIGIN + "/track-practice.html?course=dva")
            assert_nav(page, "dva", "practice", forced == "active")
            page.goto(base.ORIGIN + "/mock.html")
            mock = page.locator('[data-view="mock"]')
            expect(mock).to_have_attribute("aria-current", "page")
            # The regular mock page is unchanged and not in this style scope.
            assert mock.evaluate("el=>getComputedStyle(el).textDecorationLine==='none'")
    assert not blocked and not errors, (blocked, errors)
    print("Tutorial Glossary and Practice follow the same marker; ordinary colors and mock styling unchanged", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        switch_covered_courses(browser, 320, "light", "100%")
        switch_covered_courses(browser, 320, "dark", "200%")
        switch_covered_courses(browser, 1280, "light", "200%")
        view_scope(browser)
