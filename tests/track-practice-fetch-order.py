"""Fixture-only exercise of the shared practice loaders and their readiness barrier."""
import importlib.util
import json
import os
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("coverage_loop", Path(__file__).with_name("coverage-practice-return.py"))
coverage_loop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(coverage_loop)
base = coverage_loop.base
ORIGINAL = os.environ.get("REPLAY_SERIAL_BASELINE") == "1"
LEGACY_LOADER = os.environ.get("LEGACY_COVERAGE_CODE")
HARNESS_DELAY_MS = 500


def run(browser, slug, width, theme, outcome):
    blocked, errors, failed, active = [], [], [], {}
    serial = ORIGINAL or outcome == "compat-old-loader"
    observed = {"course": [], "mapping": [], "engine": []}
    release_course_ns = None
    task_id, _, _ = coverage_loop.cases[slug]
    task_key = "guide-" + task_id.replace(".", "-")
    remote, _, _ = coverage_loop.rows(slug, task_id, None, None)
    origin = base.ORIGIN
    local = urlsplit(origin).netloc

    with browser.new_context(viewport={"width": width, "height": 800}, color_scheme=theme, service_workers="block") as ctx:
        def intercept(route):
            u = urlsplit(route.request.url)
            if u.netloc == local:
                if u.path == "/track-coverage.js" and outcome == "compat-old-loader":
                    return route.fulfill(path=LEGACY_LOADER, content_type="text/javascript")
                key = {f"/track-{slug}.json": "course", f"/qa-coverage-{slug}.json": "mapping",
                       "/practice.js": "engine"}.get(u.path)
                if key:
                    observed[key].append(time.monotonic_ns())
                if key in ("course", "mapping"):
                    assert key not in active, route.request.url
                    active[key] = route
                    return
            if u.hostname and u.hostname.endswith(".supabase.co") and u.path == "/rest/v1/study_cert_questions":
                cors = {"Access-Control-Allow-Origin": origin,
                        "Access-Control-Allow-Headers": "apikey,content-type,authorization",
                        "Access-Control-Allow-Methods": "GET, OPTIONS"}
                if route.request.method == "OPTIONS":
                    return route.fulfill(status=204, headers=cors)
                if route.request.method == "GET":
                    return route.fulfill(status=200, headers=cors, json=remote)
            return base.intercept(route, blocked)

        ctx.route("**/*", intercept)
        ctx.add_init_script(base.GUEST_SDK)
        ctx.add_init_script("window.fixtureUnhandled = 0; window.addEventListener('unhandledrejection', () => fixtureUnhandled++);")
        page = ctx.new_page()
        page.set_default_timeout(8000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("requestfailed", lambda request: failed.append(urlsplit(request.url).path))
        page.goto(origin + f"/track-practice.html?course={slug}&set={task_key}&from={task_key}", wait_until="domcontentloaded")
        start = page.locator("#round-start")
        loading = page.locator("#lab-loading")

        def wait_held(key):
            for _ in range(200):
                if key in active:
                    return
                page.wait_for_timeout(10)
            assert key in active, (key, active.keys())

        def release(key, *, fail=False, invalid=False):
            route = active.pop(key)
            if fail:
                route.abort("failed")
            elif invalid:
                route.fulfill(status=200, json={"slug": "other", "domains": []})
            else:
                base.intercept(route, blocked)

        def still_pending():
            expect(loading).to_be_visible()
            expect(start).to_be_disabled()
            expect(page.locator("#catalog-type")).to_be_disabled()
            assert not observed["engine"]  # Engine/account startup also stays behind the barrier.

        wait_held("course")
        still_pending()
        if serial:
            page.wait_for_timeout(HARNESS_DELAY_MS)
            assert not observed["mapping"], observed
            release_course_ns = time.monotonic_ns()
            release("course")
            wait_held("mapping")
            still_pending()
            release("mapping")
        else:
            wait_held("mapping")
            if outcome == "mapping-times-out":
                # Exercise the production AbortSignal deadline on an unanswered GET.
                for _ in range(60):
                    if f"/qa-coverage-{slug}.json" in failed:
                        break
                    page.wait_for_timeout(100)
                assert f"/qa-coverage-{slug}.json" in failed, failed
                active.pop("mapping").abort("aborted")  # Dispose of the already-canceled interception.
                still_pending()
                release_course_ns = time.monotonic_ns()
                release("course")
            elif outcome in ("mapping-first", "mapping-fails-first"):
                release("mapping", fail=outcome == "mapping-fails-first")
                page.wait_for_timeout(35)
                still_pending()
                release_course_ns = time.monotonic_ns()
                release("course")
            else:
                release_course_ns = time.monotonic_ns()
                release("course", fail=outcome == "course-fails")
                if outcome != "course-fails":
                    page.wait_for_timeout(35)
                    still_pending()
                release("mapping", invalid=outcome == "mapping-invalid")

        if outcome == "course-fails":
            expect(loading).to_have_text("这门考试的题库暂时打不开。请刷新页面，或者回首页。")
            expect(start).to_be_disabled()
            assert not observed["engine"]
        else:
            expect(start).to_be_enabled()
            assert len(observed["engine"]) == 1
            if outcome in ("mapping-fails-first", "mapping-invalid", "mapping-times-out"):
                # Ordinary practice stays available; the loss of the task scope is now explicit.
                expect(page.locator("#chapter-back")).to_have_attribute(
                    "href", f"./track-coverage.html?course={slug}#{task_key}")
                expect(page.locator("#round-range")).to_contain_text("当前是普通练习")
                expect(page.locator("#catalog-type")).to_have_value("all")
                expect(page.locator("#saa-guide-selection")).to_be_hidden()
            else:
                expect(page.locator("#catalog-type")).to_have_value(task_key)
                expect(start).to_have_text("开始 1 题")
                back = page.locator("#chapter-back")
                expect(back).to_have_attribute("href", f"./track-coverage.html?course={slug}#{task_key}")
                expect(back).to_contain_text("返回考纲")
            assert parse_qs(urlsplit(page.url).query)["from"] == [task_key]
        assert len(observed["course"]) == len(observed["mapping"]) == 1, observed
        assert not active and not errors and page.evaluate("fixtureUnhandled") == 0, (active, errors)
        assert not [entry for entry in blocked if entry[0] != "GET"], blocked
    map_start = observed["mapping"][0]
    assert (map_start > release_course_ns) if serial else (map_start < release_course_ns), observed
    print(f"{slug} {width}px {theme}, {outcome}: mapping requested {(map_start-observed['course'][0])/1e6:.0f} ms after "
          f"track request, {'after' if serial else 'before'} releasing track response, exactly one each", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        run(browser, "dva", 390, "dark", "mapping-first")
        run(browser, "sap", 1280, "light", "course-first")
        if not ORIGINAL:
            run(browser, "sap", 390, "dark", "mapping-fails-first")
            run(browser, "dva", 390, "light", "mapping-invalid")
            run(browser, "dva", 1280, "light", "course-fails")
            run(browser, "sap", 1280, "dark", "mapping-times-out")
            if LEGACY_LOADER:
                run(browser, "dva", 390, "dark", "compat-old-loader")
