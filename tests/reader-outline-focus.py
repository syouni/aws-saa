"""Keep native chapter navigation while giving keyboard activation its heading."""
import importlib.util
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("reader", Path(__file__).with_name("study-site-ui.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
base = reader.base

CASES = (
    ("saa", 320, 776, "dark", "network", "compute"),
    ("dva", 390, 840, "light", "section-dva-lesson-2", "section-dva-lesson-1"),
    ("sap", 1280, 850, "light", "section-hybrid", "section-events"),
    ("dop", 640, 425, "dark", "section-sdlc", "section-iac"),
)


def hook(ctx, blocked, held=None):
    def intercept(route):
        url = urlsplit(route.request.url)
        if url.hostname == "cdn.jsdelivr.net" and url.path in reader.cdn_assets:
            name, kind = reader.cdn_assets[url.path]
            return route.fulfill(path=reader.assets / name, content_type=kind)
        if held is not None and url.path == "/study-resources.json":
            held.append(route)
            return
        return base.intercept(route, blocked)

    ctx.route("**/*", intercept)
    ctx.add_init_script(base.GUEST_SDK)


def settle(page):
    page.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))")


def run(browser, course, width, height, theme, first, second):
    blocked, errors = [], []
    path = "/saa.html" if course == "saa" else "/track.html?course=" + course
    url = base.ORIGIN + path
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme,
                             has_touch=width < 500) as ctx:
        hook(ctx, blocked)
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        first_title = page.locator(f"#{first} > h2")
        outline_first = page.locator(f'.reader-outline a[href="#{first}"]')
        reader_first = page.locator(f"#{first}")
        mark = reader_first.get_by_role("button", name="标记这章已读")
        key = "study-lab:read:v1:" + course

        page.goto(url + "#" + first)
        expect(first_title).to_be_in_viewport()
        expect(first_title).not_to_be_focused()
        expect(first_title).not_to_have_attribute("data-reader-focus", "")
        expect(mark).to_have_attribute("aria-pressed", "false")

        def open_outline():
            page.goto(url + "#chapters")
            summary = page.locator(".reader-outline > summary")
            expect(summary).to_be_visible()
            if not page.locator(".reader-outline").evaluate("(element)=>element.open"):
                summary.press("Enter")
            expect(outline_first).to_be_visible()

        open_outline()
        if width < 500:
            outline_first.tap()
        else:
            outline_first.click()
        expect(page).to_have_url(url + "#" + first)
        expect(first_title).to_be_in_viewport()
        settle(page)
        expect(first_title).not_to_have_attribute("data-reader-focus", "")
        expect(first_title).not_to_be_focused()

        open_outline()
        initial_history = page.evaluate("history.length")
        outline_first.press("Enter")
        expect(first_title).to_be_focused()
        expect(first_title).to_be_in_viewport()
        expect(first_title).to_have_attribute("tabindex", "-1")
        expect(outline_first).to_have_attribute("aria-current", "location")
        assert first_title.evaluate("element => getComputedStyle(element).outlineStyle !== 'none'")
        assert page.evaluate("history.length") == initial_history + 1
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.keyboard.press("Tab")
        assert reader_first.evaluate("element => element.contains(document.activeElement)")
        expect(mark).to_have_attribute("aria-pressed", "false")
        assert page.evaluate("key => localStorage.getItem(key)", key) is None

        # Native history restores the reading position reached after Tab
        # (which can be below the heading on short screens).
        after_tab_y = page.evaluate("scrollY")
        page.go_back()
        expect(page).to_have_url(url + "#chapters")
        expect(outline_first).to_be_visible()
        page.go_forward()
        expect(page).to_have_url(url + "#" + first)
        page.wait_for_function("expected => Math.abs(scrollY-expected)<3", arg=after_tab_y)
        expect(mark).to_have_attribute("aria-pressed", "false")

        page.evaluate("value=>{location.hash=value;}", second)
        second_title = page.locator(f"#{second} > h2")
        expect(second_title).to_be_in_viewport()
        expect(second_title).not_to_have_attribute("data-reader-focus", "")
        expect(second_title).not_to_be_focused()
    assert not blocked and not errors, (blocked, errors)
    print(f"{course} {width}×{height}: title keyboard focus, native touch/pointer/cold link, Tab and Back/Forward", flush=True)


def loading_reader(browser):
    blocked, held, errors = [], [], []
    with browser.new_context(viewport={"width": 390, "height": 840}) as ctx:
        hook(ctx, blocked, held)
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        url = base.ORIGIN + "/track.html?course=dva"
        page.goto(url + "#glossary")
        for _ in range(140):
            if held:
                break
            page.wait_for_timeout(15)
        assert len(held) == 1
        expect(page.get_by_role("searchbox", name="搜索术语")).to_be_visible()
        chapter = "section-dva-lesson-1"
        # The existing Continue Reading control is another deliberate
        # keyboard entry to the same chapter, not a cold hash navigation.
        next_unread = page.locator(f'.reader-progress a[href="#{chapter}"]')
        next_unread.press("Enter")
        title = page.locator(f"#{chapter} > h2")
        expect(title).to_be_focused()
        expect(title).to_be_in_viewport()
        y = title.bounding_box()["y"]
        base.intercept(held.pop(), blocked)
        expect(page.locator("#resources ol li")).to_have_count(5)
        settle(page)
        expect(title).to_be_focused()
        assert abs(title.bounding_box()["y"] - y) < 2
        expect(page).to_have_url(url + "#" + chapter)
    assert not blocked and not errors, (blocked, errors)
    print("Late resources don't pull focus or scroll away from the deliberately opened chapter", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for case in CASES:
            run(browser, *case)
        loading_reader(browser)
