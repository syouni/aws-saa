"""Offline end-to-end navigation across the shared Study Lab layout.

Run with BROWSER_EXECUTABLE and STUDY_READER_FIXTURES (vue.js / arco.js / arco.css,
the pinned versions referenced by track.html). No outbound browser requests.
"""
import importlib.util
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("smoke", Path(__file__).with_name("practice-ui-smoke.py"))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
assets = Path(os.environ["STUDY_READER_FIXTURES"])
cdn_assets = {
    "/npm/vue@3.5.31/dist/vue.global.prod.js": ("vue.js", "text/javascript"),
    "/npm/@arco-design/web-vue@2.56.1/dist/arco-vue.min.js": ("arco.js", "text/javascript"),
    "/npm/@arco-design/web-vue@2.56.1/dist/arco.min.css": ("arco.css", "text/css"),
}


def run(browser, width, mode):
    ignored, errors = [], []
    with browser.new_context(viewport={"width": width, "height": 900}, color_scheme=mode) as ctx:
        def intercept(route):
            url = urlsplit(route.request.url)
            if url.hostname == "cdn.jsdelivr.net" and url.path in cdn_assets:
                name, content_type = cdn_assets[url.path]
                return route.fulfill(path=assets / name, content_type=content_type)
            if url.netloc == "127.0.0.1:8089" and url.path == "/":
                return route.fulfill(path=base.ROOT / "index.html", content_type="text/html")
            return base.intercept(route, ignored)

        ctx.route("**/*", intercept)
        ctx.add_init_script(base.GUEST_SDK)
        page=ctx.new_page()
        page.set_default_timeout(8000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        site=base.ORIGIN

        def shell():
            expect(page.locator(".study-top .study-brand")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url
            ink = page.locator("body").evaluate("e => getComputedStyle(e).getPropertyValue('--sd-ink').trim()")
            assert ink == ('#f6f0e8' if mode=='dark' else '#242321'), (page.url, ink)
            nav = page.locator('[data-exam-nav]:not([hidden])')
            if nav.count():
                route_accent = nav.evaluate("e => getComputedStyle(e).getPropertyValue('--jump-blue').trim()")
                assert route_accent == ('#ffbe95' if mode=='dark' else '#9c4723'), (page.url, route_accent)


        for slug, code, chapter_count in (('saa','SAA-C03',9),('dva','DVA-C03',8),('sap','SAP-C03',9),('dop','DOP-C02',8)):
            page.goto(site+'/')
            expect(page.locator('#tracks')).to_be_visible()
            shell()
            page.get_by_role("link", name=f"阅读 {code} 教程").click()
            shell()
            outline=page.locator('.reader-outline')
            expect(outline).to_be_visible()
            if width < 769:
                page.get_by_role('link',name='查看章节').click()
            expect(outline.get_by_role('link').last).to_be_visible()
            assert outline.get_by_role('link').count()==chapter_count+(slug=='saa')
            chapter=outline.get_by_role('link').nth(1 if slug=='saa' else 0)
            anchor=chapter.get_attribute('href')
            chapter.click()
            expect(page).to_have_url(re.compile(re.escape(anchor)+'$'))
            expect(page.locator(anchor)).to_be_visible()
            expect(page.locator(f'.reader-outline a[href="{anchor}"]')).to_have_attribute('aria-current','location')
            page.wait_for_function(
                "slug => JSON.parse(localStorage.getItem('study-lab-last-chapter-v1'))?.course === slug", arg=slug)
            page.goto(site+'/')
            expect(page.get_by_role('link', name='继续学习')).to_be_visible()
            page.get_by_role('link', name='继续学习').click()
            expect(page).to_have_url(re.compile(re.escape(anchor)+'$'))
            expect(page.locator(anchor)).to_be_visible()
            expect(page.locator(f'.reader-outline a[href="{anchor}"]')).to_have_attribute('aria-current','location')
            nav=page.locator('[data-exam-nav]')
            nav.locator('[data-view="practice"]').click()
            expect(page.locator('#round-start')).to_be_enabled()
            shell()
            expect(page.locator('[data-view="practice"]')).to_have_attribute('aria-current','page')
            expect(page.locator('[data-exam="'+slug+'"]')).to_have_attribute('aria-current','true')
            page.locator('#round-start').click()
            expect(page.locator('#counter')).to_contain_text('第 1 / 20 题')
            expect(page.locator('#question-title')).to_be_focused()
            shell()
            nav.locator('[data-view="coverage"]').click()
            expect(page.locator('#coverage-domains')).not_to_be_empty()
            expect(page.locator('[data-view="coverage"]')).to_have_attribute('aria-current','page')
            shell()

        # Old direct links and in-view course switching still reach their own equivalent page.
        page.goto(site+'/#network')
        expect(page).to_have_url(re.compile(r'/saa\.html#network$'))
        page.goto(site+'/track.html?course=dva&view=practice')
        expect(page).to_have_url(re.compile(r'/track-practice\.html\?course=dva$'))
        page.locator('[data-exam="dop"]').click()
        expect(page).to_have_url(re.compile(r'/track-practice\.html\?course=dop$'))
        page.goto(site+'/track-coverage.html?course=sap')
        page.locator('[data-exam="dva"]').click()
        expect(page).to_have_url(re.compile(r'/track-coverage\.html\?course=dva$'))
        page.goto(site+'/tailwind.html')
        shell()
    assert not errors, errors
    assert not [request for request in ignored if request[0] != 'GET'], ignored
    print(f"Study shell, home → lesson → practice → coverage, four tracks and legacy links ({width}px {mode})")


if __name__=='__main__':
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE")) as browser:
            for width, mode in ((390,'dark'),(1280,'light')):
                run(browser,width,mode)
