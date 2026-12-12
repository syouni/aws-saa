"""Cold lesson entry uses only Vue, with a native way back if it cannot start.

Run with BROWSER_EXECUTABLE and STUDY_READER_FIXTURES as in study-site-ui.py.
All requests are intercepted locally; never contacts the live CDN or services.
"""
import importlib.util
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("site_ui", Path(__file__).with_name("study-site-ui.py"))
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)
base = ui.base
VUE = "/npm/vue@3.5.31/dist/vue.global.prod.js"
TRACKS = (("dva", "DVA-C03", "AWS 开发者助理级"),
          ("sap", "SAP-C03", "AWS 解决方案架构师专业级"),
          ("dop", "DOP-C02", "AWS DevOps 工程师专业级"))


def run(browser, width, theme, track, failure=None):
    slug, exam, title = track
    requests, blocked, errors = [], [], []
    phone = width <= 390
    with browser.new_context(viewport={"width": width, "height": 740 if phone else 900},
                             is_mobile=phone, has_touch=phone, color_scheme=theme) as context:
        def intercept(route):
            url = urlsplit(route.request.url)
            if url.path == failure or (url.hostname == "cdn.jsdelivr.net" and url.path != VUE):
                return route.abort()
            if url.hostname == "cdn.jsdelivr.net" and url.path == VUE:
                return route.fulfill(path=ui.assets / "vue.js", content_type="text/javascript")
            if url.netloc == "127.0.0.1:8089" and url.path == "/":
                return route.fulfill(path=base.ROOT / "index.html", content_type="text/html")
            return base.intercept(route, blocked)

        context.route("**/*", intercept)
        context.add_init_script(base.GUEST_SDK)
        page = context.new_page()
        page.on("request", lambda request: requests.append(urlsplit(request.url)))
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base.ORIGIN + "/")
        start = len(requests)
        page.get_by_role("link", name=f"阅读 {exam} 教程").click()
        expect(page).to_have_url(base.ORIGIN + f"/track.html?course={slug}")
        back = page.get_by_role("link", name="课程目录", exact=True)
        expect(back).to_be_in_viewport()
        if failure:
            expect(page.locator("#lab-loading")).to_be_in_viewport()
            expect(page.locator("#lab-loading")).to_contain_text("暂时没加载成功" if failure == VUE else "暂时打不开")
            expect(page.locator("#lab-app")).to_be_hidden()
            back.focus()
            page.keyboard.press("Enter")
        else:
            expect(page.get_by_role("heading", name=title, exact=True)).to_be_in_viewport()
            action = page.get_by_role("link", name="查看章节", exact=True)
            expect(action).to_be_in_viewport()
            action.tap() if phone else action.click()
            expect(page.locator("#chapters")).to_be_in_viewport()
            back.click()
        expect(page).to_have_url(base.ORIGIN + "/#tracks")
        expect(page.locator("#tracks-title")).to_be_in_viewport()
        needed = [r.path for r in requests[start:] if r.hostname == "cdn.jsdelivr.net"]
        assert needed == [VUE], needed
        manifest_count = sum(r.path == f"/track-{slug}.json" for r in requests[start:])
        assert manifest_count == (0 if failure == VUE else 1), (failure, manifest_count)
    assert not errors and not [r for r in blocked if r[0] != "GET"], (errors, blocked)
    print(f"{exam} {width}px {theme}: {failure or 'lesson, outline and return with Vue only'}", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE")) as browser:
            for track, (width, theme) in zip(TRACKS, ((320, "light"), (390, "dark"), (1280, "light"))):
                run(browser, width, theme, track)
            run(browser, 390, "light", TRACKS[0], VUE)
            run(browser, 320, "dark", TRACKS[1], "/track-sap.json")
