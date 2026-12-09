"""Offline browser regression for SAA's wrong-first history groups."""
import importlib.util
import os

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location(
    "practice_smoke", os.path.join(os.path.dirname(__file__), "practice-ui-smoke.py")
)
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)

ARCHIVE_ID = "saa-v1-998"
ARCHIVE_PROMPT = "跨账户权限与灾难恢复验证：" + "权限隔离与可用性要求。" * 12


def answer(correct, question_id="saa-v1-525"):
    return {"question_id": question_id, "selected": [0], "correct": correct}


def round_record(number, answers):
    return {
        "round_id": "fixture-round-" + str(number),
        "completed_at": f"2026-12-09T02:{number:02d}:00Z",
        "filter_mode": "all", "category": "all",
        "total_count": len(answers), "correct_count": sum(a["correct"] for a in answers),
        "answers": answers,
    }


def run(browser, width, theme):
    blocked, errors = [], []
    records = [
        round_record(1, [answer(False)]),
        round_record(2, [answer(True)]),
        round_record(3, [answer(True), answer(False, "fixture-missing-id"), answer(False, ARCHIVE_ID)]),
    ]

    def intercept(route):
        if route.request.url.startswith(fixtures.ORIGIN + "/qa-archive-saa.json?"):
            return route.fulfill(json=[{
                "id": ARCHIVE_ID, "prompt": ARCHIVE_PROMPT, "explanation": "合成旧题解析。",
                "choices": ["旧选项一，请确认权限。", "旧选项二，请确认可用性。"], "correct": [1],
            }])
        return fixtures.intercept(route, blocked)

    with browser.new_context(viewport={"width": width, "height": 840}, color_scheme=theme) as context:
        context.route("**/*", intercept)
        context.add_init_script(fixtures.SIGNED_IN_SDK)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(fixtures.ORIGIN + "/practice.html", wait_until="domcontentloaded")
        if theme == "dark":
            expect(page.locator("body")).to_have_attribute("data-study-dark", "")
        expect(page.locator("#round-start")).to_be_enabled()
        page.wait_for_function("fixtureHistoryReads.length === 1")
        page.evaluate("(data) => fixtureHistoryReads.shift()({data})", records)
        history = page.locator("#round-history-list > li > details")
        expect(history).to_have_count(3)

        mixed = history.nth(0)
        mixed.locator(":scope > summary").press("Enter")
        expect(mixed.get_by_role("heading", level=3)).to_have_text(["错题 2", "答对 1"])
        wrong = mixed.locator('[data-outcome="wrong"].saa-review-group')
        right = mixed.locator('[data-outcome="right"].saa-review-group')
        expect(wrong.locator(".round-review > li")).to_have_count(2)
        expect(wrong.locator(".round-review > li").first).to_have_text("第 2 题 · 答错 · 解析暂不可用。")
        archived = wrong.get_by_text("第 3 题 · 答错 · " + ARCHIVE_PROMPT, exact=True)
        expect(archived).to_be_visible()
        expect(right.locator(".round-review > li > details > summary")).to_contain_text("第 1 题 · 答对")
        if os.environ.get("HISTORY_QA_SCREENSHOTS"):
            mixed.screenshot(path=f"/tmp/study-r23-review-{width}.png")
        archived.press("Enter")
        expect(wrong.locator(".qa-explanation")).to_be_visible()
        expect(wrong.locator(".qa-explanation")).to_contain_text("合成旧题解析。")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "History overflows horizontally"

        for index, heading in [(1, "答对 1"), (2, "错题 1")]:
            item = history.nth(index)
            item.locator(":scope > summary").press("Enter")
            expect(item.get_by_role("heading", level=3)).to_have_text([heading])
        assert page.evaluate("fixtureWrites") == 0
    assert not errors, errors
    assert not blocked, blocked
    print(f"SAA history: groups, archive, missing context, and no overflow ({width}px {theme}, offline)")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE")) as browser:
            run(browser, 360, "dark")
            run(browser, 1280, "light")
