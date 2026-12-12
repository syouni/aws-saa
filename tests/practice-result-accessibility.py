"""Check the browser AX name/description at the actual keyboard focus handoffs."""
import importlib.util
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("qa", Path(__file__).with_name("qa-decision-browser.py"))
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)


def ax(cdp, selector):
    root = cdp.send("DOM.getDocument", {"depth":0})["root"]["nodeId"]
    node = cdp.send("DOM.querySelector", {"nodeId":root, "selector":selector})["nodeId"]
    found = cdp.send("Accessibility.getPartialAXTree", {"nodeId":node, "fetchRelatives":False})["nodes"][0]
    return {
        **{k:found[k]["value"] for k in ("role", "name", "description") if k in found},
        **{p["name"]:p["value"].get("value") for p in found.get("properties", [])
           if p["name"] in ("focused", "live")},
    }


def reached_by_tab(page, target, limit=30):
    for _ in range(limit):
        page.keyboard.press("Tab")
        if target.evaluate("e=>document.activeElement===e"):
            return
    raise AssertionError(f"Tab did not reach {target}")


def answer_using_keyboard(page, choices, indices):
    multi = choices.first.get_attribute("type") == "checkbox"
    page.keyboard.press("Tab")
    expect(choices.first).to_be_focused()
    if multi:
        for i in range(choices.count()):
            if i:
                page.keyboard.press("Tab")
                expect(choices.nth(i)).to_be_focused()
            if i in indices:
                page.keyboard.press("Space")
    else:
        for _ in range(indices[0]):
            page.keyboard.press("ArrowDown")
        if not indices[0]:
            page.keyboard.press("Space")
    for i in indices:
        expect(choices.nth(i)).to_be_checked()
    reached_by_tab(page, page.locator("#next"), 3)
    page.keyboard.press("Enter")


def run(browser, track, width, height, scale, theme, mistakes, multi=False):
    rows = qa.data(track)
    first_id = f"{track}-v1-"+("665" if track=="saa" else "601")
    first = next(q for q in rows if q["id"]==first_id)
    if multi:
        first = next(q for q in rows if len(q["correct"])>1)
    second = next(q for q in rows if q["id"]!=first["id"] and len(q["correct"])==1)
    tasks = [first,second]
    blocked,errors = [],[]
    with browser.new_context(viewport={"width":width,"height":height},color_scheme=theme,
                             is_mobile=width<600,has_touch=width<600) as ctx:
        qa.route_catalog(ctx,rows,track,blocked)
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
            document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
        prefix = "saa-practice-v1:" if track=="saa" else f"study-lab:{track}:v1:"
        key = prefix+"guest:round-v1:active:all:all"
        draft = dict(round_id="result-ax-fixture",category="all",filter_mode="all",
                     ids=[q["id"] for q in tasks],index=0,answers=[])
        ctx.add_init_script(f"""if(!sessionStorage.getItem('result-ax-fixture')) {{
            localStorage.setItem({json.dumps(key)},{json.dumps(json.dumps(draft))});
            sessionStorage.setItem('result-ax-fixture','yes');
        }}""")
        page=ctx.new_page()
        cdp=ctx.new_cdp_session(page)
        cdp.send("Accessibility.enable")
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(qa.base.ORIGIN+("/practice.html" if track=="saa" else f"/track-practice.html?course={track}"))
        start=page.locator("#round-start")
        expect(start).to_have_text("继续第 1 题")
        expect(page.locator("#saa-feedback-title")).to_be_hidden()
        expect(page.locator("#round-result-title")).to_be_hidden()
        start.press("Enter")
        letters=lambda values:"、".join(chr(65+i) for i in sorted(values))
        for i,q in enumerate(tasks):
            title=page.locator("#question-title")
            expect(title).to_be_focused()
            choice=qa.wrong_key(q) if i<mistakes else q["correct"]
            answer_using_keyboard(page,page.locator("#choices input"),choice)
            verdict=page.locator("#saa-feedback-title")
            expect(verdict).to_be_focused()
            compare="你选了 "+letters(choice)
            if i<mistakes:
                compare+=" 正确答案 "+letters(q["correct"])
            assert ax(cdp,"#saa-feedback-title")=={
                "role":"heading","name":"答错了。" if i<mistakes else "答对了。",
                "description":compare,"focused":True,
            }
            status=ax(cdp,"#qa-answer-status")
            assert status["role"]=="status" and status["live"]=="polite",status
            page.keyboard.press("Tab")
            expect(page.locator("#back-to-question")).to_be_focused()
            page.keyboard.press("Enter")
            expect(title).to_be_focused()
            page.keyboard.press("Tab")
            expect(page.locator("#back-to-answer")).to_be_focused()
            page.keyboard.press("Enter")
            expect(verdict).to_be_focused()
            reached_by_tab(page,page.locator("#next"))
            page.keyboard.press("Enter")
        right=2-mistakes
        result=page.locator("#round-result-title")
        expect(result).to_be_focused()
        summary=f"正确率 {right*50}% 答对 {right} / 2 题 答错 {mistakes} 题"
        assert ax(cdp,"#round-result-title")=={
            "role":"heading","name":"本轮成绩","description":summary,"focused":True,
        }
        assert ax(cdp,"#round-result-status")["live"]=="polite"
        page.keyboard.press("Tab")
        expect(page.get_by_role("button",name="再练一轮")).to_be_focused()
        wrong=page.get_by_role("link",name="回看本轮错题")
        wrong_visible=page.locator("#round-result-history-wrong")
        target=wrong if mistakes else page.get_by_role("link",name="回看本轮全部解析")
        if not mistakes:
            expect(wrong_visible).to_be_hidden()
        storage_change=page.evaluate("JSON.stringify(localStorage)")
        reached_by_tab(page,target,4)
        page.keyboard.press("Enter")
        history=page.locator("#round-history-list > li > details").first
        expect(history).to_have_attribute("open","")
        if mistakes:
            expect(history.get_by_role("heading",name=f"错题 {mistakes}")).to_be_focused()
            expect(history.locator(".qa-history-item:visible")).to_have_count(mistakes)
        else:
            expect(history.locator(":scope > summary")).to_be_focused()
            expect(history.locator(".qa-history-item:visible")).to_have_count(2)
        assert page.evaluate("JSON.stringify(localStorage)")==storage_change
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not blocked and not errors,(blocked,errors)
    print(f"{track} {width}×{height} {scale}% {theme}: keyboard result AX {summary}, multi={multi}, review focus preserved",flush=True)


if __name__=="__main__":
    with sync_playwright() as p,p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for case in (("saa",300,667,100,"light"),("saa",390,780,200,"dark"),("dop",1024,820,100,"dark")):
            for mistakes in (0,1,2):
                run(browser,*case,mistakes)
        run(browser,"saa",390,780,100,"light",1,multi=True)
        run(browser,"dva",390,780,200,"dark",0,multi=True)
