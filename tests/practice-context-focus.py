"""Practice setup and review regressions using only the frozen public catalog."""
import importlib.util
import os
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("qa", Path(__file__).with_name("qa-decision-browser.py"))
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)
base = qa.base


def setup_page(context):
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(6000)
    return page, errors


def short_opening(browser, width, online):
    blocked = []
    with browser.new_context(viewport={"width": width, "height": 667}) as context:
        if online:
            rows = qa.data("saa")
            # Exercise the optional quick action even with an older fixture
            # whose rows predate the reviewed column.
            rows[0]["exam_style_reviewed"] = True
            qa.route_catalog(context, rows, "saa", blocked)
        else:
            context.route("**/*", lambda route: base.intercept(route, blocked))
            context.add_init_script(base.GUEST_SDK)
        page, errors = setup_page(context)
        page.goto(base.ORIGIN + "/practice.html")
        start = page.locator("#round-start")
        expect(start).to_be_enabled()
        scope = page.locator("#practice-scope")
        expect(scope).not_to_have_attribute("open", "")
        expect(page.locator("#practice-filter-summary")).to_be_hidden()
        expect(page.locator("#catalog-status")).to_contain_text("513 道原创题" if online else "本地基础题")
        expect(page.locator("#saa-eligible-count")).to_contain_text("符合条件 513 题" if online else "备用题中符合条件")
        assert page.locator("#saa-offline-notice").is_visible() != online
        assert start.evaluate("""element => {
          const r = element.getBoundingClientRect();
          return r.top >= 0 && r.bottom <= innerHeight && r.height >= 44;
        }"""), start.bounding_box()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print(f"SAA {width}×667 {'online catalog fixture' if online else 'offline'}: start at {start.bounding_box()['y']:.0f}px", flush=True)
        if online:
            scope.locator("summary").click()
            page.locator("#qa-reviewed-start").click()
            expect(page.locator("#catalog-type")).to_have_value("exam-reviewed")
            expect(page.locator("#question-title")).to_be_visible()
    assert not blocked and not errors, (blocked, errors)


def closed_scope(browser):
    blocked = []
    with browser.new_context(viewport={"width": 390, "height": 805}, color_scheme="dark") as context:
        context.route("**/*", lambda route: base.intercept(route, blocked))
        context.add_init_script(base.GUEST_SDK)
        page, errors = setup_page(context)
        path = "/track-practice.html?course=dva&set=development&from=dva-lesson-1"
        page.goto(base.ORIGIN + path)
        start = page.locator("#round-start")
        expect(start).to_be_enabled()
        scope = page.locator("#practice-scope")
        expect(scope).to_have_attribute("open", "")
        scope.locator("summary").click()
        expect(scope).not_to_have_attribute("open", "")
        expect(page.locator("#practice-filter-summary")).to_have_text("使用 AWS 服务进行开发")
        start.click()
        expect(scope).not_to_have_attribute("open", "")
        prompt = page.locator("#question-title").text_content()
        for index in base.fallback_answers("dva")[prompt]:
            page.locator("#choices input").nth(index).check()
        page.locator("#next").click()
        expect(page.locator("#qa-answer-status")).to_have_text("答对了。")
        expect(scope).not_to_have_attribute("open", "")
        expect(page.locator("#answer-chapter-back")).to_have_attribute("href", "./track.html?course=dva#section-dva-lesson-1")
        page.locator("#next").click()
        expect(page.locator("#counter")).to_contain_text("第 2 /")
        expect(scope).not_to_have_attribute("open", "")
        assert page.url == base.ORIGIN + path
        page.reload()
        expect(start).to_have_text("继续第 2 题")
        expect(page.locator("#counter")).to_contain_text("第 2 /")
    assert not blocked and not errors, (blocked, errors)
    print("DVA 390 dark: explicit filter collapse survives start, grade and next; chapter link and resume unchanged", flush=True)


