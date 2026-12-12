"""Trace actual learner entry requests using offline Chromium.

Run with BROWSER_EXECUTABLE and STUDY_READER_FIXTURES as in study-site-ui.py.
Optionally give LEGACY_TRACK_CACHE_DIR a prior release that served track-*.json
at v=5. This replays actual old cached manifests, not manufactured titles.
"""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("ui", Path(__file__).with_name("study-site-ui.py"))
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)
base = ui.base
legacy = os.environ.get("LEGACY_TRACK_CACHE_DIR")


def run(browser, width, height, theme):
    errors, ignored = [], []
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme) as ctx:
        requests = []

        def intercept(route):
            url = urlsplit(route.request.url)
            if url.hostname == "cdn.jsdelivr.net" and url.path in ui.cdn_assets:
                name, content_type = ui.cdn_assets[url.path]
                return route.fulfill(path=ui.assets / name, content_type=content_type)
            if url.netloc == "127.0.0.1:8089" and url.path == "/":
                return route.fulfill(path=base.ROOT / "index.html", content_type="text/html")
            if (legacy and url.netloc == "127.0.0.1:8089"
                    and url.path in ("/track-dva.json", "/track-sap.json", "/track-dop.json")
                    and parse_qs(url.query).get("v") == ["5"]):
                return route.fulfill(path=Path(legacy) / url.path[1:], content_type="application/json")
            return base.intercept(route, ignored)

        ctx.route("**/*", intercept)
        ctx.add_init_script(base.GUEST_SDK)
        page = ctx.new_page()
        page.set_default_timeout(9000)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("request", lambda req: requests.append(req.url))

        def requested_version(path, start):
            values = [parse_qs(u.query).get("v") for raw in requests[start:]
                      if (u := urlsplit(raw)).netloc == "127.0.0.1:8089" and u.path == "/" + path]
            assert len(values) == 1 and values[0] is not None and len(values[0]) == 1 and values[0][0], (page.url, path, values)
            return values[0][0]

        page.goto(base.ORIGIN + "/")
        start = len(requests)
        page.get_by_role("link", name="打开 SAA-C03 题库").click()
        expect(page.locator("#round-start")).to_be_enabled()
        engine_version = requested_version("practice.js", start)
        requested_version("saa-beginner.js", start)
        requested_version("saa-plain-explanations.json", start)

        for slug, code in (("dva", "DVA-C03"), ("sap", "SAP-C03"), ("dop", "DOP-C02")):
            track = json.loads((base.ROOT / f"track-{slug}.json").read_text(encoding="utf-8"))
            chapter = track["chapters"][0]
            page.goto(base.ORIGIN + "/")
            start = len(requests)
            page.get_by_role("link", name=f"阅读 {code} 教程").click()
            lesson = page.locator("#section-" + chapter["id"])
            expect(lesson.get_by_role("heading", name=chapter["title"], exact=True)).to_be_visible()
            reader_manifest_version = requested_version(f"track-{slug}.json", start)
            start = len(requests)
            lesson.get_by_role("link", name="练这个领域", exact=False).click()
            expect(page.locator("#round-start")).to_be_enabled()
            back = page.locator("#chapter-back")
            expected_href = f"./track.html?course={slug}#section-{chapter['id']}"
            expect(back).to_have_attribute("href", expected_href)
            expect(back).to_have_text("返回章节：" + chapter["title"], timeout=2500)
            assert requested_version(f"track-{slug}.json", start) == reader_manifest_version
            assert requested_version("practice.js", start) == engine_version
            practice_coverage_version = requested_version(f"qa-coverage-{slug}.json", start)
            back.click()
            expect(page).to_have_url(base.ORIGIN + expected_href[1:])
            expect(lesson.get_by_role("heading", name=chapter["title"], exact=True)).to_be_in_viewport()

            # Course coverage may safely use an older cached course bundle; it
            # only reads stable domain IDs. Its task mapping must match practice.
            start = len(requests)
            page.locator('[data-view="coverage"]').click()
            expect(page.locator("#coverage-domains article").first).to_be_visible()
            requested_version(f"track-{slug}.json", start)
            assert requested_version(f"qa-coverage-{slug}.json", start) == practice_coverage_version

    assert not errors, errors
    assert not [req for req in ignored if req[0] != "GET"], ignored
    print(f"Practice engine v{engine_version} on all four routes; 3 lesson titles/hash returns "
          f"and 3 matching coverage mappings ({width}×{height}, {'historical v5 responses' if legacy else 'current fixtures'})", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE")) as browser:
            for sample in ((390, 780, "dark"), (1280, 900, "light")):
                run(browser, *sample)
