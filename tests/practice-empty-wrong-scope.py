"""Describe the established whole-course shortcut accurately beside 0 local matches."""
import importlib.util
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("qa", Path(__file__).with_name("qa-decision-browser.py"))
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)


def run(browser, track, width, theme, online=True, miss=True, size=100):
    domain_rows = [] if track == "saa" else json.loads((qa.base.ROOT / f"track-{track}.json").read_text())["domains"]
    early_ids = {"saa": "665", "dva": "518", "sap": "541", "dop": "601"}
    rows = qa.data(track) if online else json.loads((qa.base.ROOT / f"track-{track}.json").read_text())["questions"]
    if online:
        q = next(q for q in rows if q["id"] == f"{track}-v1-{early_ids[track]}")
    else:
        q = rows[0]
    another_group = "warmup" if track == "saa" else next(d["id"] for d in domain_rows if d["id"] != q["domain"])
    prefix = "saa-practice-v1:" if track == "saa" else f"study-lab:{track}:v1:"
    draft = dict(round_id="empty-wrong-scope", category="all", filter_mode="all", ids=[q["id"]], index=0, answers=[])
    errors, blocked = [], []
    with browser.new_context(viewport={"width": width, "height": 780}, is_mobile=width <= 390,
                             has_touch=width <= 390, color_scheme=theme) as ctx:
        if online:
            qa.route_catalog(ctx, rows, track, blocked)
        else:
            ctx.route("**/*", lambda route: qa.base.intercept(route, blocked))
            ctx.add_init_script(qa.base.GUEST_SDK)
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
            document.documentElement.style.setProperty('font-size','{size}%','important'));""")
        scope_key = prefix + "guest:round-v1:active:all:all"
        ctx.add_init_script(f"localStorage.setItem({json.dumps(scope_key)}, {json.dumps(json.dumps(draft))});")
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        path = "/practice.html" if track == "saa" else f"/track-practice.html?course={track}"
        page.goto(qa.base.ORIGIN + path)
        start = page.locator("#round-start")
        expect(start).to_have_text("继续第 1 题")
        expect(page.locator("#round-history-empty")).to_be_visible()
        expect(page.locator("#practice-wrong")).to_be_disabled()
        start.press("Enter")
        prompt = page.locator("#question-title").text_content()
        for index in qa.wrong_key(q) if miss else q["correct"]:
            page.locator("#choices input").nth(index).check()
        page.locator("#next").press("Enter")
        expect(page.locator("#qa-answer-status")).to_have_text("答错了。" if miss else "答对了。")
        page.locator("#next").press("Enter")
        expect(page.locator("#round-score-value")).to_have_text("0%" if miss else "100%")
        history_key = prefix + "guest:round-v1:history"
        completed = page.evaluate("key=>localStorage.getItem(key)", history_key)
        assert len(json.loads(completed)) == 1
        if not miss:
            expect(page.locator("#round-result-history-wrong")).to_be_hidden()
        scope = page.locator("#practice-scope")
        if scope.get_attribute("open") is None:
            scope.locator("summary").press("Enter")
        group, status = page.locator("#catalog-type"), page.locator("#filter")
        group.select_option(another_group)
        status.select_option("wrong")
        wrong, notice = page.locator("#practice-wrong"), page.locator("#round-range")
        expect(start).to_be_disabled()
        expect(page.locator("#saa-eligible-count")).to_have_text(("符合条件 " if online else "备用题中符合条件 ")+"0 题")
        if online and miss:
            expect(wrong).to_have_text("本课全部错题（1）")
            expect(notice).to_have_text("当前范围没有错题。可把作答状态改为「不限状态」。")
        else:
            expect(wrong).to_have_text("错题练习（1）" if miss else "暂无错题")
            expect(notice).to_have_text("当前筛选没有题目，试试切换题库或作答状态。")
        status.select_option("all")
        expect(group).to_have_value(another_group)
        expect(start).to_be_enabled()
        status.select_option("wrong")
        if miss:
            expect(wrong).to_be_enabled()
            wrong.press("Enter")
            expect(group).to_have_value("all")
            expect(status).to_have_value("wrong")
            expect(page.locator("#counter")).to_contain_text("第 1 / 1 题")
            expect(page.locator("#question-title")).to_have_text(prompt)
            expect(page.locator("#question-title")).to_be_focused()
        else:
            expect(wrong).to_be_disabled()
            expect(page.locator("#round-question")).to_be_hidden()
        assert page.evaluate("key=>localStorage.getItem(key)", history_key) == completed
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not blocked and not errors,(blocked, errors)
    print(f"{track} {width}px {theme}: {'complete' if online else 'backup'} bank, {int(miss)} whole-course miss; original destination and history preserved", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            run(browser, "saa", 320, "light")
            run(browser, "dva", 390, "dark", size=200)
            run(browser, "sap", 320, "dark")
            run(browser, "dop", 1280, "light")
            run(browser, "dop", 390, "light", online=False)
            run(browser, "saa", 390, "dark", miss=False)
