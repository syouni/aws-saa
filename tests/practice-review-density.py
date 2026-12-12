"""Read actual long review fixtures, at 320px and enlarged root text.

Catalog and SDK traffic are intercepted. Only this browser's disposable
guest round is written; the real bank, accounts and results are not used.
"""
import importlib.util
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def helper(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


qa = helper("qa_density", "qa-decision-browser.py")
verdict = helper("verdict_density", "practice-verdict-pager.py")
CASES = (("saa", "665", "灾备库", "管理员也不能"),
         ("dop", "601", "金丝雀", "并不是混在一起的 0.8%"))


def clue_lines(clue):
    return clue.evaluate("""decision=>{
      const range = document.createRange();
      range.selectNode(decision.lastChild);
      const dock = document.querySelector('.daily-pager');
      const edge = getComputedStyle(dock).position === 'sticky'
        ? Math.min(innerHeight, dock.getBoundingClientRect().top) : innerHeight;
      return Array.from(range.getClientRects()).filter(rect=>rect.width > 0 &&
        rect.top >= 0 && rect.bottom <= edge).length;
    }""")


def bounded(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    opts = page.locator(".qa-choices .qa-option")
    assert opts.evaluate_all("""options=>options.every(e=>{
      const range = document.createRange();
      range.selectNodeContents(e);
      const block = e.closest('.qa-choice').getBoundingClientRect();
      return Array.from(range.getClientRects()).every(r=>r.left>=block.left-1 && r.right<=block.right+1);
    })"""), "long option text overflowed its explanation"


def review(browser, case, size, mode, scale, touch=False, one_question=False):
    track, suffix, prompt_marker, example_marker = case
    width, height = size
    rows = qa.data(track)
    i = next(i for i, row in enumerate(rows) if row["id"] == f"{track}-v1-{suffix}")
    q = rows[i]
    errors, blocked = [], []
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme=mode,
                             is_mobile=width < 600 or touch, has_touch=width < 600 or touch) as ctx:
        qa.route_catalog(ctx, rows, track, blocked)
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
          document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
        if one_question:
            # Genuine one-item saved round; exercises the longer final label
            # without fabricating questions or changing the application round size.
            prefix = "saa-practice-v1:" if track == "saa" else f"study-lab:{track}:v1:"
            key = prefix + "guest:round-v1:active:all:all"
            draft = dict(round_id="density-local-fixture", category="all", filter_mode="all",
                         ids=[q["id"]], index=0, answers=[])
            ctx.add_init_script(f"localStorage.setItem({json.dumps(key)}, {json.dumps(json.dumps(draft))});")
        page = ctx.new_page()
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.set_default_timeout(6500)
        route = "/practice.html" if track == "saa" else f"/track-practice.html?course={track}"
        page.goto(qa.base.ORIGIN + route)
        expect(page.locator("#catalog-status")).to_contain_text(f"{len(rows)} 道原创题")
        start = page.locator("#round-start")
        expect(start).to_be_enabled()
        if one_question:
            expect(start).to_have_text("继续第 1 题")
        else:
            page.evaluate("i=>{let n=0;Math.random=()=>n++===i?0.0001:0.95}", i)
        start.click()
        title = page.locator("#question-title")
        expect(title).to_contain_text(prompt_marker)
        choices = page.locator("#choices input")
        for wrong in qa.wrong_key(q):
            choices.nth(wrong).check()

        next_ = page.locator("#next")
        previous = page.locator("#previous")
        dock = page.locator(".daily-pager")
        expect(previous).to_be_disabled()
        expect(next_).to_have_text("提交并看解析")
        if touch:
            next_.tap()
        else:
            next_.focus()
            page.keyboard.press("Enter")
        outcome = page.locator("#qa-answer-status")
        expect(outcome).to_have_text("答错了。")
        expect(page.locator("#saa-feedback-title")).to_be_focused()
        verdict.clear_of_pager(outcome)
        assert verdict.contrast(outcome) >= 4.5
        expect(next_).to_have_text("查看本轮结果" if one_question else "下一题")
        for control in (previous, next_):
            box = control.bounding_box()
            assert box["height"] >= 44 and box["width"] >= 44, box
        panel = page.locator("#qa-answer-content")
        clue = panel.locator(".qa-decision")
        expect(clue.locator("strong")).to_have_text(
            "正确答案：" + "、".join(chr(65 + index) for index in q["correct"]))
        assert verdict.contrast(clue) >= 4.5 and verdict.contrast(clue.locator("strong")) >= 4.5
        assert clue.evaluate("e=>parseFloat(getComputedStyle(e).fontSize)") >= 16 * scale / 100
        example = panel.locator(".qa-worked-example")
        expect(example).to_contain_text(example_marker)
        expect(example.locator("li")).to_have_count(3)
        detail = panel.locator(".qa-beginner-professional")
        expect(detail).not_to_have_attribute("open", "")
        visible_lines = clue_lines(clue)
        if height <= 368:
            expect(dock).to_have_css("position", "static")
            label = clue.locator("strong")
            top = label.bounding_box()["y"]
            if top >= height:
                page.keyboard.press("PageDown")
            expect(label).to_be_in_viewport()
        elif not one_question:
            expect(next_).to_be_in_viewport(ratio=.95)
            assert visible_lines >= 2, (track, width, height, scale, visible_lines)
            if width < 600:
                left, right = previous.bounding_box(), next_.bounding_box()
                overlap = min(left["y"]+left["height"], right["y"]+right["height"])-max(left["y"], right["y"])
                assert overlap >= .75 * min(left["height"], right["height"]), (left, right)
        else:
            expect(next_).to_be_in_viewport(ratio=.95)
            assert next_.evaluate("e=>e.scrollWidth<=e.clientWidth+1")

        back = page.locator("#back-to-question")
        jump = page.locator("#jump-to-reasons")
        if touch:
            back.tap()
            expect(title).to_be_focused()
            page.locator("#back-to-answer").tap()
            expect(page.locator("#saa-feedback-title")).to_be_focused()
            jump.tap()
        else:
            if height <= 368:
                page.locator("#saa-feedback-title").focus()
            page.keyboard.press("Tab")
            expect(back).to_be_focused()
            verdict.clear_of_pager(back)
            page.keyboard.press("Enter")
            expect(title).to_be_focused()
            page.keyboard.press("Tab")
            expect(page.locator("#back-to-answer")).to_be_focused()
            page.keyboard.press("Enter")
            expect(page.locator("#saa-feedback-title")).to_be_focused()
            page.keyboard.press("Tab")
            page.keyboard.press("Tab")
            expect(jump).to_be_focused()
            verdict.clear_of_pager(jump)
            page.keyboard.press("Enter")
        summary = detail.locator("summary")
        expect(summary).to_be_focused()
        expect(detail).to_have_attribute("open", "")
        expect(jump).to_have_attribute("aria-expanded", "true")
        verdict.clear_of_pager(summary)
        expect(detail.locator(".qa-choices .qa-option")).to_have_count(len(q["choices"]))
        bounded(page)
        for _ in range(20):
            if next_.evaluate("e=>document.activeElement===e"):
                break
            page.keyboard.press("Tab")
            focused = panel.locator(":is(a[href],button,summary):focus-visible")
            if focused.count():
                verdict.clear_of_pager(focused)
        expect(next_).to_be_focused()
        expect(next_).to_be_in_viewport(ratio=.95)
        assert next_.evaluate("""e=>{
          const r=e.getBoundingClientRect();
          return e.contains(document.elementFromPoint(r.left + r.width/2, r.top + r.height/2));
        }""")
        page.keyboard.press("Enter")
        expect(page.locator("#feedback")).to_be_hidden()
        if one_question:
            expect(page.locator("#round-result-score")).to_contain_text("0%")
        else:
            expect(page.locator("#counter")).to_contain_text("第 2 /")
            expect(previous).to_be_enabled()
            previous.press("Enter")
            expect(page.locator("#counter")).to_contain_text("第 1 /")
            expect(outcome).to_have_text("答错了。")
            expect(detail).not_to_have_attribute("open", "")
    assert not blocked and not errors, (blocked, errors)
    print(f"{track} #{suffix} {width}×{height} {mode} root {scale}% "
          f"{'touch' if touch else 'keyboard'}: {visible_lines} initial full rationale lines; "
          f"comparison, exact choices, links and {'final result' if one_question else 'next'} intact",
          flush=True)


if __name__ == "__main__":
    with sync_playwright() as p, p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for case in CASES:
            for width, height, mode, scale, touch in (
                (320, 667, "dark", 100, False), (320, 667, "light", 200, False),
                (390, 780, "dark", 200, True), (1024, 768, "light", 100, False),
                (1024, 768, "dark", 200, False),
            ):
                review(browser, case, (width, height), mode, scale, touch)
        review(browser, CASES[0], (667, 320), "dark", 200, True)
        review(browser, CASES[1], (320, 342), "light", 200)
        review(browser, CASES[0], (320, 667), "light", 200, one_question=True)
