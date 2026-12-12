"""The reader's fixed shortcut stays labeled and outside all reading text."""
import importlib.util
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


spec=importlib.util.spec_from_file_location("fixture",Path(__file__).with_name("study-chapter-loop.py"))
fixture=importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)

ROUTES = (
    ("saa","/saa.html","resilience"),
    ("dva","/track.html?course=dva","section-dva-lesson-5"),
    ("sap","/track.html?course=sap","section-hybrid"),
    ("dop","/track.html?course=dop","section-sdlc"),
)
MEASURE="""e=>{
    const a=document.querySelector('.reader-article'),b=a.getBoundingClientRect(),s=getComputedStyle(a);
    const nav=e.getBoundingClientRect(),label=getComputedStyle(e,'::before');
    const hit=document.elementFromPoint(nav.x+nav.width/2,nav.y+nav.height/2);
    return {left:nav.left,right:nav.right,height:nav.height,width:nav.width,contentRight:b.right-parseFloat(s.paddingRight),
       textWidth:b.width-parseFloat(s.paddingLeft)-parseFloat(s.paddingRight),over:document.documentElement.scrollWidth-innerWidth,
       label:label.content,visualSize:parseFloat(label.fontSize),labelDisplay:label.display,
       clickable:e.contains(hit),bodyScroll:Math.round(scrollY),position:getComputedStyle(e).position};
}"""


def run(browser, route, width, height, scale, theme):
    slug,path,chapter=route
    lesson=fixture.site+path+"#"+chapter
    blocked,errors=[],[]
    with browser.new_context(viewport={"width":width,"height":height},color_scheme=theme,
                             is_mobile=width<600,has_touch=width<600) as ctx:
        fixture.hook(ctx,blocked)
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
          document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
        page=ctx.new_page()
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.goto(lesson)
        section=page.locator("#"+chapter)
        expect(section.locator("h2").first).to_be_in_viewport(ratio=.65)
        long_prose=section.locator("p:visible")
        para=max(long_prose.all(),key=lambda e:len(e.inner_text().strip()))
        assert len(para.inner_text())>=40
        para.evaluate("""e=>{
          const node=Array.from(e.childNodes).find(n=>n.nodeType===3&&n.textContent.trim().length>1);
          const line=document.createRange();line.setStart(node,0);line.setEnd(node,2);
          const r=line.getBoundingClientRect();
          window.scrollBy(0,r.top+r.height/2-innerHeight+62);
        }""")
        panel=page.locator("#exam-navigation")
        control=page.get_by_role("link",name="考试导航 ↑",exact=True)
        expect(control).to_be_visible()
        assert control.count()==1
        state=control.evaluate(MEASURE)
        assert state["position"]=="fixed" and state["clickable"],state
        assert state["left"]>=state["contentRight"]-.5 and state["over"]==0,state
        assert state["width"]>=44 and state["height"]>=44 and state["width"]<=45,state
        assert "导航" in state["label"] and state["labelDisplay"]!="none" and state["visualSize"]>=12,state
        if width>=600:
            control.hover()
            hovered=control.evaluate(MEASURE)
            assert hovered["width"]==state["width"] and hovered["left"]==state["left"],hovered
        screen=os.environ.get("STUDY_READER_SHORTCUT_SCREENSHOTS")
        if screen:
            page.screenshot(path=str(Path(screen)/f"after-{slug}-{width}-{scale}.png"))
        # Slow movement in either direction across a live line leaves the edge
        # target's position, width and availability constant; no line-based JS.
        for delta in (6,6,6,-6,-6,-6):
            old=page.evaluate("Math.round(scrollY)")
            page.mouse.move(width//2,height//2)
            page.mouse.wheel(0,delta)
            page.wait_for_function("y=>Math.round(scrollY)!==y",arg=old)
            tick=control.evaluate(MEASURE)
            assert [tick[k] for k in ("left","right","height","width","label","clickable")]==[
                state[k] for k in ("left","right","height","width","label","clickable")],(state,tick)
        read_key="study-lab:read:v1:"+slug
        previous=page.evaluate("key=>[JSON.stringify(localStorage.getItem(key)),history.length]",read_key)
        if width<600:
            control.tap()
        else:
            # Focus adjacent actual controls with native Tab, then activate.
            control.focus()
            page.keyboard.press("Shift+Tab")
            page.keyboard.press("Tab")
            expect(control).to_be_focused()
            assert control.evaluate(MEASURE)["labelDisplay"]=="none"
            assert control.evaluate("e=>parseFloat(getComputedStyle(e).fontSize)>0")
            page.keyboard.press("Enter")
        expect(panel).to_be_focused()
        expect(panel).to_be_in_viewport()
        expect(page).to_have_url(lesson)
        expect(page.locator(".exam-nav-back")).to_be_hidden()
        assert page.evaluate("key=>[JSON.stringify(localStorage.getItem(key)),history.length]",read_key)==previous
        # Re-enter through the actual course chapter outline: same fragment
        # and focus contract, no reading mark or navigation-state write.
        outline=page.locator(".reader-outline")
        if not outline.evaluate("e=>e.open"):
            outline.locator(":scope > summary").press("Enter")
        outline.locator(f'a[href="#{chapter}"]').press("Enter")
        expect(section.locator("h2").first).to_be_focused()
        expect(section.locator("h2").first).to_be_in_viewport(ratio=.65)
        expect(page).to_have_url(lesson)
        assert page.evaluate("key=>[JSON.stringify(localStorage.getItem(key)),history.length]",read_key)==previous
    assert not errors and not [r for r in blocked if r[0]!="GET"],(errors,blocked)
    print(f"{slug} {width}×{height}, {scale}%: visible 导航 at {state['left']:.0f}px, all prose ends "
          f"before {state['contentRight']:.0f}px, stable scroll, usable keyboard/pointer and same lesson",flush=True)


if __name__=="__main__":
    with sync_playwright() as p,p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as b:
        for route in ROUTES:
            for profile in ((320,667,100,"light"),(390,780,200,"dark"),(1024,820,100,"light")):
                run(b,route,*profile)
