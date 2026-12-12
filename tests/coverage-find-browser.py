"""Find a real official task, preserve its practice scope, and return to its anchor."""
import importlib.util
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("fixture", Path(__file__).with_name("practice-ui-smoke.py"))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

CASES = (
    ("sap", 320, "dark", 21, "运营卓越与自动化", 4, "５．４", "guide-5-4", "审批"),
    ("dop", 390, "light", 19, "安全性与合规性", 3, "６－３", "guide-6-3", "CloudTrail"),
    ("saa", 1280, "light", 14, "成本优化架构", 4, "3.3", "guide-3-3", "高性能"),
    ("dva", 390, "dark", 12, "故障排除和优化", 3, "４.３", "guide-4-3", "定位瓶颈"),
)


def coverage_path(course):
    return "/saa-coverage.html" if course == "saa" else f"/track-coverage.html?course={course}"


def find(browser, course, width, theme, total, domain_name, domains_count, pasted_number, task_id, keyword):
    blocked, errors = [], []
    with browser.new_context(viewport={"width": width, "height": 780}, color_scheme=theme,
                             has_touch=width < 600) as context:
        context.add_init_script(base.GUEST_SDK)
        context.route("**/*", lambda route: base.intercept(route, blocked))
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        url = base.ORIGIN + coverage_path(course)
        page.goto(url)
        form = page.get_by_role("search")
        query = form.get_by_role("searchbox", name="找考纲任务")
        clear = form.get_by_role("button", name="清除")
        status = page.locator("#coverage-find-count")
        rows = page.locator("#coverage-domains .task:visible")
        target = page.locator("#" + task_id)
        expect(query).to_be_in_viewport(ratio=1)
        expect(clear).to_be_disabled()
        expect(status).to_have_text(f"全部 {total} 项任务")
        expect(rows).to_have_count(total)
        assert query.bounding_box()["height"] >= 44 and clear.bounding_box()["height"] >= 44
        original_first_screen_y = query.bounding_box()["y"]
        expect(page.get_by_role("link", name="核对 AWS 官方考试指南")).to_have_attribute(
            "href", re.compile(r"^https://docs\.aws\.amazon\.com/"))
        disclaimer = "不是正式考试题" if course == "saa" else "有代表题并不等于穷尽"
        expect(page.locator(".coverage-mast")).to_contain_text(disclaimer)

        query.fill(domain_name)
        expect(page.locator(".domain:visible")).to_have_count(1)
        expect(rows).to_have_count(domains_count)
        expect(status).to_contain_text(f"{domains_count} / {total} 项任务")
        expect(page.locator(".domain:visible > h2")).to_contain_text(domain_name)
        query.fill(keyword)
        assert rows.count() >= 1

        query.fill("不存在的考纲任务123")
        expect(rows).to_have_count(0)
        expect(status).to_have_text("没找到任务。试试任务编号或更短的关键词。")
        query.press("Enter")
        assert page.url == url
        if width < 600:
            clear.tap()
        else:
            query.press("Tab")
            expect(clear).to_be_focused()
            clear.press("Enter")
        expect(query).to_be_focused()
        expect(query).to_have_value("")
        expect(rows).to_have_count(total)

        query.fill(pasted_number)
        expect(target).to_be_visible()
        expect(rows).to_have_count(1)
        expect(status).to_contain_text(f"1 / {total} 项任务")
        expect(target).to_be_in_viewport()
        query.press("Escape")
        expect(query).to_have_value("")
        expect(rows).to_have_count(total)
        query.fill(pasted_number)
        query.press("Enter")
        expect(page).to_have_url(url + "#" + task_id)
        expect(target).to_be_focused()
        expect(target).to_be_in_viewport()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        action = target.locator(".practice-link")
        link_query = parse_qs(urlsplit(action.get_attribute("href")).query)
        assert link_query["set"] == link_query["from"] == [task_id]
        page.keyboard.press("Tab")
        expect(action).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#catalog-type")).to_have_value(task_id)
        expect(page.locator("#chapter-back")).to_contain_text("返回考纲")
        page.locator("#chapter-back").click()
        expect(page).to_have_url(url + "#" + task_id)
        expect(target).to_be_focused()
        expect(rows).to_have_count(total)
        expect(query).to_have_value("")

        # When a different valid task is linked while search hides it, reveal
        # that exact item and restore the list instead of focusing a hidden row.
        query.fill(pasted_number)
        other_id = "guide-1-1"
        assert other_id != task_id
        page.evaluate("value => {location.hash=value;}", other_id)
        expect(page.locator("#" + other_id)).to_be_focused()
        expect(query).to_have_value("")
        expect(rows).to_have_count(total)
    assert not blocked and not errors, (blocked, errors)
    print(f"{course} {width}px {theme}: search visible at y={original_first_screen_y:.0f}, domain/keyword/result/clear and exact practice return", flush=True)


def cold_loading(browser, failure):
    blocked, held, errors = [], [], []
    with browser.new_context(viewport={"width": 390, "height": 780}) as context:
        def intercept(route):
            url = urlsplit(route.request.url)
            if url.path == "/qa-coverage-dop.json":
                held.append(route)
                return
            return base.intercept(route, blocked)

        context.route("**/*", intercept)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        url = base.ORIGIN + coverage_path("dop") + "#guide-6-3"
        page.goto(url, wait_until="domcontentloaded")
        for _ in range(150):
            if held:
                break
            page.wait_for_timeout(15)
        assert len(held) == 1
        expect(page.locator("#coverage-find")).to_be_hidden()
        expect(page.locator("#coverage-status")).to_have_text("正在载入考纲…")
        expect(page.locator("#guide-6-3")).to_have_count(0)
        waiting = held.pop()
        if failure:
            waiting.fulfill(status=503, json={"error": "deliberate fixture failure"})
            expect(page.locator("#coverage-status")).to_contain_text("暂未发布或未载入")
            expect(page.locator("#coverage-find")).to_be_hidden()
            expect(page.locator("#coverage-official")).to_be_visible()
            expect(page.locator("#coverage-practice")).to_be_visible()
        else:
            base.intercept(waiting, blocked)
            expect(page.locator("#guide-6-3")).to_be_in_viewport()
            expect(page.locator("#guide-6-3")).to_be_focused()
            expect(page.locator("#coverage-find")).to_be_visible()
            expect(page.locator("#coverage-find-count")).to_have_text("全部 19 项任务")
        expect(page).to_have_url(url)
    assert not blocked and not errors, (blocked, errors)
    print("DOP held crosswalk:", "failure keeps official links and hides search" if failure else "cold deep link retains exact target focus after load", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for case in CASES:
            find(browser, *case)
        cold_loading(browser, failure=False)
        cold_loading(browser, failure=True)
