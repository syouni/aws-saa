"""Offline review dock checks at short/narrow sizes, including enlarged root text."""
import importlib.util
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("chapter_loop", Path(__file__).with_name("study-chapter-loop.py"))
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)
base = flow.base
chapters = {"saa": "network", "dva": "dva-lesson-1", "sap": "hybrid", "dop": "sdlc"}


def contrast(label):
    # The shipped grade label and its first opaque ancestor are solid CSS colors.
    return label.evaluate(r"""node=>{
      const rx=/[\d.]+/g, color=s=>s.match(rx).map(Number);
      const luminance=s=>color(s).slice(0,3).map(c=>c/255)
        .map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4)
        .reduce((n,c,i)=>n+c*[.2126,.7152,.0722][i],0);
      let background;
      for(let parent=node;parent;parent=parent.parentElement){
        const candidate=getComputedStyle(parent).backgroundColor;
        const channels=color(candidate);
        if(channels.length===3||channels[3]===1){background=candidate;break;}
      }
      const intervals=[luminance(getComputedStyle(node).color),luminance(background)].sort((a,b)=>a-b);
      return (intervals[1]+.05)/(intervals[0]+.05);
    }""")


def clear_of_pager(control):
    expect(control).to_be_in_viewport(ratio=.65)
    assert control.evaluate("""element=>{
      const r=element.getBoundingClientRect();
      const middle=document.elementFromPoint((r.left+r.right)/2, (r.top+r.bottom)/2);
      return !!middle && (middle===element || element.contains(middle)) &&
        !middle.closest('.daily-pager');
    }"""), control


def run(browser, slug, width, height, scale, keyboard):
    ignored, errors = [], []
    touch = width < 611
    short = height < 368
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme="dark",
                             is_mobile=touch, has_touch=touch) as ctx:
        flow.hook(ctx, ignored)
        ctx.add_init_script("Math.random=()=>0.824;")
        # Deliberately scale inherited/rem text without claiming this is a real device zoom gesture.
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
          document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        section = "#" + ("" if slug == "saa" else "section-") + chapters[slug]
        path = "/saa.html" if slug == "saa" else f"/track.html?course={slug}"
        page.goto(base.ORIGIN + path + section)
        heading = page.locator(section).locator(":scope > h2")
        expect(heading).to_be_in_viewport()
        link = page.locator(section).get_by_role("link", name="练这", exact=False)
        if keyboard:
            link.focus()
            link.press("Enter")
        else:
            link.tap() if touch else link.click()

        start = page.locator("#round-start")
        expect(start).to_be_enabled()
        start.tap() if touch and not keyboard else start.click()
        question = page.locator("#question-title")
        expect(question).not_to_be_empty()
        answers = base.fallback_answers(slug)
        next_ = page.locator("#next")
        status = page.locator("#qa-answer-status")
        dock = page.locator(".daily-pager")

        def choose(wrong):
            indices = answers[question.text_content()]
            choices = page.locator("#choices input")
            if wrong:
                replacement = next(i for i in range(choices.count()) if i not in indices)
                indices = sorted([replacement, *indices[1:]])
            for i in indices:
                choices.nth(i).check()
            expect(next_).to_be_enabled()
            if keyboard:
                next_.focus()
                next_.press("Enter")
            elif touch:
                next_.tap()
            else:
                next_.click()
            expect(status).to_have_text("答错了。" if wrong else "答对了。")
            expect(page.locator("#saa-feedback-title")).to_be_focused()
            clear_of_pager(status)
            assert contrast(status) >= 4.5
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        choose(True)
        if short:
            expect(dock).to_have_css("position", "static")
        else:
            expect(dock).to_have_css("position", "sticky")
            expect(next_).to_be_in_viewport(ratio=.99)
        if not keyboard and not short:
            page.evaluate("window.scrollBy(0,Math.min(240,innerHeight/3))")
            expect(next_).to_be_in_viewport(ratio=.99)

        if keyboard:
            back = page.locator("#back-to-question")
            page.keyboard.press("Tab")
            expect(back).to_be_focused()
            expect(dock).to_have_css("position", "static")
            clear_of_pager(back)
            jump = page.locator("#jump-to-reasons")
            page.keyboard.press("Tab")
            expect(jump).to_be_focused()
            expect(dock).to_have_css("position", "static")
            clear_of_pager(jump)
            page.keyboard.press("Enter")
            professional = page.locator("#feedback .qa-beginner-professional > summary")
            if professional.count():
                expect(professional).to_be_focused()
                expect(dock).to_have_css("position", "static")
                clear_of_pager(professional)
            else:
                choice_title = page.locator("#active-choice-review-title")
                expect(choice_title).to_be_focused()
                clear_of_pager(choice_title)
                expect(dock).to_have_css("position", "static" if short else "sticky")
            for _ in range(18):
                if next_.evaluate("e=>e===document.activeElement"):
                    break
                focused = page.locator("#feedback :is(a[href], summary, button):focus-visible")
                if focused.count():
                    expect(dock).to_have_css("position", "static")
                    clear_of_pager(focused)
                page.keyboard.press("Tab")
            expect(next_).to_be_focused()
            expect(next_).to_be_in_viewport(ratio=.95)
            page.keyboard.press("Enter")
        elif touch:
            next_.tap()
        else:
            next_.click()
        expect(page.locator("#counter")).to_contain_text("第 2 /")
        expect(page.locator("#feedback")).to_be_hidden()
        choose(False)

    assert not errors and not [req for req in ignored if req[0] != "GET"], (errors, ignored)
    print(f"{slug} {width}×{height} darker theme, root font {scale}%, {'keyboard' if keyboard else 'touch'}: "
          "direct chapter, visible verdict, dock rules and actual next answer", flush=True)


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
            for case in (("saa", 320, 667, 100, True), ("saa", 320, 667, 200, True),
                         ("saa", 390, 780, 200, False), ("saa", 320, 342, 100, True),
                         ("dva", 320, 667, 200, False), ("sap", 390, 780, 200, True),
                         ("dop", 1280, 850, 100, True)):
                run(browser, *case)
