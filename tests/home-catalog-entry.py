"""Test catalog anchors and the route back from a selected course in offline Chromium."""
import importlib.util
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("study_ui", Path(__file__).with_name("study-site-ui.py"))
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)
base = ui.base


def run(browser, width, height, theme):
    touch = width < 600
    ignored, errors = [], []
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme,
                             is_mobile=touch, has_touch=touch) as ctx:
        def intercept(route):
            url = urlsplit(route.request.url)
            if url.hostname == "cdn.jsdelivr.net" and url.path in ui.cdn_assets:
                name, mime = ui.cdn_assets[url.path]
                return route.fulfill(path=ui.assets / name, content_type=mime)
            if url.netloc == "127.0.0.1:8089" and url.path == "/":
                return route.fulfill(path=base.ROOT / "index.html", content_type="text/html")
            return base.intercept(route, ignored)

        ctx.route("**/*", intercept)
        ctx.add_init_script(base.GUEST_SDK)
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        origin = base.ORIGIN
        catalog = page.get_by_role("region", name="课程目录", exact=True)
        first = page.get_by_role("link", name="阅读 SAA-C03 教程")
        developer = page.get_by_role("link", name="阅读 DVA-C03 教程")

        def activate(link):
            if touch:
                link.tap()
            else:
                link.focus()
                expect(link).to_be_focused()
                link.press("Enter")

        def at_catalog():
            expect(page).to_have_url(origin + "/#tracks")
            expect(catalog.get_by_role("heading", name="课程目录", exact=True)).to_be_in_viewport(ratio=.95)
            for action in (first, developer):
                expect(action).to_be_in_viewport(ratio=.95)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url

        # The beginner path remains a visible, separately labelled navigation
        # landmark in the same document, not the first stop inside the catalog.
        page.goto(origin + "/")
        beginner = page.get_by_role("navigation", name="第一次学 AWS？从这三步开始", exact=True)
        expect(beginner).to_be_visible()
        expect(beginner.get_by_role("link")).to_have_count(3)
        for name, href in (
            ("跟着一条网页请求走", "./saa.html#network"),
            ("查不认识的词", "./saa.html#glossary"),
            ("练网络题", "./practice.html?set=chapter-network&from=network"),
        ):
            expect(beginner.get_by_role("link", name=name)).to_have_attribute("href", href)

        page.keyboard.press("Tab")
        expect(page.get_by_role("link", name="跳到学习路线")).to_be_focused()
        page.keyboard.press("Enter")
        at_catalog()
        expect(catalog).to_be_focused()
        assert catalog.get_by_role("heading", name="课程目录", exact=True).evaluate(
            "(el) => getComputedStyle(el).outlineStyle === 'solid'"
        )
        page.keyboard.press("Tab")
        expect(first).to_be_focused()

        page.goto(origin + "/")
        activate(page.get_by_role("link", name="学习路线", exact=True))
        at_catalog()
        activate(developer)
        expect(page).to_have_url(origin + "/track.html?course=dva")
        expect(page.locator('[data-exam="dva"]')).to_have_attribute("aria-current", "true")
        activate(page.locator('[data-exam="dop"]'))
        expect(page).to_have_url(origin + "/track.html?course=dop")
        expect(page.locator('[data-exam="dop"]')).to_have_attribute("aria-current", "true")
        activate(page.locator(".reader-path").get_by_role("link", name="学习路线"))
        at_catalog()
        page.go_back()
        expect(page).to_have_url(origin + "/track.html?course=dop")

        # External/native direct fragments and old learning links still work.
        page.goto(origin + "/#tracks")
        at_catalog()
        activate(beginner.get_by_role("link", name="跟着一条网页请求走"))
        expect(page).to_have_url(origin + "/saa.html#network")
        expect(page.locator("#network")).to_be_visible()

    assert not errors, errors
    assert not [req for req in ignored if req[0] != "GET"], ignored
    print(f"Catalog anchor/skip, course button visibility, DVA → DOP → catalog and beginner link ({width}×{height}, {theme})", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            for viewport in ((320, 667, "light"), (390, 780, "dark"), (1280, 850, "light")):
                run(browser, *viewport)
