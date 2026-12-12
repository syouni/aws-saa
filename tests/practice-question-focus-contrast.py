"""Real keyboard handoffs preserve a discernible question-heading ring on light touch devices."""
import importlib.util
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("ax", Path(__file__).with_name("practice-result-accessibility.py"))
ax = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ax)
qa = ax.qa


def visible_question_ring(title, use_token=True):
    expect(title).to_be_focused()
    state = title.evaluate("""e => {
        const style=getComputedStyle(e), dock=document.querySelector('.daily-pager');
        const range=document.createRange();
        range.selectNodeContents(e);
        const line=Array.from(range.getClientRects()).find(r=>r.width>0 && r.height>0);
        const edge=getComputedStyle(dock).position==='sticky'
            ? Math.min(innerHeight,dock.getBoundingClientRect().top) : innerHeight;
        const box=e.getBoundingClientRect();
        return {
          visible:e.matches(':focus-visible'),
          style:[style.outlineStyle,style.outlineWidth,style.outlineColor,style.outlineOffset],
          firstLine:!!line && line.top>=4 && line.bottom<=edge,
          topEdge:box.top>=4 && box.top-4<edge,
          rule:matchMedia('(pointer: coarse) and (not (forced-colors: active))').matches,
          support:CSS.supports('outline','2px solid #ae532a'),
        };
    }""")
    assert state["visible"] and state["support"], state
    if use_token:
        assert state["firstLine"] and state["topEdge"] and state["rule"], state
        assert state["style"] == ["solid", "2px", "rgb(174, 83, 42)", "2px"], state
    else:
        assert state["style"][0] == "auto", state


def run(browser, track, w, h, theme, explicit, size, multi=False, forced="none"):
    rows = qa.data(track)
    suffix = "665" if track == "saa" else "601"
    q = next(q for q in rows if len(q["correct"]) > 1) if multi else         next(q for q in rows if q["id"] == f"{track}-v1-{suffix}")
    storage_prefix = "saa-practice-v1:" if track == "saa" else f"study-lab:{track}:v1:"
    storage = storage_prefix + "guest:round-v1:active:all:all"
    draft = dict(round_id="question-heading-focus-fixture", category="all", filter_mode="all",
                 ids=[q["id"]], index=0, answers=[])
    phone = w <= 390
    blocked, errors = [], []
    with browser.new_context(viewport={"width": w, "height": h}, color_scheme=theme, forced_colors=forced,
                             is_mobile=phone, has_touch=phone) as ctx:
        qa.route_catalog(ctx, rows, track, blocked)
        ctx.add_init_script(f"localStorage.setItem({json.dumps(storage)}, {json.dumps(json.dumps(draft))});")
        if explicit:
            ctx.add_init_script("localStorage.setItem('study-lab-theme','light');")
        if size != 100:
            ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
              document.documentElement.style.setProperty('font-size','{size}%','important'));""")
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(qa.base.ORIGIN + ("/practice.html" if track == "saa" else f"/track-practice.html?course={track}"))
        start, title = page.locator("#round-start"), page.locator("#question-title")
        expect(start).to_have_text("继续第 1 题")
        should_use_token = forced == "none" and phone and (theme == "light" or explicit)
        start.press("Enter")
        visible_question_ring(title, should_use_token)
        choices = page.locator("#choices input")
        expect(choices.first).to_have_attribute("type", "checkbox" if multi else "radio")
        ax.answer_using_keyboard(page, choices, qa.wrong_key(q))
        expect(page.locator("#qa-answer-status")).to_have_text("答错了。")
        verdict = page.locator("#saa-feedback-title")
        expect(verdict).to_be_focused()
        page.keyboard.press("Tab")
        expect(page.locator("#back-to-question")).to_be_focused()
        page.keyboard.press("Enter")
        visible_question_ring(title, should_use_token)
        page.keyboard.press("Tab")
        expect(page.locator("#back-to-answer")).to_be_focused()
        page.keyboard.press("Enter")
        expect(verdict).to_be_focused()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not blocked and not errors, (blocked, errors)
    print(f"{track} {w}×{h} {theme} {size}% multi={multi} forced={forced}: native focus, heading ring and review return", flush=True)


if __name__ == "__main__":
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            for course in ("saa", "dop"):
                run(browser, course, 320, 667, "light", False, 100)
                run(browser, course, 320, 667, "light", False, 100, multi=True)
                run(browser, course, 390, 780, "light", False, 200)
                run(browser, course, 390, 780, "dark", True, 200, multi=True)
                run(browser, course, 390, 780, "light", False, 100, multi=True)
                run(browser, course, 320, 667, "dark", False, 100)
                run(browser, course, 1280, 900, "light", False, 100)
                run(browser, course, 320, 667, "light", False, 100, forced="active")
