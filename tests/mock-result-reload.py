"""Fixed mock result continuity after reload, using a synthetic catalog only."""
import importlib.util
import json
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("smoke", Path(__file__).with_name("practice-ui-smoke.py"))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
URL = base.ORIGIN + "/mock.html"
STORAGE = "aws-saa-exam-mock-v1"
PLAN = json.loads((base.ROOT / "mock-paper-plan.json").read_text(encoding="utf-8"))
SIZES = (20, 17, 15, 13)
CORS = {
    "Access-Control-Allow-Origin": base.ORIGIN,
    "Access-Control-Allow-Headers": "apikey,content-type",
    "Access-Control-Allow-Methods": "GET, OPTIONS",
}


def question(paper, index, qid, domain):
    return dict(id=qid, domain=domain, category="scenario", is_published=True,
                prompt=f"第 {paper} 套的练习题 {index + 1}", explanation="合成解析",
                saa_catalog_options=[
                    {"position": opt, "label": str(opt), "is_correct": opt == 0}
                    for opt in range(4)
                ])


def run(browser, width, height, color):
    blocked, reads, errors = [], [], []
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme=color) as ctx:
        def mock_catalog(route):
            request = route.request
            url = urlsplit(request.url)
            if url.hostname and url.hostname.endswith(".supabase.co") and url.path == "/rest/v1/saa_catalog_questions":
                if request.method == "OPTIONS":
                    return route.fulfill(status=204, headers=CORS)
                if request.method == "GET":
                    ids = parse_qs(url.query)["id"][0][4:-1].split(",")
                    paper = next(p["id"] for p in PLAN["papers"] if p["ids"] == ids)
                    reads.append(paper)
                    domains = [d for d, n in enumerate(SIZES, 1) for _ in range(n)]
                    rows = [question(paper, i, qid, domain) for i, (qid, domain) in enumerate(zip(ids, domains))]
                    return route.fulfill(status=200, headers=CORS, json=rows)
            return base.intercept(route, blocked)

        ctx.route("**/*", mock_catalog)
        page = ctx.new_page()
        page.set_default_timeout(5000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL + "?fixture=keep")

        def begin(number):
            page.locator(f"#paper-start-{number}").click()
            expect(page.locator("#exam-title")).to_have_text(f"第 {number} 套")
            expect(page.locator("#question")).to_be_focused()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        def outcome(number, right):
            expect(page.locator("#result-title")).to_contain_text(f"第 {number} 套 · 答对 {right} / 65")
            expect(page).to_have_url(re.compile(fr"\bresult={number}\b"))

        def submit(answered):
            page.locator("#open-submit").click()
            expect(page.locator("#submit-text")).to_contain_text(f"已答 {answered} / 65")
            page.get_by_role("button", name="确认交卷").click()
            expect(page.locator("#result-title")).to_be_focused()

        begin(1)
        page.locator("#option-list label").first.click()
        page.locator("#flag").click()
        page.locator("#next").click()
        deadline = page.evaluate("key => JSON.parse(localStorage.getItem(key)).current.deadline", STORAGE)
        page.reload()
        expect(page.locator("#position")).to_contain_text("第 2 / 65")
        assert page.evaluate("key => JSON.parse(localStorage.getItem(key)).current.deadline", STORAGE) == deadline
        assert reads == [1], reads
        page.locator("#open-navigator").click()
        expect(page.locator("#nav-title")).to_be_focused()
        page.locator("#navigator button").first.click()
        expect(page.locator("#flag")).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#option-list input").first).to_be_checked()
        submit(1)
        expect(page.locator("#result-title")).to_contain_text("第 1 套 · 答对 1 / 65")
        page.reload()
        outcome(1, 1)
        assert reads == [1], reads
        page.locator("#review summary").first.click()
        expect(page.locator(".mock-review-explanation").first).to_contain_text("你的答案")
        page.locator("#return-intro").click()
        expect(page.locator("#paper-start-1")).to_be_focused()
        expect(page).to_have_url(URL + "?fixture=keep")
        page.reload()
        expect(page.locator("#intro")).to_be_visible()
        begin(2)
        submit(0)
        outcome(2, 0)
        page.goto(URL + "?result=1")
        outcome(1, 1)
        assert reads == [1, 2], reads
        page.goto(URL + "?result=10")
        expect(page.locator("#intro")).to_be_visible()
        expect(page).to_have_url(URL)
        page.goto(URL + "?result=not-a-paper#study-main")
        expect(page.locator("#intro")).to_be_visible()
        expect(page).to_have_url(URL + "#study-main")
        expect(page.locator("#history li")).to_have_count(2)
        page.get_by_role("button", name="查看第 2 套最近解析").click()
        outcome(2, 0)
        page.locator("#return-intro").click()
        begin(3)
        page.clock.install()
        page.clock.fast_forward(130 * 60 * 1000 + 1000)
        expect(page.locator("#result-meta")).to_contain_text("时间到，已自动交卷")
        page.reload()
        outcome(3, 0)
        expect(page.locator("#result-meta")).to_contain_text("时间到，已自动交卷")
    assert not blocked, blocked
    assert not errors, errors
    print(f"Fixed mock results, reload, links, score, flag and timer passed ({width}x{height}, {color})")


if __name__ == "__main__":
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get("BROWSER_EXECUTABLE")) as browser:
            for size in ((390, 840, "dark"), (740, 350, "dark"), (1280, 850, "light")):
                run(browser, *size)
