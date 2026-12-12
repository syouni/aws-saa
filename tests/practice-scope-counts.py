"""Keep question scope counts immediate and distinguish prior misses from result misses."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("smoke", Path(__file__).with_name("practice-ui-smoke.py"))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

scopes = {
    "saa": ("/practice.html?set=chapter-network&from=network", "chapter-network"),
    "dva": ("/track-practice.html?course=dva&set=development&from=dva-lesson-1", "development"),
    "sap": ("/track-practice.html?course=sap&set=cloud&from=hybrid", "cloud"),
}


def run(browser, slug, width, height, font, online=False):
    blocked, errors = [], []
    path, group = scopes[slug]
    answers = base.fallback_answers(slug)
    remote = json.loads((base.ROOT / f"track-{slug}.json").read_text(encoding="utf-8"))["questions"] if online else None

    with browser.new_context(viewport={"width": width, "height": height}, color_scheme="dark") as ctx:
        def intercept(route):
            u = urlsplit(route.request.url)
            if online and u.hostname and u.hostname.endswith(".supabase.co") and u.path == "/rest/v1/study_cert_questions":
                cors = {"Access-Control-Allow-Origin": base.ORIGIN, "Access-Control-Allow-Headers": "apikey,content-type,authorization",
                        "Access-Control-Allow-Methods": "GET, OPTIONS"}
                if route.request.method == "OPTIONS":
                    return route.fulfill(status=204, headers=cors)
                if route.request.method == "GET":
                    return route.fulfill(status=200, headers=cors, json=remote)
            return base.intercept(route, blocked)

        ctx.route("**/*", intercept)
        ctx.add_init_script(base.GUEST_SDK + "; Math.random=()=>0.824;")
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded', () =>
          document.documentElement.style.setProperty('font-size','{font}%','important'));""")
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base.ORIGIN + path)
        title = page.locator("#question-title")
        next_ = page.locator("#next")
        choice = page.locator("#choices input")
        start = page.locator("#round-start")
        eligible = page.locator("#saa-eligible-count")
        filter_ = page.locator("#filter")
        scope = page.locator("#catalog-type")
        result_wrong = page.locator("#round-retry-wrong")
        expect(start).to_be_enabled()
        expect(scope).to_have_value(group)
        expect(page.locator("#practice-wrong")).to_be_disabled()
        expect(result_wrong).to_be_hidden()

        def grade(wrong=False):
            prompt, current = title.text_content(), page.locator("#counter").text_content()
            selected = answers[prompt]
            if wrong:
                selected = [next(i for i in range(choice.count()) if i not in selected), *selected[1:]]
            for index in selected:
                choice.nth(index).check()
            next_.press("Enter")
            expect(page.locator("#qa-answer-status")).to_have_text("答错了。" if wrong else "答对了。")
            expect(page.locator("#saa-feedback-title")).to_be_focused()
            expect(title).to_have_text(prompt)
            expect(page.locator("#counter")).to_have_text(current)
            expect(choice.nth(selected[0])).to_be_disabled()
            return prompt

        start.press("Enter")
        all_count = eligible.text_content()
        old_miss = grade(True)
        expect(eligible).to_have_text(all_count)
        expect(page.locator("#practice-wrong")).to_have_text("错题练习（1）")

        filter_.select_option("unanswered")
        expect(start).to_be_enabled()
        remaining = int(start.text_content().split()[1])
        assert 1 < remaining < 20, remaining
        prefix = "符合条件" if online else "备用题中符合条件"
        expect(eligible).to_have_text(f"{prefix} {remaining} 题")
        start.press("Enter")
        for left in range(remaining - 1, -1, -1):
            grade(False)
            # No press of Next is needed to make the bank count match the saved attempt.
            expect(eligible).to_have_text(f"{prefix} {left} 题")
            expect(filter_).to_have_accessible_description(f"{prefix} {left} 题")
            expect(scope).to_have_accessible_description(f"{prefix} {left} 题")
            expect(page.locator("#practice-filter-summary")).to_contain_text("未做")
            expect(scope).to_have_value(group)
            next_.press("Enter")

        expect(page.locator("#round-score-value")).to_have_text("100%")
        expect(page.locator("#round-score-wrong")).to_have_text("0 题")
        expect(page.locator("#round-result-history-wrong")).to_be_hidden()
        retry = page.get_by_role("button", name="练本范围错题（1）", exact=True)
        expect(retry).to_be_visible()
        assert retry.evaluate("e=>{const r=e.getBoundingClientRect();return r.left>=0 && r.right<=innerWidth}")
        retry.press("Enter")
        expect(title).to_have_text(old_miss)
        expect(title).to_be_focused()
        expect(scope).to_have_value(group)
        expect(filter_).to_have_value("wrong")
        assert parse_qs(urlsplit(page.url).query)["range"] == ["wrong"]
        expect(eligible).to_have_text(f"{prefix} 1 题")
        grade(False)
        expect(eligible).to_have_text(f"{prefix} 0 题")
        next_.press("Enter")
        expect(result_wrong).to_be_hidden()
        expect(page.locator("#practice-wrong")).to_be_disabled()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    assert not errors and not [req for req in blocked if req[0] != "GET"], (blocked, errors)
    print(f"{slug} {width}×{height}, {font}% text, {'online fixture' if online else 'backup'}: "+
          "empty → fresh wrong → unanswered live counts → 100% with older scope miss → corrected wrong live count", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            for viewport in (("saa", 320, 667, 100), ("dva", 390, 780, 200), ("sap", 1280, 850, 100, True)):
                run(browser, *viewport)
