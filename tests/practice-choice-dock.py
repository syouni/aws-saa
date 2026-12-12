"""The mobile pager must not cover a keyboard-focused answer control."""
import importlib.util
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


spec=importlib.util.spec_from_file_location("qa",Path(__file__).with_name("qa-decision-browser.py"))
qa=importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)

MEASURE="""element=>{
    const r=element.getBoundingClientRect(), d=document.querySelector('.daily-pager');
    const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
    return {box:[r.left,r.top,r.width,r.height].map(Math.round),hit:!!hit&&element.contains(hit),
            dock:getComputedStyle(d).position,dockTop:Math.round(d.getBoundingClientRect().top),
            viewport:[innerWidth,innerHeight],visibility:element.matches(':focus-visible')};
}"""


def native_visible(node):
    expect(node).to_be_focused()
    expect(node).to_be_in_viewport(ratio=.99)
    state=node.evaluate(MEASURE)
    assert state["hit"] and state["visibility"],state
    return state


def run(browser, case, baseline):
    track,width,height,text,theme,forced,pointer=case
    rows=qa.data(track)
    suffix="665" if track=="saa" else "601"
    q=next(r for r in rows if r["id"]==f"{track}-v1-{suffix}")
    assert q["correct"]==[0]
    blocked,errors=[],[]
    with browser.new_context(viewport={"width":width,"height":height},color_scheme=theme,
                             forced_colors=forced,is_mobile=width<600,has_touch=width<600) as ctx:
        qa.route_catalog(ctx,rows,track,blocked)
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
          document.documentElement.style.setProperty('font-size','{text}%','important'));""")
        prefix="saa-practice-v1:" if track=="saa" else f"study-lab:{track}:v1:"
        draft=dict(round_id="keyboard-dock-local-test",category="all",filter_mode="all",ids=[q["id"]],index=0,answers=[])
        storage=prefix+"guest:round-v1:active:all:all"
        ctx.add_init_script(f"localStorage.setItem({json.dumps(storage)},{json.dumps(json.dumps(draft))});")
        page=ctx.new_page()
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.goto(qa.base.ORIGIN+("/practice.html" if track=="saa" else f"/track-practice.html?course={track}"))
        assert page.evaluate("matchMedia('(forced-colors: active)').matches")==(forced=="active")
        start=page.locator("#round-start")
        expect(start).to_have_text("继续第 1 题")
        input_=page.locator("#choices input")
        title=page.locator("#question-title")
        next_=page.locator("#next")
        dock=page.locator(".daily-pager")
        mobile=width<=610 and height>368
        before_mode="sticky" if mobile else "static"
        choice_mode="static" if pointer=="keyboard" and not baseline else before_mode
        shape=[]
        if pointer=="keyboard":
            start.press("Enter")
            expect(title).to_be_focused()
            expect(dock).to_have_css("position",before_mode)
            page.keyboard.press("Tab")
            expect(input_.first).to_be_focused()
            expect(dock).to_have_css("position",choice_mode)
            for key,index in (("ArrowDown",1),("ArrowUp",0),("ArrowDown",1)):
                page.keyboard.press(key)
                inp=input_.nth(index)
                expect(inp).to_be_focused()
                expect(inp).to_be_checked()
                expect(dock).to_have_css("position",choice_mode)
                if baseline and mobile:
                    shape.append(inp.evaluate(MEASURE))
                else:
                    shape.append(native_visible(inp))
            page.keyboard.press("Tab")
            expect(next_).to_be_focused()
            expect(dock).to_have_css("position",before_mode)
            shape.append(native_visible(next_))
            page.keyboard.press("Enter")
        else:
            start.tap()
            expect(title).to_be_focused()
            expect(dock).to_have_css("position",before_mode)
            page.locator("#choices .answer").nth(1).tap()
            expect(input_.nth(1)).to_be_checked()
            expect(dock).to_have_css("position",before_mode)
            shape.append(input_.nth(1).evaluate(MEASURE))
            next_.tap()
        verdict=page.locator("#qa-answer-status")
        expect(verdict).to_have_text("答错了。")
        expect(page.locator("#saa-feedback-title")).to_be_focused()
        expect(verdict).to_be_in_viewport(ratio=.95)
        expect(dock).to_have_css("position","sticky" if mobile or width>610 and height>=512 else "static")
        if mobile:
            expect(next_).to_be_in_viewport(ratio=.95)
        expect(page.locator("#answer-comparison")).to_contain_text("你选了 B")
        expect(page.locator("#answer-comparison")).to_contain_text("正确答案 A")
        expect(page.locator(".qa-decision")).to_contain_text("正确答案：A")
        post={"verdict":verdict.evaluate(MEASURE),"next":next_.evaluate(MEASURE)}
        if pointer=="keyboard":
            page.keyboard.press("Tab")
            back=page.locator("#back-to-question")
            native_visible(back)
            page.keyboard.press("Tab")
            jump=page.locator("#jump-to-reasons")
            native_visible(jump)
            page.keyboard.press("Enter")
            native_visible(page.locator(".qa-beginner-professional > summary"))
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        else:
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not blocked and not errors,(blocked,errors)
    print(json.dumps({"case":case,"choices_and_submit":shape,"after_grade":post},ensure_ascii=False),flush=True)


if __name__=="__main__":
    legacy=os.environ.get("STUDY_LEGACY_CHOICE_DOCK")=="1"
    with sync_playwright() as p,p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for case in [
          *(("saa",320,667,scale,theme,force,"keyboard")
            for scale in (100,200) for theme in ("dark","light") for force in ("active","none")),
          ("saa",320,342,100,"dark","active","keyboard"),
          ("saa",320,342,200,"light","none","keyboard"),
          ("dop",320,667,200,"dark","active","keyboard"),
          ("saa",1024,768,100,"light","none","keyboard"),
          ("dop",1024,768,200,"dark","active","keyboard"),
          ("saa",320,667,100,"light","none","touch"),
          ("saa",320,667,200,"dark","active","touch"),
          ("saa",320,342,100,"dark","none","touch"),
        ]: run(browser,case,legacy)
