"""Cumulative learner journey on a small phone, with local fixture responses only."""
import importlib.util
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("reader", Path(__file__).with_name("study-site-ui.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
base = reader.base

CASES = (
    ("saa", 320, 667, "dark", "network", "chapter-network", 0, "CloudFront", "VPC"),
    ("dva", 390, 780, "light", "dva-lesson-1", "development", 1, "仓库", "SQS"),
)
STORAGE_VIEW = """() => JSON.stringify(Object.entries(localStorage)
  .filter(([k])=>k.startsWith('saa-practice-v1:')||k.startsWith('study-lab:dva:v1:')).sort())"""


def journey(browser, track, width, height, theme, chapter_id, group, first_index, first_text, term):
    blocked, outbound, errors, held = [], [], [], []
    tutorial = "/saa.html" if track == "saa" else f"/track.html?course={track}"
    chapter_anchor = chapter_id if track == "saa" else "section-" + chapter_id
    answer = base.fallback_answers(track)
    with browser.new_context(viewport={"width": width, "height": height},
                             color_scheme=theme, has_touch=True) as ctx:
        def intercept(route):
            u = urlsplit(route.request.url)
            if u.hostname == "cdn.jsdelivr.net" and u.path in reader.cdn_assets:
                name, kind = reader.cdn_assets[u.path]
                return route.fulfill(path=reader.assets / name, content_type=kind)
            if u.hostname == "cdn.jsdelivr.net" and "supabase-js@2.120.0" in u.path:
                outbound.append(("offline-sdk-fixture", route.request.method))
                if not held:
                    held.append(route)
                    return
                return route.abort("failed")
            return base.intercept(route, blocked)

        ctx.route("**/*", intercept)
        # Readers and references can load a confirmed synthetic guest. The
        # practice and standalone account page both see the deliberately failed SDK.
        ctx.add_init_script(r"""if (/\/(?:saa|track)\.html$/.test(location.pathname)) {"""
                            + base.GUEST_SDK + "}")
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))

        def no_overflow():
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), page.url

        page.goto(base.ORIGIN + tutorial + "#chapters")
        outline = page.locator(".reader-outline")
        if not outline.evaluate("element=>element.open"):
            outline.locator(":scope > summary").press("Enter")
        link = outline.locator(f'a[href="#{chapter_anchor}"]')
        link.press("Enter")
        section = page.locator("#" + chapter_anchor)
        expect(section.locator(":scope > h2")).to_be_focused()
        lesson_url = page.url
        mark = section.get_by_role("button", name="标记这章已读")
        expect(mark).to_be_enabled()
        mark.press("Space")
        expect(section.get_by_role("button", name="已读 · 点此取消")).to_have_attribute("aria-pressed", "true")
        learn_key = "study-lab:read:v1:" + track
        original_marks = page.evaluate("key=>JSON.parse(localStorage.getItem(key))", learn_key)
        assert original_marks == [chapter_id]
        no_overflow()

        section.get_by_role("link", name=re.compile("^练这")).press("Enter")
        start, next_ = page.locator("#round-start"), page.locator("#next")
        for _ in range(120):
            if held:
                break
            page.wait_for_timeout(15)
        assert len(held) == 1, "Expected practice SDK request to be held before evaluating the guest fallback"
        expect(start).to_be_disabled()
        notice = page.locator("#practice-account-notice")
        expect(notice).to_be_hidden()
        held[0].abort("failed")
        expect(notice.get_by_role("status")).to_contain_text("登录状态未确认")
        expect(start).to_be_enabled()
        expect(page.locator("#catalog-type")).to_have_value(group)
        before = parse_qs(urlsplit(page.url).query)
        assert before["from"] == [chapter_id] and before["set"] == [group]
        count = int(re.fullmatch(r"开始 (\d+) 题", start.inner_text())[1])
        assert count >= 2
        page.evaluate("i=>{let n=0;Math.random=()=>n++===i?.00001:.9}", first_index)
        start.press("Enter")
        title = page.locator("#question-title")
        expect(title).to_be_focused()
        expect(title).to_contain_text(first_text)
        prompt = title.text_content()
        choices = page.locator("#choices input")
        expect(page.locator("#qa-answer-content .qa-course-glossary")).to_have_count(0)
        for i in range(count):
            correct = answer[title.text_content()]
            indices = correct
            if i == 0:
                indices = [*correct[:-1], next(j for j in range(choices.count()) if j not in correct)]
            for j in indices:
                choices.nth(j).check()
            next_.press("Enter")
            expect(page.locator("#saa-feedback-title")).to_be_focused()
            expect(page.locator("#qa-answer-status")).to_have_text("答错了。" if i == 0 else "答对了。")
            next_.press("Enter")
            if i < count-1:
                expect(title).to_be_focused()
        expect(page.locator("#round-result-title")).to_be_focused()
        expect(page.locator("#round-score-wrong")).to_have_text("1 题")
        score = page.locator("#round-score-value").inner_text()

        stored_result = page.evaluate(STORAGE_VIEW)
        page.get_by_role("link", name="回看本轮错题").press("Enter")
        history = page.locator("#round-history-list > li > details").first
        expect(history.get_by_role("heading", name="错题 1")).to_be_focused()
        expect(history.locator(".round-review > li:visible")).to_have_count(1)
        expect(history.get_by_role("checkbox", name="只看错题")).to_be_checked()
        page.keyboard.press("Tab")
        item = history.locator(".qa-history-item:visible")
        expect(item.locator("summary").first).to_be_focused()
        expect(item.locator("summary").first).to_contain_text(prompt)
        page.keyboard.press("Enter")
        panel = item.locator(".qa-explanation")
        expect(panel).to_be_visible()
        reasons = panel.locator(".qa-learning-jump")
        if reasons.count():
            reasons.press("Enter")
        reference = panel.locator(".qa-course-glossary")
        expect(reference).to_be_visible()
        with ctx.expect_page() as new_page:
            reference.press("Enter")
        popup = new_page.value
        popup.on("pageerror", lambda error: errors.append(str(error)))
        expect(popup).to_have_url(base.ORIGIN + tutorial + "#glossary")
        expect(popup.get_by_role("searchbox", name="搜索术语")).to_be_in_viewport()
        popup.get_by_role("searchbox", name="搜索术语").fill(term)
        expect(popup.locator("#term-" + term.lower())).to_be_visible()
        assert popup.evaluate("window.opener === null")
        popup.close()
        expect(reference).to_be_focused()
        assert page.evaluate(STORAGE_VIEW) == stored_result

        page.locator("#round-retry-wrong").press("Enter")
        expect(title).to_have_text(prompt)
        expect(title).to_be_focused()
        choices.first.check()
        pending_path = urlsplit(page.url)
        return_to = pending_path.path + "?" + pending_path.query
        assert parse_qs(pending_path.query) == {
            **before, "range": ["wrong"]
        }, page.url
        account_link = notice.get_by_role("link", name="检查账号")
        expect(account_link).to_be_visible()
        account_link.tap()
        expect(page).to_have_url(re.compile(r"/account\.html\?return="))
        back = page.get_by_role("link", name="返回刚才的练习")
        expect(back).to_have_attribute("href", base.ORIGIN + return_to)
        back.press("Enter")
        expect(page).to_have_url(base.ORIGIN + return_to)
        expect(title).to_have_text(prompt)
        expect(choices.first).to_be_checked()
        expect(page.locator("#round-progress")).to_have_js_property("value", 0)
        expect(history.locator(":scope > summary strong")).to_have_text(score)
        expect(notice).to_be_visible()
        start.press("Enter")
        expect(title).to_be_focused()
        no_overflow()

        # Return to the same read chapter from a graded retry. Preserve
        # native radio behavior: only a checkbox can be unchecked directly.
        if choices.first.get_attribute("type") == "checkbox" and 0 not in answer[prompt]:
            choices.first.uncheck()
        for i in answer[prompt]:
            choices.nth(i).check()
        next_.press("Enter")
        expect(page.locator("#qa-answer-status")).to_have_text("答对了。")
        page.locator("#answer-chapter-back").press("Enter")
        expect(page).to_have_url(lesson_url)
        expect(section.get_by_role("button", name="已读 · 点此取消")).to_have_attribute("aria-pressed", "true")
        assert page.evaluate("key=>JSON.parse(localStorage.getItem(key))", learn_key) == original_marks
        assert len(outbound) >= 2 and all(method == "GET" for _, method in outbound)
    assert not blocked and not errors, (blocked, errors)
    print(f"{track} {width}×{height} {theme}: full lesson→practice→wrong-only→glossary→account→draft→lesson path, {count} questions, zero writes", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for case in CASES:
            journey(browser, *case)