def long_scope(browser):
    blocked = []
    with browser.new_context(viewport={"width": 320, "height": 780}) as context:
        qa.route_catalog(context, qa.data("dop"), "dop", blocked)
        page, errors = setup_page(context)
        page.goto(base.ORIGIN + "/track-practice.html?course=dop&set=guide-1-4&range=unanswered")
        scope = page.locator("#practice-scope")
        expect(scope).to_have_attribute("open", "")
        summary = scope.locator("summary")
        summary.click()
        applied = page.locator("#practice-filter-summary")
        expect(applied).to_have_text("1.4 为实例、容器和无服务器应用实施发布策略 · 未做")
        assert summary.evaluate("element => element.scrollWidth <= element.clientWidth")
        assert applied.evaluate("element => element.getClientRects().length > 1")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not blocked and not errors, (blocked, errors)
    print("DOP 320: long closed scope wraps with no horizontal page overflow", flush=True)


def late_choices(browser):
    blocked = []
    rows = qa.data("dva")
    target = next(i for i, q in enumerate(rows) if q["id"] == "dva-v1-566")
    with browser.new_context(viewport={"width": 390, "height": 805}) as context:
        qa.route_catalog(context, rows, "dva", blocked)
        # Force the first manifest attempt to fail. The second, made when the
        # answer renders, waits precisely until after the keyboard action.
        context.add_init_script("""(() => {
          const realFetch = window.fetch.bind(window);
          let requests = 0;
          window.fetch = (url, ...options) => {
            if (!String(url).includes('dva-plain-explanations.json')) return realFetch(url, ...options);
            if (++requests === 1) return Promise.resolve(new Response('{}', {status: 503}));
            return new Promise(resolve => {
              window.releaseEditorial = () => resolve(realFetch(url, ...options));
            });
          };
        })()""")
        page, errors = setup_page(context)
        engine_requests = []
        page.on("request", lambda request: engine_requests.append(request.url))
        page.goto(base.ORIGIN + "/track-practice.html?course=dva")
        expect(page.locator("#round-start")).to_be_enabled()
        for entry, asset in (("practice.html", "practice.js"), ("track-practice.html", "track-practice.js")):
            html = (base.ROOT / entry).read_text(encoding="utf-8")
            versions = re.findall(r'src="\./' + re.escape(asset) + r'\?v=([1-9][0-9]*)"', html)
            assert len(versions) == 1, (entry, asset, versions)
            assert engine_requests.count(f"{base.ORIGIN}/{asset}?v={versions[0]}") == 1, engine_requests
        page.evaluate("i=>{let n=0;Math.random=()=>n++===i?0.0001:0.95}", target)
        page.locator("#round-start").click()
        for index in rows[target]["correct"]:
            page.locator("#choices input").nth(index).check()
        page.locator("#next").click()
        expect(page.locator("#qa-answer-status")).to_have_text("答对了。")
        jump = page.locator("#jump-to-reasons")
        title = page.locator("#active-choice-review-title")
        expect(jump).to_have_text("逐项解析 ↓")
        expect(jump).to_have_attribute("aria-controls", "active-choice-review")
        assert jump.get_attribute("aria-expanded") is None
        jump.press("Enter")
        expect(title).to_be_focused()
        expect(title).to_be_in_viewport()
        page.evaluate("window.releaseEditorial()")
        detail = page.locator("#qa-answer-content .qa-beginner-professional")
        expect(detail).to_have_attribute("open", "")
        expect(title).to_be_focused()
        expect(detail.locator("li.qa-choice")).to_have_count(len(rows[target]["choices"]))
        expect(jump).to_have_attribute("aria-controls", detail.get_attribute("id"))
        expect(jump).to_have_attribute("aria-expanded", "true")
        page.locator("#next").click()
        expect(page.locator("#counter")).to_contain_text("第 2 /")
        expect(jump).to_be_hidden()
        assert jump.get_attribute("aria-controls") is None
        assert jump.get_attribute("aria-expanded") is None
    assert not blocked and not errors, (blocked, errors)
    print("DVA: keyboard reaches fallback options, late lesson retains focus, next question clears shortcut state", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright, playwright.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for size in (320, 390):
            for availability in (False, True):
                short_opening(browser, size, availability)
        closed_scope(browser)
        long_scope(browser)
        late_choices(browser)
