"""A glossary failure must not reload a tutorial or interrupt its reader."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error, expect, sync_playwright


spec = importlib.util.spec_from_file_location("reader", Path(__file__).with_name("study-site-ui.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
base = reader.base


def offline(context, blocked, held, course, chapter_id):
    def intercept(route):
        url = urlsplit(route.request.url)
        if url.hostname == "cdn.jsdelivr.net" and url.path in reader.cdn_assets:
            name, kind = reader.cdn_assets[url.path]
            return route.fulfill(path=reader.assets / name, content_type=kind)
        if url.path == "/study-glossary.json":
            held.append(route)
            return
        return base.intercept(route, blocked)

    context.route("**/*", intercept)
    key = "study-lab:read:v1:" + course
    context.add_init_script(base.GUEST_SDK + """
        if (localStorage.getItem(KEY) === null) localStorage.setItem(KEY, SEALED);
    """.replace("KEY", json.dumps(key)).replace("SEALED", json.dumps(json.dumps([chapter_id]))))
    return key


def wait_held(page, held, count):
    for _ in range(160):
        if len(held) >= count:
            break
        page.wait_for_timeout(15)
    assert len(held) == count, len(held)


def status_fail(route):
    route.fulfill(status=503, json={"error": "synthetic temporary failure"})


def mobile_timeout_and_retry(browser):
    blocked, held, pages_errors, network_fail = [], [], [], []
    with browser.new_context(viewport={"width": 390, "height": 840}, color_scheme="dark") as context:
        chapter_id = "dva-lesson-1"
        key = offline(context, blocked, held, "dva", chapter_id)
        page = context.new_page()
        page.on("pageerror", lambda error: pages_errors.append(str(error)))
        page.on("requestfailed", lambda request: network_fail.append(request.url))
        url = base.ORIGIN + "/track.html?course=dva#term-gsi"
        page.goto(url, wait_until="domcontentloaded")
        status = page.locator("#glossary-load-status")
        retry = page.get_by_role("button", name="重试加载缩写表")
        chapter = page.locator("#section-" + chapter_id)
        wait_held(page, held, 1)
        expect(status).to_have_text("正在载入缩写表…")
        expect(retry).to_have_count(0)
        original_chapter = chapter.locator("h2").text_content()
        page.evaluate("window.keptThisPage = true")
        expect(chapter.get_by_role("button", name="已读 · 点此取消")).to_have_attribute("aria-pressed", "true")
        # One full production 5s AbortSignal timeout, not a test clock shim.
        expect(status).to_have_text("缩写表加载超时，教程仍可阅读。", timeout=7000)
        expect(retry).to_be_in_viewport()
        assert retry.bounding_box()["height"] >= 44
        assert any("/study-glossary.json" in request for request in network_fail)
        # Release the test interceptor itself after the browser has already
        # canceled the fetch, so Playwright doesn't retain an unfinished route.
        try:
            held[0].abort("aborted")
        except Error:
            pass
        assert page.url == url

        retry.press("Enter")
        wait_held(page, held, 2)
        expect(status).to_have_text("正在重新载入缩写表…")
        expect(retry).to_have_attribute("aria-disabled", "true")
        expect(retry).to_be_focused()
        page.keyboard.press("Enter")  # Repeated activation must not fetch a third time.
        assert len(held) == 2
        status_fail(held[1])
        expect(status).to_have_text("缩写表暂时没加载成功，教程仍可阅读。")
        expect(retry).to_have_attribute("aria-disabled", "false")
        expect(retry).to_be_focused()

        retry.press("Enter")
        wait_held(page, held, 3)
        base.intercept(held[2], blocked)
        item = page.locator("#term-gsi")
        expect(item).to_be_focused()
        expect(item).to_be_in_viewport()
        expect(item).to_contain_text("全局二级索引")
        expect(retry).to_have_count(0)
        expect(page.locator(".lab-glossary-card[id]")).to_have_count(28)
        expect(chapter.locator("h2")).to_have_text(original_chapter)
        assert page.evaluate("window.keptThisPage === true")
        assert page.evaluate("key => JSON.parse(localStorage.getItem(key))", key) == [chapter_id]
        assert page.url == url
    assert not blocked and not pages_errors, (blocked, pages_errors)
    print("DVA 390 dark: real timeout → inline retry → 503 → retry → exact GSI focus, chapter and read state kept", flush=True)


def move_during_retry(browser):
    blocked, held, errors = [], [], []
    with browser.new_context(viewport={"width": 1280, "height": 850}, color_scheme="light") as context:
        chapter_id = "hybrid"
        key = offline(context, blocked, held, "sap", chapter_id)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        glossary = base.ORIGIN + "/track.html?course=sap#glossary"
        page.goto(glossary, wait_until="domcontentloaded")
        wait_held(page, held, 1)
        status_fail(held[0])
        retry = page.get_by_role("button", name="重试加载缩写表")
        expect(retry).to_be_in_viewport()
        retry.click()
        wait_held(page, held, 2)
        expect(retry).to_have_attribute("aria-disabled", "true")
        heading_id = "section-" + chapter_id
        chapter_link = page.locator(f'.reader-outline a[href="#{heading_id}"]')
        chapter_link.click()
        expect(chapter_link).to_have_attribute("aria-current", "location")
        chapter = page.locator("#" + heading_id)
        reading_mark = chapter.get_by_role("button", name="已读 · 点此取消")
        reading_mark.focus()
        expect(reading_mark).to_be_focused()
        y = reading_mark.bounding_box()["y"]
        base.intercept(held[1], blocked)
        query = page.get_by_role("searchbox", name="搜索术语")
        expect(query).to_have_count(1)
        expect(query).not_to_be_in_viewport()
        expect(reading_mark).to_be_focused()
        assert abs(reading_mark.bounding_box()["y"] - y) < 2
        assert page.evaluate("key => JSON.parse(localStorage.getItem(key))", key) == [chapter_id]

        target = base.ORIGIN + "/track.html?course=sap#" + heading_id
        expect(page).to_have_url(target)
        page.go_back()
        expect(page).to_have_url(glossary)
        expect(query).to_be_in_viewport()
        page.go_forward()
        expect(page).to_have_url(target)
        expect(chapter_link).to_have_attribute("aria-current", "location")
        expect(reading_mark).to_have_attribute("aria-pressed", "true")
        expect(page.locator(".lab-glossary-card[id]")).to_have_count(43)
        assert len(held) == 2, "Changing fragment history must not refetch the glossary"
    assert not blocked and not errors, (blocked, errors)
    print("SAP desktop: late retry never steals chapter focus or scroll; Back/Forward restores intact chapter and glossary", flush=True)


def focus_search_after_retry(browser):
    blocked, held = [], []
    with browser.new_context(viewport={"width": 390, "height": 840}) as context:
        offline(context, blocked, held, "dop", "sdlc")
        page = context.new_page()
        page.goto(base.ORIGIN + "/track.html?course=dop#glossary", wait_until="domcontentloaded")
        wait_held(page, held, 1)
        held[0].fulfill(json={"dop": []})
        retry = page.get_by_role("button", name="重试加载缩写表")
        expect(retry).to_be_visible()
        retry.press("Space")
        wait_held(page, held, 2)
        base.intercept(held[1], blocked)
        field = page.get_by_role("searchbox", name="搜索术语")
        expect(field).to_be_focused()
        expect(field).to_be_in_viewport()
        expect(page.locator(".lab-glossary-card[id]")).to_have_count(31)
        field.fill("EMF")
        expect(page.locator("#term-emf")).to_be_visible()
    assert not blocked, blocked
    print("DOP 390: malformed JSON fails locally; keyboard retry restores focus to the recovered search", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        mobile_timeout_and_retry(browser)
        move_during_retry(browser)
        focus_search_after_retry(browser)
