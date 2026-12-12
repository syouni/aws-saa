"""Offline deep-link switching: exact course scope, equivalent view and keyboard arrival."""
import importlib.util
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("course_reader", Path(__file__).with_name("study-chapter-loop.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
base = reader.base


def run(browser, width, height, scale, theme):
    blocked, errors = [], []
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme,
                             is_mobile=width < 600, has_touch=width < 600) as ctx:
        reader.hook(ctx, blocked)
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
          document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        origin = base.ORIGIN

        def assert_current(slug, view):
            active = page.locator('[data-exam][aria-current="true"]')
            expect(active).to_have_count(1)
            expect(active).to_have_attribute("data-exam", slug)
            section = page.locator('[data-view][aria-current="page"]')
            expect(section).to_have_count(1)
            expect(section).to_have_attribute("data-view", view)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        def switch_course(old, new, view, path):
            assert_current(old, view)
            switch = page.locator(f'[data-exam="{new}"]')
            expect(switch).to_have_attribute("href", "." + path)
            switch.press("Enter")
            expect(page).to_have_url(origin + path)
            assert_current(new, view)

        def first_tab_lands_within_reference(control):
            expect(control).to_be_in_viewport()
            before = page.evaluate("scrollY")
            page.keyboard.press("Tab")
            expect(control).to_be_focused()
            assert abs(page.evaluate("scrollY") - before) <= 2

        # A glossary term is course-specific; preserve glossary mode, not an
        # unrelated term identifier. The native keyboard route still enters search.
        page.goto(origin + "/saa.html#term-dns")
        expect(page.locator("#term-dns")).to_be_in_viewport()
        switch_course("saa", "dva", "glossary", "/track.html?course=dva#glossary")
        expect(page.locator("#glossary")).to_contain_text("DVA-C03")
        first_tab_lands_within_reference(page.get_by_role("searchbox", name="搜索术语"))
        page.go_back()
        expect(page).to_have_url(origin + "/saa.html#term-dns")
        assert_current("saa", "glossary")

        page.goto(origin + "/track.html?course=sap#resources")
        expect(page.locator("#track-resources-title")).to_have_text("SAP-C03 中文资料")
        switch_course("sap", "dop", "resources", "/track.html?course=dop#resources")
        expect(page.locator("#track-resources-title")).to_have_text("DOP-C02 中文资料")
        official = page.locator("#resources").get_by_role("link", name="DOP-C02 官方考试指南")
        first_tab_lands_within_reference(official)
        page.go_back()
        expect(page).to_have_url(origin + "/track.html?course=sap#resources")
        assert_current("sap", "resources")

        # Seed DVA's normal scope through its actual controls; no round starts
        # or attempts are written, and no SAA chapter restriction should leak.
        page.goto(origin + "/track-practice.html?course=dva")
        start = page.locator("#round-start")
        scope = page.locator("#practice-scope")
        picker = page.locator("#catalog-type")
        expect(start).to_be_enabled()
        if not scope.evaluate("e=>e.open"):
            scope.locator("summary").press("Enter")
        picker.select_option("security")
        page.locator("#filter").select_option("unanswered")
        exact = "/practice.html?set=chapter-network&from=network"
        page.goto(origin + exact)
        expect(start).to_have_text("开始 3 题")
        expect(picker).to_have_value("chapter-network")
        switch_course("saa", "dva", "practice", "/track-practice.html?course=dva")
        expect(page.locator("#practice-course-code")).to_have_text("DVA-C03")
        expect(start).to_have_text("开始 7 题")
        expect(picker).to_have_value("security")
        expect(page.locator("#filter")).to_have_value("unanswered")
        expect(page.locator("#practice-filter-summary")).to_have_text("安全性 · 未做")
        expect(page.locator("#saa-eligible-count")).to_have_text("备用题中符合条件 7 题")
        expect(page.locator("#chapter-back")).to_have_attribute("href", "./track.html?course=dva#chapters")
        page.go_back()
        expect(page).to_have_url(origin + exact)
        assert_current("saa", "practice")
        expect(picker).to_have_value("chapter-network")
        expect(page.locator("#practice-filter-summary")).to_have_text("章节相关题：网络")
        expect(page.locator("#saa-eligible-count")).to_have_text("备用题中符合条件 3 题")
        expect(page.locator("#round-question")).to_be_hidden()
        assert not page.evaluate("Object.keys(localStorage).some(k=>k.includes(':active:'))")

        # A task key from one blueprint is not equivalent to the same numeric
        # key in another. Keep coverage mode; Back still returns to the exact task.
        dop_task = "/track-coverage.html?course=dop#guide-6-2"
        page.goto(origin + dop_task)
        expect(page.locator("#guide-6-2")).to_be_focused()
        switch_course("dop", "sap", "coverage", "/track-coverage.html?course=sap")
        expect(page.locator("#coverage-exam")).to_contain_text("SAP-C03")
        expect(page.locator("#coverage-domains .task").first).to_be_visible()
        page.go_back()
        expect(page).to_have_url(origin + dop_task)
        assert_current("dop", "coverage")
        expect(page.locator("#coverage-exam")).to_contain_text("DOP-C02")

    assert not errors and not [req for req in blocked if req[0] != "GET"], (errors, blocked)
    print(f"{width}×{height}, {scale}% {theme}: four course modes, keyboard reference arrival and exact original scope", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            for profile in ((320, 667, 100, "dark"), (390, 780, 200, "light"), (1024, 768, 100, "light")):
                run(browser, *profile)
