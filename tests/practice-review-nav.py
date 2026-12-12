"""Exercise question ⇄ feedback navigation in isolated offline guest rounds."""
import importlib.util
import os
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("fixture", Path(__file__).with_name("practice-ui-smoke.py"))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def run(browser, track, width, mode):
    blocked, errors = [], []
    answers = base.fallback_answers(track)
    path = "/practice.html" if track == "saa" else f"/track-practice.html?course={track}"
    with browser.new_context(viewport={"width": width, "height": 840}, color_scheme=mode) as ctx:
        ctx.route("**/*", lambda route: base.intercept(route, blocked))
        ctx.add_init_script(base.GUEST_SDK + "\nMath.random=()=>0.824;")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base.ORIGIN + path)
        page.locator("#round-start").click()
        title = page.locator("#question-title")
        to_answer = page.locator("#back-to-answer")
        expect(to_answer).to_be_hidden()
        prompt = title.text_content()
        correct = answers[prompt]
        choices = page.locator("#choices input")
        wrong = next(i for i in range(choices.count()) if i not in correct)
        picked = sorted([wrong] + correct[1:])
        for i in picked:
            choices.nth(i).check()
        page.locator("#next").click()
        expect(page.locator("#qa-answer-status")).to_have_text("答错了。")
        def letters(selected):
            return "、".join(chr(65 + n) for n in selected)

        expect(page.locator("#answer-comparison")).to_contain_text("你选了 " + letters(picked))
        shortcut = page.locator("#jump-to-reasons")
        if track == "saa":
            expect(shortcut).to_be_visible()
            expect(page.locator("#answer-comparison strong")).to_have_text("正确答案 " + letters(correct))
        else:
            expect(shortcut).to_be_visible()
            expect(shortcut).to_have_text("选项对错 ↓")
            expect(shortcut).to_have_attribute("aria-controls", "active-choice-review")
            assert shortcut.get_attribute("aria-expanded") is None
            expect(page.locator("#qa-answer-content .qa-overview")).to_contain_text("正确答案：" + letters(correct))
        for selector in ("#answer-comparison", "#next"):
            expect(page.locator(selector)).to_be_in_viewport(ratio=1)
        state = "() => [location.href, history.length, JSON.stringify(localStorage)]"
        before = page.evaluate(state)
        page.locator("#back-to-question").press("Enter")
        expect(title).to_be_focused()
        expect(title).to_have_text(prompt)
        expect(page.locator("#choices .answer[data-grade=wrong] .saa-option-grade")).to_have_text("选错了")
        expect(page.locator("#choices .answer[data-grade=missed] .saa-option-grade")).to_have_text("正确选项 · 未选")
        page.keyboard.press("Tab")
        expect(to_answer).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#saa-feedback-title")).to_be_focused()
        if track == "saa":
            shortcut.press("Enter")
            details = page.locator("#feedback .qa-beginner-professional")
            expect(details.locator("summary")).to_be_focused()
            expect(details.locator(".qa-choice").first).to_be_visible()
        else:
            shortcut.press("Enter")
            expect(page.locator("#active-choice-review-title")).to_be_focused()
            expect(page.locator("#active-choice-review-title")).to_be_in_viewport()
            expect(page.locator("#active-choice-review > li")).to_have_count(choices.count())
        assert page.evaluate(state) == before
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#next").click()
        expect(page.locator("#counter")).to_contain_text("第 2 / 20")
        expect(to_answer).to_be_hidden()
        expect(page.locator("#feedback")).to_be_hidden()
        page.locator("#previous").click()
        expect(title).to_have_text(prompt)
        expect(to_answer).to_be_visible()
        expect(page.locator("#round-progress")).to_have_js_property("value", 1)
    assert not errors and not blocked, (errors, blocked)
    print(track, width, mode, "answer comparison, keyboard return, disclosure and navigation passed")


if __name__ == "__main__":
    with sync_playwright() as p, p.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE")) as browser:
        for track in ("saa", "dva", "sap", "dop"):
            for size, theme in ((390, "dark"), (1280, "light")):
                run(browser, track, size, theme)
