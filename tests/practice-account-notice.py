"""An unavailable account check is not the same as a confirmed guest session."""
import importlib.util
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("fixture", Path(__file__).with_name("practice-ui-smoke.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
SDK_PATH = "/npm/@supabase/supabase-js@2.120.0/dist/umd/supabase.js"


def track_path(course):
    return "/practice.html?set=chapter-network&from=network" if course == "saa" else (
        "/track-practice.html?course=dva&set=development&from=dva-lesson-1")


def grade(page, key, wrong=False):
    prompt = page.locator("#question-title")
    choices = page.locator("#choices input")
    right = key[prompt.text_content()]
    selected = ([*right[:-1], next(i for i in range(choices.count()) if i not in right)]
                if wrong else right)
    for i in selected:
        choices.nth(i).check()
    page.locator("#next").click()
    expect(page.locator("#qa-answer-status")).to_have_text("答错了。" if wrong else "答对了。")
    page.locator("#next").click()


def run(browser, course, width, theme, mode):
    blocked, errors, sdk_failures = [], [], []
    with browser.new_context(viewport={"width": width, "height": 840}, color_scheme=theme,
                             has_touch=width < 600) as ctx:
        def intercept(route):
            u = urlsplit(route.request.url)
            if u.hostname == "cdn.jsdelivr.net" and u.path == SDK_PATH:
                assert mode == "failed", mode
                sdk_failures.append(u.path)
                return route.abort("failed")
            return fixture.intercept(route, blocked)

        ctx.route("**/*", intercept)
        if mode != "failed":
            ctx.add_init_script(fixture.GUEST_SDK if mode == "guest" else fixture.SIGNED_IN_SDK)
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        path = track_path(course)
        page.goto(fixture.ORIGIN + path)
        start = page.locator("#round-start")
        notice = page.locator("#practice-account-notice")
        expect(start).to_be_enabled()
        if mode == "signed-in":
            page.wait_for_function("fixtureHistoryReads.length === 1")
            page.evaluate("fixtureHistoryReads.shift()({data: []})")
            expect(page.locator("#round-history-status")).to_have_text("成绩随账号同步。")
            expect(page.locator("#sync-status")).to_have_text("已同步，可在另一台设备登录查看。")
            expect(notice).to_be_hidden()
            expect(page.locator("#account-page-link")).to_have_text("管理账号")
            assert page.evaluate("fixtureWrites") == 0
        elif mode == "guest":
            expect(notice).to_be_hidden()
            expect(page.locator("#sync-status")).to_have_text("游客模式 · 仅本机保存")
            expect(page.locator("#account-page-link")).to_have_text("登录 / 注册")
        else:
            expect(page.locator("#account-panel")).to_be_hidden()
            assert len(sdk_failures) == 1
            expect(notice).to_be_in_viewport(ratio=1)
            expect(notice.get_by_role("status")).to_have_text("登录状态未确认。练习只保存在当前浏览器，不会自动同步。")
            check = notice.get_by_role("link", name="检查账号")
            assert check.bounding_box()["height"] >= 44
            href = urlsplit(check.get_attribute("href"))
            assert href.path == "/account.html" and parse_qs(href.query)["return"] == [path]
            assert not href.fragment
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

            count = int(re.fullmatch(r"开始 (\d+) 题", start.inner_text())[1])
            key = fixture.fallback_answers(course)
            start.click()
            for i in range(count):
                grade(page, key, wrong=(i == 0))
            score = page.locator("#round-score-value").inner_text()
            row = page.locator("#round-history-list > li > details").first
            expect(row.locator(":scope > summary strong")).to_have_text(score)
            expect(notice).to_be_visible()
            page.locator("#round-again").click()
            draft = page.locator("#question-title").inner_text()
            page.locator("#choices input").first.check()
            if width < 600:
                check.tap()
            else:
                check.press("Enter")
            expect(page).to_have_url(re.compile(r"/account\.html\?return="))
            back = page.get_by_role("link", name="返回刚才的练习")
            expect(back).to_have_attribute("href", fixture.ORIGIN + path)
            back.click()
            expect(page).to_have_url(fixture.ORIGIN + path)
            expect(page.locator("#question-title")).to_have_text(draft)
            expect(page.locator("#choices input").first).to_be_checked()
            expect(page.locator("#round-progress")).to_have_js_property("value", 0)
            expect(row.locator(":scope > summary strong")).to_have_text(score)
            expect(notice).to_be_visible()
        assert not blocked and not errors, (blocked, errors)
    print(f"{course} {width}px {theme}, {mode}: correct visibility/state; available practice and no remote writes", flush=True)


if __name__ == "__main__":
    with sync_playwright() as p, p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for course, width, theme in (("saa", 390, "dark"), ("dva", 1280, "light")):
            for mode in ("guest", "signed-in", "failed"):
                run(browser, course, width, theme, mode)
