"""Offline SAA loading-state proof: hold catalog and auth independently."""
import importlib.util
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location(
    "practice_smoke", Path(__file__).with_name("practice-ui-smoke.py")
)
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
GATED_GUEST_SDK = fixtures.GUEST_SDK.replace(
    'setTimeout(() => callback("INITIAL_SESSION", null), 0);',
    'window.finishFixtureAuth = () => callback("INITIAL_SESSION", null);',
)


def run(browser, width, theme):
    blocked, errors, held = [], [], []
    with browser.new_context(
        viewport={"width": width, "height": 820}, color_scheme=theme,
        service_workers="block",
    ) as context:
        def intercept(route):
            url = urlsplit(route.request.url)
            if (
                url.hostname and url.hostname.endswith(".supabase.co")
                and url.path in fixtures.CATALOG_PATHS and route.request.method == "GET"
            ):
                held.append(route)
                return
            return fixtures.intercept(route, blocked)

        context.route("**/*", intercept)
        context.add_init_script(GATED_GUEST_SDK)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(fixtures.ORIGIN + "/practice.html", wait_until="domcontentloaded")
        start = page.locator("#round-start")
        status = page.locator("#round-range")
        filter_select = page.locator("#filter")

        def check_preparing():
            expect(status).to_have_text("正在读取题库和练习进度…")
            expect(start).to_have_text("准备中…")
            expect(start).to_be_disabled()
            expect(filter_select).to_be_disabled()

        check_preparing()
        for _ in range(20):
            if held:
                break
            page.wait_for_timeout(40)
        assert len(held) == 1, "Expected isolated held catalog read"
        fixtures.intercept(held.pop(), blocked)
        page.wait_for_function("typeof window.finishFixtureAuth === 'function'")
        check_preparing()

        page.evaluate("finishFixtureAuth()")
        expect(start).to_be_enabled()
        expect(start).to_have_text("开始 20 题")
        expect(status).to_contain_text("每轮随机抽 20 题")
        expect(filter_select).to_be_enabled()
        page.locator('#practice-scope > summary').click()
        filter_select.select_option("wrong")
        expect(status).to_contain_text("当前筛选没有题目")
        expect(start).to_have_text("开始练习")
        expect(start).to_be_disabled()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not blocked and not errors, (blocked, errors)
    print(f"SAA loading: held catalog, held auth, ready and true empty ({width}px {theme}, offline)")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE")) as browser:
            run(browser, 360, "dark")
            run(browser, 1280, "light")
