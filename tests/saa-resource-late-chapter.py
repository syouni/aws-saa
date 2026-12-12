"""A real early chapter choice wins only over the obsolete native reload return."""
import importlib.util
import os
from pathlib import Path

from playwright.sync_api import expect,sync_playwright


spec=importlib.util.spec_from_file_location("fixture",Path(__file__).with_name("saa-resource-outline-reload.py"))
fixture=importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


def choose(page,section,mode):
    link=page.locator(f'.reader-outline a[href="#{section}"]')
    if mode=="touch":
        link.tap()
    else:
        link.focus()
        page.keyboard.press("Enter")
    expect(page).to_have_url(fixture.PAGE+"#"+section)
    heading=page.locator(f"#{section} > h2")
    expect(heading).to_be_in_viewport()
    if mode=="keyboard":
        expect(heading).to_be_focused()
    return heading


def run(browser, case, cpu=1, delay=0, mode="keyboard"):
    blocked,held,errors=[],[],[]
    origin=fixture.PAGE
    with fixture.fixture_context(browser,320,720,100) as ctx:
        ctx.route("**/*",lambda r:fixture.fixture.base.intercept(r,blocked))
        ctx.add_init_script("""(() => {
          const original=Element.prototype.scrollIntoView;
          window.chapterScrollCalls=[];
          Element.prototype.scrollIntoView=function(...args) {
            chapterScrollCalls.push({target:this.id,hash:location.hash});
            return original.apply(this,args);
          };
        })();""")
        page=ctx.new_page()
        page.on("pageerror",lambda err:errors.append(str(err)))
        devtools=ctx.new_cdp_session(page)
        devtools.send("Emulation.setCPUThrottlingRate",{"rate":cpu})
        def hold(route): held.append(route)
        if case=="fresh":
            ctx.route("**/saa-term-search.js?*",hold)
            page.goto(origin+"#resources",wait_until="commit")
        else:
            fixture.open_document(page,"closed-before" if case=="closed" else "open")
            ctx.route("**/saa-term-search.js?*",hold)
            page.reload(wait_until="commit")
        for _ in range(300):
            if held: break
            page.wait_for_timeout(15)
        assert len(held)==1
        assert page.evaluate("document.readyState")!="complete"
        # The real native outline must be available before activating its link.
        outline=page.locator(".reader-outline")
        if not outline.evaluate("e=>e.open") and case!="no-choice":
            outline.locator(":scope > summary").press("Enter")
        marks=page.evaluate(fixture.MARKS)
        initial_length=page.evaluate("history.length")
        if case=="late":
            held.pop().fulfill(path=fixture.fixture.base.ROOT/"saa-term-search.js",content_type="text/javascript")
            page.wait_for_load_state("load")
            fixture.settled(page)
        chosen=None
        if case!="no-choice":
            chosen=choose(page,"cost",mode)
        if case in ("supersede","repeat"):
            chosen=choose(page,"security" if case=="supersede" else "cost",mode)
        elif case=="wheel":
            page.mouse.move(150,300)
            page.mouse.wheel(0,640)
            expect(chosen).not_to_be_in_viewport()
        elif case=="key":
            page.keyboard.press("Tab")
            expect(chosen).not_to_be_focused()
        elif case=="new-reference":
            page.locator(".reader-reference-nav a[href='#glossary']").press("Enter")
            expect(page).to_have_url(origin+"#glossary")
        if delay:
            page.wait_for_timeout(delay)
        if held:
            held.pop().fulfill(path=fixture.fixture.base.ROOT/"saa-term-search.js",content_type="text/javascript")
        page.wait_for_load_state("load")
        fixture.settled(page)
        if case in ("open","closed","supersede","repeat","fresh","late"):
            section="security" if case=="supersede" else "cost"
            expect(page).to_have_url(origin+"#"+section)
            expect(chosen).to_be_in_viewport()
            if mode=="keyboard":
                expect(chosen).to_be_focused()
        elif case=="no-choice":
            expect(page).to_have_url(origin+"#resources")
            expect(page.locator("#resources-title")).to_be_in_viewport()
        elif case=="new-reference":
            expect(page).to_have_url(origin+"#glossary")
        else:
            expect(page).to_have_url(origin+"#cost")
        calls=page.evaluate("chapterScrollCalls")
        repair=[call for call in calls if call["target"] in ("cost","security")]
        if case in ("open","closed","supersede","repeat"):
            section="security" if case=="supersede" else "cost"
            assert len(repair)<=1 and all(r["target"]==section and r["hash"]=="#"+section for r in repair),calls
        else:
            assert not repair,calls
        # The user's real native hash navigation is the only added history entry.
        expected=2 if case in ("supersede","new-reference") else 0 if case=="no-choice" else 1
        assert page.evaluate("history.length")==initial_length+expected
        assert page.evaluate("history.scrollRestoration")=="auto"
        assert page.evaluate(fixture.MARKS)==marks
    assert not blocked and not errors,(blocked,errors)
    print(f"{case} {mode} at {cpu}×/{delay}ms: same final target or untouched user movement, repair calls={len(repair)}",flush=True)


if __name__=="__main__":
    with sync_playwright() as p,p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for args in (
            ("open",1,0,"keyboard"),("open",6,700,"keyboard"),("open",4,150,"touch"),
            ("closed",1,0,"keyboard"),("closed",6,850,"touch"),("supersede",6,650,"keyboard"),
            ("repeat",6,650,"keyboard"),("repeat",4,0,"touch"),
            ("wheel",4,200,"keyboard"),("key",4,120,"keyboard"),("new-reference",4,200,"keyboard"),
            ("fresh",4,180,"touch"),("late",4,150,"keyboard"),("no-choice",4,160,"keyboard"),
        ):
            run(browser,*args)
