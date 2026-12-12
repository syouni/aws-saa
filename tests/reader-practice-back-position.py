"""Cold native Back returns to the actual chapter practice link without touching study state."""
import importlib.util
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("loop", Path(__file__).with_name("study-chapter-loop.py"))
loop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loop)
ORIGIN = loop.site
MARKER = "studyLabChapterPracticeReturn"
POSITION = """e=>{
    const r=e.getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
    return {top:r.y,bottom:r.bottom,visible:e.contains(hit),height:innerHeight};
}"""
BROWSER_PROBE = """window.readerBackFixture=[];
  addEventListener('pageshow',event=>readerBackFixture.push({warm:event.persisted,
    type:performance.getEntriesByType('navigation')[0].type}));
"""
CASES = (
    ("dva", "dva-lesson-5", 320, 667, 100, "light", "touch"),
    ("dva", "dva-lesson-5", 390, 780, 200, "dark", "keyboard"),
    ("sap", "hybrid", 320, 667, 100, "light", "touch"),
    ("sap", "hybrid", 390, 780, 200, "dark", "keyboard"),
    ("dop", "sdlc", 320, 667, 100, "dark", "touch"),
    ("dop", "sdlc", 390, 780, 200, "light", "keyboard"),
    ("dva", "dva-lesson-5", 1024, 820, 100, "dark", "keyboard"),
)


def setup(ctx, blocked, scale):
    loop.hook(ctx, blocked)
    ctx.add_init_script(BROWSER_PROBE + f"""document.addEventListener('DOMContentLoaded',()=>
        document.documentElement.style.setProperty('font-size','{scale}%','important'));""")


def go_lesson(page, slug, chapter, fragment=True):
    route = f"{ORIGIN}/track.html?course={slug}"
    anchor = f"#section-{chapter}"
    page.goto(route + (anchor if fragment else ""))
    section = page.locator(anchor)
    heading = section.locator(":scope > h2")
    expect(heading).to_be_attached()
    if fragment:
        expect(heading).to_be_in_viewport(ratio=.7)
    practice = section.locator(".lab-chapter-actions > a")
    practice.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
    expect(practice).to_be_in_viewport(ratio=.95)
    assert practice.evaluate(POSITION)["visible"]
    return page.url, heading, practice


def move_to_practice(page, slug, chapter, link, method):
    if method == "touch":
        link.tap()
    else:
        link.press("Enter")
    expect(page.locator("#round-start")).to_be_enabled()
    query = parse_qs(urlsplit(page.url).query)
    assert query["course"] == [slug] and query["from"] == [chapter], page.url
    return page.url


def verify_cold(page):
    assert page.evaluate("readerBackFixture.at(-1)") == {"warm": False, "type": "back_forward"}


def return_case(browser, slug, chapter, width, height, scale, theme, method, resized=False, fragment=True):
    blocked, errors = [], []
    with browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme,
                             is_mobile=width<600, has_touch=width<600) as ctx:
        setup(ctx, blocked, scale)
        page = ctx.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        lesson, heading, link = go_lesson(page, slug, chapter, fragment=fragment)
        page.evaluate("history.replaceState({fixture:'retained'},'')")
        before = link.evaluate(POSITION)
        read_key = "study-lab:read:v1:" + slug
        read = page.evaluate("(key)=>localStorage.getItem(key)", read_key)
        practice = move_to_practice(page, slug, chapter, link, method)
        if resized:
            # Exercise native Forward too, with a real unchecked→checked draft,
            # never submitted or synced to a real store.
            page.locator("#round-start").press("Enter")
            page.locator("#choices input").first.check()
            expected_draft = page.evaluate("""Object.entries(localStorage)
                .find(([key,val])=>key.includes(':round-v1:active:') && JSON.parse(val).draft)?.[1]""")
            assert expected_draft
            page.set_viewport_size({"width": 320, "height": 310})
        history_length = page.evaluate("history.length")
        page.go_back()
        expect(page).to_have_url(lesson)
        expect(link).to_be_in_viewport(ratio=.95)
        verify_cold(page)
        after = link.evaluate(POSITION)
        expected = min(max(8, after["height"] - (after["bottom"]-after["top"]) - 12), max(8, before["top"]))
        assert after["visible"] and abs(after["top"]-expected)<3,(before,after)
        assert page.evaluate("history.state") == {"fixture":"retained"}
        assert page.evaluate("history.length") == history_length
        assert page.evaluate("history.scrollRestoration") == "auto"
        assert page.evaluate("(key)=>localStorage.getItem(key)", read_key) == read
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if method == "keyboard":
            expect(link).to_be_focused()
            page.keyboard.press("Tab")
            expect(heading.locator("..").get_by_role("button", name="标记这章已读")).to_be_focused()
        else:
            expect(link).not_to_be_focused()
        page.go_forward()
        expect(page).to_have_url(practice)
        expect(page.locator("#round-start")).to_be_enabled()
        if resized:
            expect(page.locator("#choices input").first).to_be_checked()
            assert page.evaluate("""Object.entries(localStorage)
                .find(([key,val])=>key.includes(':round-v1:active:') && JSON.parse(val).draft)?.[1]""")==expected_draft
    assert not blocked and not errors,(blocked,errors)
    print(f"{slug}: {width}×{height} {scale}% {method}, link y={before['top']:.1f}→{after['top']:.1f}, "
          f"resized={resized}, explicit fragment={fragment}; cold Back/Forward, state and focus passed",flush=True)


