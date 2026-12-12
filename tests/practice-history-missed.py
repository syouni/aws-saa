"""Review one missed question without starting, grading or rewriting a new round."""
import importlib.util
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("fixture", Path(__file__).with_name("practice-ui-smoke.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


def grade(page, answers, miss=False):
    prompt = page.locator("#question-title").text_content()
    choices = page.locator("#choices input")
    correct = answers[prompt]
    selected = ([*correct[:-1], next(i for i in range(choices.count()) if i not in correct)]
                if miss else correct)
    for i in selected:
        choices.nth(i).check()
    page.locator("#next").click()
    expect(page.locator("#qa-answer-status")).to_have_text("答错了。" if miss else "答对了。")
    page.locator("#next").click()
    return prompt


def review(browser, track, width, height, theme):
    blocked, errors = [], []
    answers = fixture.fallback_answers(track)
    path = "/practice.html" if track == "saa" else "/track-practice.html?course=dva"
    url = fixture.ORIGIN + path
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme) as context:
        context.route("**/*", lambda route: fixture.intercept(route, blocked))
        context.add_init_script(fixture.GUEST_SDK)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        start = page.locator("#round-start")
        expect(start).to_have_text("开始 20 题")
        start.click()
        for number in range(1, 21):
            prompt = grade(page, answers, miss=number == 8)
            if number == 8:
                missed = prompt
        expect(page.locator("#round-score-value")).to_have_text("95%")

        state = "() => [location.href, history.length, JSON.stringify(localStorage)]"
        saved = page.evaluate(state)
        row = page.locator("#round-history-list > li > details").first
        all_link = page.get_by_role("link", name="回看本轮全部解析")
        wrong_link = page.get_by_role("link", name="回看本轮错题")
        wrong_link.press("Enter")
        expect(row).to_have_attribute("open", "")
        wrong = row.locator(".saa-review-group[data-outcome='wrong']")
        right = row.locator(".saa-review-group[data-outcome='right']")
        title = wrong.get_by_role("heading", name="错题 1")
        expect(title).to_be_focused()
        expect(title).to_be_in_viewport()
        filter_control = row.get_by_role("checkbox", name="只看错题")
        expect(filter_control).to_be_checked()
        expect(filter_control).to_have_attribute("aria-controls", right.get_attribute("id"))
        expect(right).to_be_hidden()
        expect(row.locator(".round-review > li:visible")).to_have_count(1)
        miss = wrong.locator("summary").first
        expect(miss).to_have_text("第 8 题 · 答错 · " + missed)
        page.keyboard.press("Tab")
        expect(miss).to_be_focused()
        page.keyboard.press("Enter")
        explanation = wrong.locator(".qa-explanation")
        expect(explanation).to_be_visible()
        reasons = explanation.locator(".qa-learning-jump")
        if reasons.count():
            reasons.press("Enter")
            expect(explanation.locator(".qa-beginner-professional > summary")).to_be_focused()
        expect(explanation.locator(".qa-choice").first).to_be_visible()

        # Changing the view keeps the opened explanation, date, score and saved data.
        filter_control.press("Space")
        expect(filter_control).not_to_be_checked()
        expect(filter_control).to_be_focused()
        expect(right).to_be_visible()
        expect(right.locator(".round-review > li")).to_have_count(19)
        expect(right.locator("summary").first).to_contain_text("第 1 题 · 答对")
        expect(explanation.locator(".qa-choice").first).to_be_visible()
        filter_control.press("Space")
        expect(right).to_be_hidden()
        all_link.press("Enter")
        expect(row.locator(":scope > summary")).to_be_focused()
        expect(right).to_be_visible()
        wrong_link.press("Enter")
        expect(right).to_be_hidden()
        expect(title).to_be_focused()
        assert page.evaluate(state) == saved
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        # Ordinary history works even when no answer was wrong; no empty view is offered.
        page.locator("#round-retry-wrong").click()
        expect(page.locator("#question-title")).to_have_text(missed)
        grade(page, answers, miss=True)
        expect(page.locator("#round-score-value")).to_have_text("0%")
        wrong_link.press("Enter")
        expect(row.get_by_role("heading", name="错题 1")).to_be_focused()
        expect(row.get_by_role("checkbox", name="只看错题")).to_have_count(0)
        expect(row.locator(".round-review > li:visible")).to_have_count(1)
        page.locator("#practice-wrong").click()
        expect(page.locator("#question-title")).to_have_text(missed)
        grade(page, answers)
        expect(page.locator("#round-score-value")).to_have_text("100%")
        expect(wrong_link).to_have_count(0)
        all_link.press("Enter")
        expect(row.locator(".saa-review-group[data-outcome='right']")).to_be_visible()
        expect(row.get_by_role("checkbox", name="只看错题")).to_have_count(0)
        expect(row.locator(".round-review > li:visible")).to_have_count(1)
    assert not blocked and not errors, (blocked, errors)
    print(f"{track} {width}×{height} {theme}: 19/20 can show 1 missed row, full review restored, 0% and 100% never offer empty modes", flush=True)


def sync_review(browser):
    blocked, errors = [], []
    with browser.new_context(viewport={"width": 390, "height": 795}) as context:
        context.route("**/*", lambda route: fixture.intercept(route, blocked))
        context.add_init_script(fixture.SIGNED_IN_SDK)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(fixture.ORIGIN + "/practice.html")
        status = page.locator("#round-history-status")

        def finish_read(records):
            page.wait_for_function("fixtureHistoryReads.length === 1")
            page.evaluate("records=>fixtureHistoryReads.shift()({data:records})", records)
            expect(status).to_have_text("成绩随账号同步。")

        first = {"question_id": "saa-v1-525", "selected": [1], "correct": False}
        second = {"question_id": "saa-v1-526", "selected": [0], "correct": True}
        record = {"round_id": "mixed-review", "completed_at": "2026-12-12T02:00:00Z",
                  "filter_mode": "all", "category": "all", "total_count": 2,
                  "correct_count": 1, "answers": [first, second]}
        finish_read([record])
        row = page.locator("details[data-round-id='mixed-review']")
        row.locator(":scope > summary").press("Enter")
        checkbox = row.get_by_role("checkbox", name="只看错题")
        checkbox.press("Space")
        right = row.locator(".saa-review-group[data-outcome='right']")
        expect(right).to_be_hidden()
        item = row.locator(".qa-history-item > summary:visible")
        item.press("Enter")
        explanation = row.locator(".qa-explanation")
        expect(explanation).to_be_visible()
        reasons = explanation.locator(".qa-learning-jump")
        if reasons.count():
            reasons.press("Enter")
            focus = explanation.locator(".qa-beginner-professional > summary")
        else:
            focus = item
        expect(focus).to_be_focused()

        page.evaluate("setTimeout(()=>window.dispatchEvent(new Event('online')), 0)")
        finish_read([{"round_id": "newer-read", "completed_at": "2026-12-12T03:00:00Z",
                      "filter_mode": "all", "category": "all", "total_count": 1,
                      "correct_count": 1, "answers": [second]}])
        expect(focus).to_be_focused()
        expect(checkbox).to_be_checked()
        expect(right).to_be_hidden()
        expect(explanation.locator(".qa-choice").first).to_be_visible()
        assert page.evaluate("fixtureWrites") == 0
    assert not blocked and not errors, (blocked, errors)
    print("Synthetic signed-in history: background sync preserves active explanation focus and wrong-only view; zero writes", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright, playwright.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        review(browser, "saa", 390, 795, "dark")
        review(browser, "dva", 1280, 795, "light")
        sync_review(browser)
