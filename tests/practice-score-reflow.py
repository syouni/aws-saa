"""Offline SAA final scores must not cross into the detail column at text zoom."""
import importlib.util
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location(
    "practice_smoke", Path(__file__).with_name("practice-ui-smoke.py")
)
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


def run(browser, width, font, theme, stacked):
    blocked, errors = [], []
    answers = fixtures.fallback_answers("saa")
    with browser.new_context(viewport={"width": width, "height": 720}, color_scheme=theme) as ctx:
        ctx.route("**/*", lambda route: fixtures.intercept(route, blocked))
        ctx.add_init_script(fixtures.GUEST_SDK)
        page = ctx.new_page()
        page.set_default_timeout(6000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(fixtures.ORIGIN + "/practice.html")
        page.evaluate("(size) => document.documentElement.style.fontSize=size", font)
        page.locator("#round-start").click()
        for offset in range(20):
            expect(page.locator("#counter")).to_contain_text(f"第 {offset+1} / 20 题")
            prompt = page.locator("#question-title").text_content()
            for choice in answers[prompt]:
                page.locator("input[name=choice]").nth(choice).check()
            page.locator("#next").click()
            page.locator("#next").click()
        expect(page.locator("#round-score-value")).to_have_text("100%")
        view = page.evaluate("""() => {
          const score=document.getElementById('round-score-value');
          const details=document.querySelector('.saa-result-metrics dl').getBoundingClientRect();
          const range=document.createRange();
          range.selectNodeContents(score);
          const ink=range.getBoundingClientRect();
          return {scoreRight:ink.right, scoreBottom:ink.bottom, scoreBoxRight:score.getBoundingClientRect().right,
                  detailsTop:details.top, detailsLeft:details.left, scrollWidth:document.documentElement.scrollWidth};
        }""")
        assert view["scoreRight"] <= view["scoreBoxRight"] + 1, view
        if stacked:
            assert view["detailsTop"] >= view["scoreBottom"] - 1, view
        else:
            assert view["detailsLeft"] >= view["scoreRight"] - 1, view
        assert view["scrollWidth"] <= width, view
        if os.environ.get("SCORE_QA_SCREENSHOTS"):
            page.locator("#round-result").screenshot(path=f"/tmp/study-r25-score-{width}-{font.rstrip('%')}.png")
    assert not blocked and not errors, (blocked, errors)
    print(f"SAA scores: kept 100% in its own space, {width}px / {font} / {theme} (offline)")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE")) as browser:
            run(browser, 390, "200%", "dark", True)
            run(browser, 430, "200%", "light", True)
            run(browser, 390, "100%", "light", False)
            run(browser, 1280, "100%", "dark", False)
