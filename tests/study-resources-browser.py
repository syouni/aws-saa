"""Offline resource route checks. Use BROWSER_EXECUTABLE and STUDY_READER_FIXTURES."""
import importlib.util
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("study_site_ui", Path(__file__).with_name("study-site-ui.py"))
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)
base = ui.base
resources = json.loads((base.ROOT / "study-resources.json").read_text(encoding="utf-8"))
courses = {"saa": "SAA-C03", "dva": "DVA-C03", "sap": "SAP-C03", "dop": "DOP-C02"}


def reader(slug):
    return "/saa.html" if slug == "saa" else f"/track.html?course={slug}"


def practice(slug):
    return "/practice.html" if slug == "saa" else f"/track-practice.html?course={slug}"


def verify_resources(page, slug):
    expect(page).to_have_url(base.ORIGIN + reader(slug) + "#resources")
    section = page.locator("#resources")
    expect(section.get_by_role("heading", name="中文资料", exact=False).first).to_be_in_viewport()
    expect(page.locator('[data-view="resources"]')).to_have_attribute("aria-current", "page")
    expect(page.locator(f'[data-exam="{slug}"]')).to_have_attribute("aria-current", "true")

    # SAA is static; the three shared-reader routes load these cards from JSON.
    # Check the visible link and its adjacent explanation/access promise on both renderers.
    entries = section.locator(".beginner-resource-list > li")
    if slug == "saa":
        entries = section.get_by_role("heading", name="官方备考", exact=True).locator("+ ul > li")
    expect(entries).to_have_count(5)
    for entry, source in zip(entries.all(), resources[slug], strict=True):
        link = entry.get_by_role("link", name=source["title"], exact=True)
        expect(link).to_have_attribute("href", source["url"])
        expect(link).to_have_attribute("target", "_blank")
        expect(link).to_have_attribute("rel", re.compile(r"\bnoopener\b"))
        expect(entry).to_contain_text(source["when"])
        expect(entry).to_contain_text(source["access"])
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url


def run(browser, width, height, scheme, touch=False):
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme,
                             is_mobile=touch, has_touch=touch) as ctx:
        ignored, errors = [], []
        reject_manifest = False

        def intercept(route):
            url = urlsplit(route.request.url)
            if url.hostname == "cdn.jsdelivr.net" and url.path in ui.cdn_assets:
                name, mime = ui.cdn_assets[url.path]
                return route.fulfill(path=ui.assets / name, content_type=mime)
            if url.netloc == "127.0.0.1:8089" and url.path == "/":
                return route.fulfill(path=base.ROOT / "index.html", content_type="text/html")
            if reject_manifest and url.netloc == "127.0.0.1:8089" and url.path == "/study-resources.json":
                return route.fulfill(status=503, body="fixture unavailable", content_type="text/plain")
            return base.intercept(route, ignored)

        ctx.route("**/*", intercept)
        ctx.add_init_script(base.GUEST_SDK)
        page = ctx.new_page()
        page.set_default_timeout(9000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        origin = base.ORIGIN

        def activate(link, *, keyboard=False):
            if keyboard:
                link.focus()
                expect(link).to_be_focused()
                link.press("Enter")
            elif touch:
                link.tap()
            else:
                link.click()

        for slug, code in courses.items():
            page.goto(origin + "/")
            activate(page.get_by_role("link", name=f"{code} 中文资料"), keyboard=(not touch))
            verify_resources(page, slug)

            # The same route reached via each actual practice footer, not a synthetic href.
            activate(page.locator('[data-view="practice"]'))
            expect(page).to_have_url(origin + practice(slug))
            expect(page.locator("#round-start")).to_be_enabled()
            footer = page.locator("footer.saa-resources")
            if slug == "saa":
                reference_link = footer.get_by_role("link", name="中文社区与逐章资料")
                official = footer.get_by_role("link", name="中文考试大纲")
                expect(official).to_have_attribute("href", resources["saa"][0]["url"])
                expect(official).to_have_attribute("rel", "noopener noreferrer")
            else:
                reference_link = footer.locator("#practice-course-resources")
            activate(reference_link, keyboard=(not touch))
            verify_resources(page, slug)

            if slug == "saa":
                official = page.get_by_role("link", name="AWS SAA-C03 官方考试大纲", exact=True)
                expect(official).to_have_attribute("href", resources["saa"][0]["url"])
                expect(official).to_have_attribute("rel", "noopener noreferrer")
                expect(page.get_by_role("link", name="考试指南备用入口")).to_have_count(0)

            page.go_back()
            expect(page).to_have_url(origin + practice(slug))
            expect(page.locator("#round-start")).to_be_enabled()

        # Switch exam from resources, and return through browser history.
        page.goto(origin + reader("saa") + "#resources")
        for slug in ("dva", "sap", "dop", "saa"):
            activate(page.locator(f'[data-exam="{slug}"]'), keyboard=(not touch))
            verify_resources(page, slug)
        page.go_back()
        verify_resources(page, "dop")

        # A temporarily unavailable manifest still leaves an independent official guide
        # in reach (no login, restored lesson, or page reload needed to get that link).
        reject_manifest = True
        page.goto(origin + reader("dva") + "#resources")
        section = page.locator("#resources")
        fallback = section.get_by_role("link", name="AWS 官方考试指南（中文）", exact=True)
        expect(fallback).to_have_attribute("href", resources["dva"][0]["url"])
        expect(fallback).to_be_visible()
        expect(section.get_by_role("heading", name="DVA-C03 中文资料")).to_be_in_viewport()
        expect(section.locator(".beginner-resource-list")).to_have_count(0)

    assert not errors, errors
    assert not [req for req in ignored if req[0] != "GET"], ignored
    print(f"Four-course entry, 20 curated cards, practice footer/back, course switch, and fallback ({width}×{height}, {scheme}, {'touch' if touch else 'keyboard'})", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE")) as browser:
            for case in ((320, 667, "light", True), (390, 780, "dark", True), (1280, 900, "light", False)):
                run(browser, *case)
