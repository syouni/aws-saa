"""Follow same-course references without losing an answer, history focus or draft."""
import importlib.util
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("reader", Path(__file__).with_name("study-site-ui.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
base = reader.base
seed = "\nlet n=11; Math.random=()=>((n=(Math.imul(n,1664525)+1013904223)>>>0)/4294967296);"
link_name = "查本考试缩写（新标签页，关闭后回到当前解析）"


def run(browser, course, width, theme, term):
    blocked, errors = [], []
    answers = base.fallback_answers(course)
    practice = "/practice.html" if course == "saa" else f"/track-practice.html?course={course}"
    reader_path = "/saa.html" if course == "saa" else f"/track.html?course={course}"
    with browser.new_context(viewport={"width": width, "height": 840}, color_scheme=theme,
                             has_touch=width < 600) as ctx:
        def route(request):
            url = urlsplit(request.request.url)
            if url.hostname == "cdn.jsdelivr.net" and url.path in reader.cdn_assets:
                name, content_type = reader.cdn_assets[url.path]
                return request.fulfill(path=reader.assets / name, content_type=content_type)
            return base.intercept(request, blocked)

        ctx.route("**/*", route)
        ctx.add_init_script(base.GUEST_SDK + seed)
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base.ORIGIN + practice)
        prompt = page.locator("#question-title")
        start, advance = page.locator("#round-start"), page.locator("#next")
        content = page.locator("#qa-answer-content")
        choices = page.locator("#choices input")
        snapshot = """() => ({
          url: location.href, scroll: scrollY,
          progress: document.getElementById('round-progress').value,
          store: JSON.stringify(Object.fromEntries(Object.entries(localStorage)
            .filter(([key]) => key.startsWith('saa-practice-v1:') || key.startsWith('study-lab:'))))
        })"""

        def reference(panel):
            expect(panel.locator(".qa-terms dt").filter(has_text=term).first).to_be_attached()
            link = panel.get_by_role("link", name=link_name)
            if panel.locator(".qa-beginner-professional").count():
                expect(link).to_be_hidden()
                panel.locator(".qa-beginner-professional > summary").press("Enter")
            expect(link).to_be_visible()
            assert link.get_attribute("href") == "." + reader_path + "#glossary"
            assert link.get_attribute("target") == "_blank"
            assert set(link.get_attribute("rel").split()) == {"noopener", "noreferrer"}
            assert link.bounding_box()["height"] >= 44
            link.focus()
            expect(link).to_be_focused()
            expect(link).to_be_in_viewport()
            # A keyboard-focused link should stay above any pinned answer pager.
            assert page.evaluate("""() => {
                const l = document.activeElement.getBoundingClientRect();
                const p = document.querySelector('.daily-pager');
                return getComputedStyle(p).position !== 'sticky' ||
                       !p.closest('#round-question').contains(document.activeElement) ||
                       l.bottom <= p.getBoundingClientRect().top;
            }""")
            original = page.evaluate(snapshot)
            with ctx.expect_page() as opened:
                link.press("Enter")
            popup = opened.value
            popup.on("pageerror", lambda error: errors.append(str(error)))
            expect(popup).to_have_url(base.ORIGIN + reader_path + "#glossary")
            dictionary = popup.get_by_role("searchbox", name="搜索术语")
            expect(dictionary).to_be_in_viewport()
            assert popup.evaluate("window.opener === null")
            dictionary.fill(term)
            expect(popup.locator("#term-" + term.lower())).to_be_visible()
            popup.close()
            expect(link).to_be_focused()
            # The Tab simulation may move the browser's scroll by subpixels,
            # but popup closure must not reset the answer or its scroll area.
            after = page.evaluate(snapshot)
            assert abs(original.pop("scroll") - after.pop("scroll")) <= 2
            assert original == after

        start.click()
        expect(page.get_by_role("link", name=link_name)).to_have_count(0)
        first_prompt = prompt.text_content()
        correct = answers[first_prompt]
        wrong = next(i for i in range(choices.count()) if i not in correct)
        picked = [*correct[:-1], wrong]
        for option in picked:
            choices.nth(option).check()
        expect(content.locator(".qa-course-glossary")).to_have_count(0)
        advance.click()
        expect(page.locator("#qa-answer-status")).to_have_text("答错了。")
        reference(content)
        advance.click()

        for index in range(2, 21):
            for option in answers[prompt.text_content()]:
                choices.nth(option).check()
            advance.click()
            expect(page.locator("#qa-answer-status")).to_have_text("答对了。")
            advance.click()
        expect(page.locator("#round-score-value")).to_have_text("95%")
        page.locator("#round-again").click()
        draft_prompt = prompt.text_content()
        choices.first.check()
        expect(content.locator(".qa-course-glossary")).to_have_count(0)
        page.locator("#round-history-link").click()
        row = page.locator("#round-history-list > li > details").first
        row.locator(":scope > summary").press("Enter")
        item = row.locator(".saa-review-group[data-outcome='wrong'] .qa-history-item")
        expect(item.locator("summary").first).to_contain_text(first_prompt)
        item.locator("summary").first.press("Enter")
        panel = item.locator(".qa-explanation")
        reference(panel)
        expect(item).to_have_attribute("open", "")
        expect(row.locator(":scope > summary strong")).to_have_text("95%")
        expect(choices.first).to_be_checked()
        page.reload()
        expect(prompt).to_have_text(draft_prompt)
        expect(choices.first).to_be_checked()
        expect(page.locator("#round-progress")).to_have_js_property("value", 0)
        expect(row.locator(":scope > summary strong")).to_have_text("95%")
    assert not blocked and not errors, (blocked, errors)
    print(f"{course} {width}px {theme}: actual glossary tab preserves answer, score, history focus, and saved draft", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        run(browser, "saa", 390, "dark", "S3")
        run(browser, "dva", 1280, "light", "IAM")
