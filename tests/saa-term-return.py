"""Keep keyboard/phone learners at the linked term and return to the exact prose."""
import importlib.util
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("reader", Path(__file__).with_name("study-chapter-loop.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
base = reader.base
RETURN = "回到刚才的阅读位置"


def run(browser, width, height, scale, theme, keyboard):
    ignored, errors = [], []
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme,
                             is_mobile=width < 600, has_touch=width < 600) as ctx:
        reader.hook(ctx, ignored)
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
          document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        path = base.ORIGIN + "/saa.html"
        chapter = "#network" if keyboard else "#recovery-workshop"
        term_hash = "#term-dns" if keyboard else "#term-rpo"
        code = "DNS" if keyboard else "RPO"
        page.goto(path + chapter)
        origin = page.locator(f'{chapter} a.term-ref[href="{term_hash}"]').first
        term = page.locator(term_hash)
        backlink = term.get_by_role("link", name=RETURN, exact=True)
        all_backlinks = page.get_by_role("link", name=RETURN, exact=True)
        heading = page.locator(chapter).locator(":scope > h2")
        expect(heading).to_be_in_viewport()
        expect(all_backlinks).to_have_count(0)
        # Any actual reading/quiz state stays separate from this fleeting navigation.
        read_state = """() => JSON.stringify(Object.entries(localStorage)
          .filter(([key])=>!key.includes('last-chapter')).sort())"""
        before = page.evaluate(read_state)

        def activate(anchor):
            if keyboard:
                anchor.press("Enter")
            elif width < 600:
                anchor.tap()
            else:
                anchor.click()

        def linked_term():
            activate(origin)
            expect(page).to_have_url(path + term_hash)
            expect(term.get_by_role("term").first).to_have_text(code)
            if keyboard:
                expect(term).to_be_focused()
                expect(term).to_have_accessible_name(code)
                assert term.evaluate("e=>e.matches(':focus-visible')")
                y = page.evaluate("scrollY")
                page.keyboard.press("Tab")
                expect(backlink).to_be_focused()
                assert abs(page.evaluate("scrollY") - y) < height
            else:
                expect(term).not_to_be_focused()
                assert term.get_attribute("tabindex") is None
            expect(backlink).to_have_attribute("href", chapter)
            expect(all_backlinks).to_have_count(1)
            expect(page.locator('[data-view="glossary"]')).to_have_attribute("aria-current", "page")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        linked_term()
        activate(backlink)
        expect(page).to_have_url(path + chapter)
        expect(origin).to_be_in_viewport(ratio=.95)
        if keyboard:
            expect(origin).to_be_focused()
        else:
            expect(origin).not_to_be_focused()
        expect(all_backlinks).to_have_count(0)
        expect(term).not_to_have_attribute("tabindex", "-1")

        # Existing search can hide the definition; a real in-page link still
        # reveals and focuses that precise item, not the footer or search input.
        page.locator('.reader-reference-nav a[href="#glossary"]').press("Enter")
        query = page.locator("#saa-term-query")
        query.fill("不存在的术语123")
        expect(term).to_be_hidden()
        page.go_back()
        expect(page).to_have_url(path + chapter)
        linked_term()
        expect(query).to_have_value("")
        page.go_back()
        expect(page).to_have_url(path + chapter)
        expect(all_backlinks).to_have_count(0)
        page.go_forward()
        expect(page).to_have_url(path + term_hash)
        expect(term).to_be_in_viewport()
        expect(all_backlinks).to_have_count(0)
        assert page.evaluate(read_state) == before

        # Cold bookmarks and reloads have no fabricated referring chapter.
        page.reload()
        expect(term).to_be_in_viewport()
        expect(all_backlinks).to_have_count(0)
        expect(term).not_to_have_attribute("tabindex", "-1")
        expect(page.locator('[data-view="glossary"]')).to_have_attribute("aria-current", "page")
        assert page.evaluate(read_state) == before

    assert not errors and not [req for req in ignored if req[0] != "GET"], (ignored, errors)
    print(f"SAA {width}×{height}, {scale}% {theme}, {'keyboard' if keyboard else 'pointer'}: "
          "exact term and prose, filtered/direct links, Back/Forward, detached context", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            for viewport in ((320, 667, 100, "dark", True), (390, 780, 200, "light", True),
                             (390, 780, 200, "dark", False), (1280, 850, 100, "light", True)):
                run(browser, *viewport)