def leave_guards(browser):
    blocked=[]
    with browser.new_context(viewport={"width":390,"height":780}) as ctx:
        setup(ctx,blocked,100)
        page=ctx.new_page()
        page.goto(ORIGIN+"/index.html")
        lesson,heading,link=go_lesson(page,"dva","dva-lesson-5")
        with ctx.expect_page() as opened:
            link.click(modifiers=["Control"])
        tab=opened.value
        expect(tab.locator("#round-start")).to_be_enabled()
        assert page.url==lesson and page.evaluate("(key)=>history.state?.[key]",MARKER) is None
        tab.close()
        # A same-document resources link must not create a practice hint.
        page.locator(".reader-reference-nav a[href='#resources']").press("Enter")
        expect(page).to_have_url(lesson.split("#")[0]+"#resources")
        assert page.evaluate("(key)=>history.state?.[key]",MARKER) is None
        page.go_back()
        expect(page).to_have_url(lesson)
        # Create a marker, traverse over the reader, then re-enter it from the
        # older landing entry. A Forward traversal isn't a practice return.
        move_to_practice(page,"dva","dva-lesson-5",link,"keyboard")
        page.evaluate("history.go(-2)")
        expect(page).to_have_url(ORIGIN+"/index.html")
        page.go_forward()
        expect(page).to_have_url(lesson)
        expect(heading).to_be_in_viewport(ratio=.7)
        expect(link).not_to_be_in_viewport()
        assert page.evaluate("(key)=>history.state?.[key]",MARKER) is None
    assert not blocked,blocked
    print("Ctrl/new tab, ordinary resources link, and Forward into an old marked reader retain native behavior",flush=True)


def no_navigation_metadata(browser):
    blocked=[]
    with browser.new_context(viewport={"width":320,"height":667},has_touch=True) as ctx:
        setup(ctx,blocked,100)
        ctx.add_init_script("Object.defineProperty(window, 'navigation', {value: undefined, configurable:true})")
        page=ctx.new_page()
        lesson,heading,link=go_lesson(page,"dva","dva-lesson-5")
        move_to_practice(page,"dva","dva-lesson-5",link,"touch")
        page.go_back()
        expect(page).to_have_url(lesson)
        expect(heading).to_be_in_viewport(ratio=.7)
        assert page.evaluate("(key)=>history.state?.[key]",MARKER) is None
        assert page.evaluate("history.scrollRestoration")=="auto"
    assert not blocked,blocked
    print("Without supported navigation metadata: no marker, ordinary anchor behavior",flush=True)


def leave_position_during_load(browser, action):
    blocked=[]
    with browser.new_context(viewport={"width":390,"height":780}) as ctx:
        setup(ctx,blocked,100)
        ctx.add_init_script("addEventListener('wheel',()=>window.readerWheelFixture=true,{once:true})")
        page=ctx.new_page()
        lesson,_,link=go_lesson(page,"dva","dva-lesson-5")
        move_to_practice(page,"dva","dva-lesson-5",link,"keyboard")
        held=[]
        ctx.route("**/track-dva.json?*",lambda route:held.append(route))
        page.go_back(wait_until="domcontentloaded")
        expect(page).to_have_url(lesson)
        for _ in range(60):
            if held: break
            page.wait_for_timeout(25)
        assert len(held)==1
        if action=="anchor":
            page.evaluate("location.hash='resources'")
        else:
            page.mouse.move(180,300)
            page.mouse.wheel(0,580)
            # Confirm the actual wheel event had time to arrive, without
            # adding anything to the page or simulating a saved scroll point.
            page.wait_for_function("window.readerWheelFixture===true")
        held.pop().fulfill(path=loop.base.ROOT/"track-dva.json",content_type="application/json")
        if action=="anchor":
            expect(page.locator("#resources > h2")).to_be_in_viewport(ratio=.5)
        else:
            expect(page.locator("#glossary-search")).to_be_visible()
            page.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))")
            expect(page).to_have_url(lesson)
        expect(link).not_to_be_in_viewport()
        assert page.evaluate("(key)=>history.state?.[key]",MARKER) is None
    assert not blocked,blocked
    print(f"A new {action} during a delayed cold return wins over old practice position",flush=True)


if __name__=="__main__":
    with sync_playwright() as p, p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for case in CASES:
            return_case(browser,*case)
        return_case(browser,*CASES[1],resized=True,fragment=False)
        leave_guards(browser)
        no_navigation_metadata(browser)
        for action in ('anchor','scroll'):
            leave_position_during_load(browser,action)
