"""A definitive practice.js download failure replaces, rather than freezes, readiness copy."""
import importlib.util
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("site_ui", Path(__file__).with_name("study-site-ui.py"))
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)
base = ui.base
CODE = {"saa": "SAA-C03", "dva": "DVA-C03", "sap": "SAP-C03", "dop": "DOP-C02"}
FAILED = "练习组件没载入。请刷新重试，也可先点上方「教程」。"


def run(browser, track, width, theme, delay=False, abort=False, other=False):
    error_events, blocked, held, requests = [], [], [], []
    phone = width <= 390
    origin = base.ORIGIN
    practice = "/practice.html" if track == "saa" else "/track-practice.html?course=" + track
    tutorial = "/saa.html#chapters" if track == "saa" else "/track.html?course=" + track + "#chapters"
    with browser.new_context(viewport={"width": width, "height": 780 if phone else 900},
                             color_scheme=theme, is_mobile=phone, has_touch=phone) as context:
        def route(request_route):
            u = urlsplit(request_route.request.url)
            requests.append((request_route.request.method, u.path))
            if u.netloc == "127.0.0.1:8089" and u.path == "/":
                return request_route.fulfill(path=base.ROOT / "index.html", content_type="text/html")
            if u.hostname == "cdn.jsdelivr.net" and u.path in ui.cdn_assets:
                file, mime = ui.cdn_assets[u.path]
                return request_route.fulfill(path=ui.assets / file, content_type=mime)
            if other and u.netloc == "127.0.0.1:8089" and u.path == "/qa-glossary.js":
                return request_route.fulfill(status=503, body="optional glossary script fixture failure")
            if not other and u.netloc == "127.0.0.1:8089" and u.path == "/practice.js" and (
                sum(path == "/practice.js" for _, path in requests) == 1
            ):
                if delay:
                    held.append(request_route)
                    return
                if abort:
                    return request_route.abort()
                return request_route.fulfill(status=503, body="controlled fixture failure")
            return base.intercept(request_route, blocked)

        context.route("**/*", route)
        context.add_init_script(base.GUEST_SDK)
        page = context.new_page()
        page.on("pageerror", lambda error: error_events.append(str(error)))
        page.goto(origin + "/")
        entry = page.get_by_role("link", name="打开 " + CODE[track] + " 题库")
        if phone:
            entry.tap(no_wait_after=True)
        else:
            entry.focus()
            page.keyboard.press("Enter")
        page.wait_for_url(origin + practice, wait_until="commit")
        main_status = page.locator("#round-range")
        start = page.locator("#round-start")
        if other:
            expect(start).to_be_enabled()
            expect(start).to_have_text("开始 20 题")
            expect(main_status).not_to_have_text(FAILED)
            assert any(p == "/qa-glossary.js" for _, p in requests)
        elif delay:
            expect(main_status).to_have_text("正在读取题库和练习进度…")
            expect(start).to_have_text("准备中…")
            expect(start).to_be_disabled()
            for _ in range(20):
                if held:
                    break
                page.wait_for_timeout(50)
            assert len(held) == 1
            base.intercept(held.pop(), blocked)
            expect(start).to_be_enabled()
            expect(start).to_have_text("开始 20 题")
            expect(main_status).not_to_have_text(FAILED)
        else:
            expect(main_status).to_have_text(FAILED)
            expect(main_status).to_be_in_viewport()
            expect(main_status).to_have_attribute("role", "status")
            expect(start).to_have_text("练习未载入")
            expect(start).to_be_disabled()
            expect(page.locator("#catalog-status")).to_have_text("练习组件没载入。请刷新重试。")
            expect(page.locator("#saa-offline-notice")).to_be_hidden()
            assert not any(p in base.CATALOG_PATHS for _, p in requests), requests
            assert sum(p == "/practice.js" for _, p in requests) == 1, requests
            assert not page.evaluate("Object.keys(localStorage).some(k=>k.includes(':round-v1:'))")
            nav = page.locator('[data-exam-nav] [data-view="learn"]')
            expect(nav).to_have_attribute("href", "./" + tutorial[1:])
            nav.press("Enter")
            expect(page).to_have_url(origin + tutorial)
            expect(page.locator("#chapters")).to_be_in_viewport()
            page.go_back(wait_until="commit")
            expect(page).to_have_url(origin + practice)
            # The learner can retry by refreshing, with the same course preserved.
            page.reload(wait_until="commit")
            expect(start).to_be_enabled()
            expect(start).to_have_text("开始 20 题")
            expect(main_status).not_to_have_text(FAILED)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not error_events and not [r for r in blocked if r[0] != "GET"], (blocked, error_events)
    outcome = "optional component failure does not block practice" if other else (
        "wait then ready" if delay else "terminal failure, same tutorial, refresh recovers"
    )
    print(f"{track} {width}px {theme}: {outcome}", flush=True)


if __name__ == "__main__":
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            run(browser, "saa", 320, "dark")
            run(browser, "dva", 390, "light", abort=True)
            run(browser, "sap", 320, "light")
            run(browser, "dop", 1280, "dark")
            run(browser, "saa", 390, "light", delay=True)
            run(browser, "dop", 320, "dark", delay=True)
            run(browser, "saa", 320, "light", other=True)
            run(browser, "dva", 390, "dark", other=True)
