"""Follow actual representative-task links and test transparent temporary scope fallback."""
import importlib.util
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("guide_loop", Path(__file__).with_name("coverage-practice-return.py"))
guide = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guide)
base = guide.base
NOTICE = "原考纲任务未载入。当前是普通练习，不限定在原任务；可刷新重试或返回考纲。"


def run(browser, track, width, height, scale):
    task, sample, domain = guide.cases[track]
    key = "guide-" + task.replace(".", "-")
    remote, prompt, _ = guide.rows(track, task, sample, domain)
    start_chapter = {"saa": "network", "dva": "dva-lesson-1", "sap": "hybrid", "dop": "sdlc"}[track]
    orig = base.ORIGIN
    exact_guide = f"/saa-coverage.html#{key}" if track == "saa" else f"/track-coverage.html?course={track}#{key}"
    practice = "/practice.html?" if track == "saa" else f"/track-practice.html?course={track}&"
    missing = False
    blocked, errors, failures = [], [], []
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme="dark") as ctx:
        def intercept(route):
            u = urlsplit(route.request.url)
            map_path = "/saa-coverage.js" if track == "saa" else f"/qa-coverage-{track}.json"
            if missing and u.netloc == urlsplit(orig).netloc and u.path == map_path:
                failures.append(u.path)
                return route.fulfill(status=503, content_type="text/plain", body="Fixture: temporary mapping failure")
            if u.hostname and u.hostname.endswith(".supabase.co") and u.path in base.CATALOG_PATHS:
                cors = {"Access-Control-Allow-Origin": orig, "Access-Control-Allow-Headers": "apikey,content-type,authorization",
                        "Access-Control-Allow-Methods": "GET, OPTIONS"}
                if route.request.method == "OPTIONS":
                    return route.fulfill(status=204, headers=cors)
                if route.request.method == "GET":
                    return route.fulfill(status=200, headers=cors, json=remote)
            return base.intercept(route, blocked)

        ctx.route("**/*", intercept)
        ctx.add_init_script(base.GUEST_SDK + "; Math.random=()=>0.824;")
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded', () =>
          document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        task_link = page.locator(f"#{key} .practice-link")
        start = page.locator("#round-start")
        scope = page.locator("#catalog-type")
        note = page.locator("#round-range")
        back = page.locator("#chapter-back")

        def scope_notice():
            expect(start).to_be_enabled()
            expect(note).to_have_text(NOTICE)
            expect(note).to_have_attribute("role", "status")
            expect(start).to_have_accessible_description(NOTICE)
            expect(scope).to_have_value("all")
            expect(page.locator("#saa-guide-selection")).to_be_hidden()
            expect(back).to_have_text("返回考纲：" + task)
            expect(back).to_have_attribute("href", "." + exact_guide)
            assert parse_qs(urlsplit(page.url).query)["set"] == [key]
            assert parse_qs(urlsplit(page.url).query)["from"] == [key]
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not page.evaluate("""Object.keys(localStorage).some(key=>key.includes(':active:'))""")
            # This interaction still does not start a round.
            expect(page.locator("#round-question")).to_be_hidden()

        page.goto(orig + exact_guide)
        expect(task_link).to_be_visible()
        missing = True
        task_link.press("Enter")
        scope_notice()

        # Exact return reaches the same task and its action when the map recovers.
        missing = False
        back.press("Enter")
        expect(page).to_have_url(orig + exact_guide)
        expect(page.locator("#" + key)).to_be_focused()
        expect(task_link).to_be_visible()

        # Reload the failed practice entry without silently changing its intent.
        missing = True
        task_link.press("Enter")
        scope_notice()
        missing = False
        page.reload()
        expect(scope).to_have_value(key)
        expect(page.locator("#saa-guide-selection")).to_be_visible()
        expect(start).to_have_text("开始 1 题")
        expect(note).not_to_contain_text("原考纲任务未载入")
        assert start.get_attribute("aria-describedby") is None
        expect(back).to_have_attribute("href", "." + exact_guide)

        # Deliberately accepting another scope clears the one-time degraded display;
        # no unexpected writes or auto-start. Native filter is unchanged.
        missing = True
        page.reload()
        scope_notice()
        summary = page.locator("#practice-scope > summary")
        if not page.locator("#practice-scope").evaluate("e=>e.open"):
            summary.press("Enter")
        page.locator("#filter").select_option("unanswered")
        expect(note).not_to_contain_text("原考纲任务未载入")
        assert start.get_attribute("aria-describedby") is None
        assert parse_qs(urlsplit(page.url).query)["set"] == ["all"]
        expect(page.locator("#round-question")).to_be_hidden()

        # A known-healthy map and an invalid task ID are not described as a service failure.
        missing = False
        page.goto(orig + practice + "set=guide-1-99&from=guide-1-99")
        expect(start).to_be_enabled()
        expect(note).not_to_contain_text("原考纲任务未载入")
        expect(back).not_to_contain_text("返回考纲")
        # Likewise ignore out-of-range or mismatched origins, even if the map cannot load.
        missing = True
        for params in ("set=guide-99-99&from=guide-99-99", "set=guide-1-99&from=guide-1-99",
                       f"set={key}&from=other",
                       f"set=all&from={key}", f"set=all&from={start_chapter}"):
            page.goto(orig + practice + params)
            expect(start).to_be_enabled()
            expect(note).not_to_contain_text("原考纲任务未载入")

        # The recovered representative start still selects the actual expected question.
        missing = False
        page.goto(orig + exact_guide)
        # Let the guide's asynchronous anchor restoration focus the heading
        # before issuing the actual keyboard action on its visible practice link.
        expect(page.locator("#" + key)).to_be_focused()
        expect(task_link).to_be_visible()
        task_link.press("Enter")
        expect(start).to_have_text("开始 1 题")
        start.press("Enter")
        expect(page.locator("#question-title")).to_have_text(prompt)

    assert failures and not errors and not [req for req in blocked if req[0] != "GET"], (failures, errors, blocked)
    print(f"{track} {width}×{height}, {scale}% text: exact task fallback notice, guide return, recovery, deliberate scope and legitimate quiz", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            for sample in (("saa", 390, 780, 100), ("dva", 320, 667, 100),
                           ("sap", 390, 780, 200), ("dop", 1280, 850, 100)):
                run(browser, *sample)
