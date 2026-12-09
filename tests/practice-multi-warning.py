"""Keep a rejected extra SAA choice visible without taking keyboard focus."""
import importlib.util
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location(
    "smoke", Path(__file__).with_name("practice-ui-smoke.py")
)
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


def run(browser, width, height, font, inline_warning):
    blocked, errors = [], []
    answers = fixture.fallback_answers("saa")
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme="dark") as ctx:
        ctx.route("**/*", lambda route: fixture.intercept(route, blocked))
        ctx.add_init_script(fixture.GUEST_SDK)
        page = ctx.new_page()
        page.set_default_timeout(6500)
        page.on("pageerror",lambda error: errors.append(str(error)))
        page.goto(fixture.ORIGIN + "/practice.html")
        page.evaluate("(font) => document.documentElement.style.fontSize=font", font)
        page.locator("#round-start").click()
        checks = page.locator('input[name=choice][type=checkbox]')
        for _ in range(20):
            if checks.count():
                break
            for i in answers[page.locator("#question-title").text_content()]:
                page.locator('input[name=choice]').nth(i).check()
            page.locator("#next").click()
            page.locator("#next").click()
        expect(checks).to_have_count(5)
        checks.nth(3).check()
        checks.nth(4).check()
        first = checks.first
        first.focus()
        first.press("Space")
        expect(first).not_to_be_checked()
        expect(first).to_be_focused()
        expect(checks.nth(3)).to_be_checked()
        expect(checks.nth(4)).to_be_checked()
        warning = page.locator('[role=alert]#round-warning')
        expect(warning).to_have_count(1)
        expect(warning).to_contain_text('最多选 2 项')
        box = warning.bounding_box()
        assert box and box['y'] >= -1 and box['y']+box['height'] <= height+1, box
        target = '#choices > #round-warning' if inline_warning else '.daily-pager > #round-warning'
        expect(page.locator(target)).to_have_count(1)
        checks.nth(4).uncheck()
        expect(page.locator('.daily-pager > #round-warning')).to_be_empty()
        first.check()
        expect(page.locator('#answer-selection')).to_have_text('已选 2 / 2 项')
        page.locator('#next').click()
        expect(page.locator('#saa-feedback-title')).to_be_focused()
        expect(page.locator('#round-warning')).to_be_empty()
    assert not blocked and not errors, (blocked, errors)
    print(f"Over-limit: visible single alert, focus and valid selections preserved ({width}x{height}, {font})")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE")) as browser:
            run(browser, 600, 320, "200%", True)
            run(browser, 390, 844, "100%", False)
            run(browser, 1280, 840, "100%", True)
