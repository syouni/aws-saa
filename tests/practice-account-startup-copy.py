"""Pending practice navigation is neutral without touching account resolution."""
import importlib.util
import json
import os
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


spec = importlib.util.spec_from_file_location("home", Path(__file__).with_name("home-account-nav.py"))
home = importlib.util.module_from_spec(spec)
spec.loader.exec_module(home)
SDK = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.0/dist/umd/supabase.js"


def focus_reachable(link):
    page=link.page
    for _ in range(45):
        if link.evaluate("e=>e===document.activeElement"):break
        page.keyboard.press("Tab")
    expect(link).to_be_focused()


def target(link):
    expect(link).to_be_in_viewport(ratio=.92)
    assert link.evaluate("""e=>{
      const box=e.getBoundingClientRect(), style=getComputedStyle(e);
      const middle=document.elementFromPoint(box.left+box.width/2,box.top+box.height/2);
      return e.getClientRects().length===1 && box.height>=44 &&
             style.outlineStyle!=='none' && !!middle && e.contains(middle) &&
             document.documentElement.scrollWidth<=innerWidth;
    }"""),link.bounding_box()


def run(browser,profile,track,mode):
    width,height,theme,scale=profile
    suffix="/practice.html?set=chapter-network&from=network" if track=="saa" else (
           "/track-practice.html?course=dva&set=development&from=dva-lesson-1")
    with browser.new_context(viewport={"width":width,"height":height},color_scheme=theme,
                             is_mobile=width<600,has_touch=width<600) as ctx:
        stats=home.route_context(ctx)
        held,errors=[],[]
        ctx.route(SDK,lambda rt:held.append(rt) if not held else rt.fallback())
        ctx.add_init_script(f"""document.addEventListener('DOMContentLoaded',()=>
          document.documentElement.style.setProperty('font-size','{scale}%','important'));""")
        if mode!="guest":
            session=home.session(int(time.time())+3600)
            ctx.add_init_script(f"localStorage.setItem({json.dumps(home.key)},JSON.stringify({json.dumps(session)}));")
        page=ctx.new_page()
        page.on("pageerror",lambda err:errors.append(str(err)))
        page.goto(home.origin+suffix,wait_until="domcontentloaded")
        for _ in range(100):
            if held:break
            page.wait_for_timeout(20)
        assert len(held)==1
        start=page.locator("#round-start")
        link=page.locator("#account-page-link")
        sync=page.locator("#sync-status")
        expect(start).to_be_disabled()
        expect(link).to_have_text("账号入口")
        expect(sync).to_have_text("正在确认登录状态…")
        expect(page.locator("#catalog-status")).to_contain_text("备用题" if track=="dva" else "本地基础题")
        expect(link).to_have_text("账号入口")
        focus_reachable(link)
        target(link)
        href=link.get_attribute("href")
        path=urlsplit(href)
        assert path.path=="/account.html" and parse_qs(path.query)["return"]==[suffix]
        link.evaluate("e=>window.fixtureInitialAccountLink=e")

        if mode=="open-pending":
            page.keyboard.press("Enter")
        else:
            if mode=="failed":
                held[0].abort()
            else:
                held[0].fallback()
            expect(start).to_be_enabled()
            expect(link).to_have_text("管理账号" if mode=="member" else "登录 / 注册")
            expect(page.locator("#account-panel")).to_be_hidden()
            assert link.evaluate("e=>e===window.fixtureInitialAccountLink")
            assert link.get_attribute("href")==href
            expect(link).to_be_focused()
            target(link)
            if mode=="failed":
                expect(page.locator("#practice-account-notice")).to_be_visible()
                expect(page.get_by_role("link",name="检查账号")).to_be_visible()
            elif mode=="member":
                expect(page.locator("#practice-account-notice")).to_be_hidden()
                expect(sync).to_contain_text("已同步")
            else:
                expect(sync).to_have_text("游客模式 · 仅本机保存")
                expect(page.locator("#practice-account-notice")).to_be_hidden()
            page.keyboard.press("Enter")

        expect(page).to_have_url(href)
        expect(page.locator("#round-start,#account-panel,[data-exam-nav]")).to_have_count(0)
        if mode=="guest":
            expect(page.locator("#account-access")).to_be_visible()
            expect(page.locator("#account-member")).to_be_hidden()
        else:
            expect(page.locator("#account-member")).to_be_visible()
            expect(page.locator("#account-access")).to_be_hidden()
        back=page.get_by_role("link",name="返回刚才的练习",exact=True)
        expect(back).to_have_attribute("href",home.origin+suffix)
        assert not stats["auth"] and not stats["blocked"] and not errors,(stats,errors)
        if mode=="open-pending":
            # The verified route left its old document while SDK was held. Close its
            # deliberately unresolved interceptor only after all assertions.
            held[0].abort("aborted")
    print(f"{track} {width}×{height} {theme}/{scale} {mode}: truthful pending, contiguous 44px link, "
          "exact return and isolated offline account",flush=True)


if __name__=="__main__":
    with sync_playwright() as p,p.chromium.launch(executable_path=os.environ["BROWSER_EXECUTABLE"]) as browser:
        for profile in ((320,667,"dark",100),(320,667,"light",200),
                        (390,780,"dark",200),(1024,768,"light",100)):
            for track in ("saa","dva"):
                for mode in ("member","guest","failed"):
                    run(browser,profile,track,mode)
        run(browser,(320,667,"dark",200),"saa","open-pending")
