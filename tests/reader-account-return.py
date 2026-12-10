"""Sign-in and registration links preserve the actual latest same-page reading anchor."""
import importlib.util
import os
from pathlib import Path
from urllib.parse import urlencode

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location("loop", Path(__file__).with_name("study-chapter-loop.py"))
loop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loop)
site = loop.site

def login_url(return_to):
    return site+'/account.html?'+urlencode({'mode':'login','return':return_to})


def run(browser,width,mode):
    with browser.new_context(viewport={'width':width,'height':850},color_scheme=mode) as ctx:
        blocked=[]
        loop.hook(ctx,blocked)
        ctx.add_init_script("""window.supabase = {createClient: () => ({auth: {
          async getSession() { return {data:{session:null},error:null}; },
          onAuthStateChange(callback) {
            setTimeout(() => callback("INITIAL_SESSION",null),0);
            return {data:{subscription:{unsubscribe(){}}}};
          },
        }})};""")
        page=ctx.new_page()
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        cases=(('/saa.html','#network','#storage'),
               ('/track.html?course=dva','#section-dva-lesson-1','#section-dva-lesson-2'),
               ('/track.html?course=sap','#section-hybrid','#section-events'),
               ('/track.html?course=dop','#section-sdlc','#section-iac'))
        for route, first, second in cases:
            page.goto(site+route+first)
            if width<769:
                page.get_by_role('link',name='查看章节').click()
            l=page.get_by_role('link',name='登录后跨设备同步')
            expect(l).to_be_visible()
            page.locator(f'.reader-outline a[href="{second}"]').click()
            expect(page).to_have_url(site+route+second)
            expect(l).to_have_attribute('href',login_url(route+second))
            l.click()
            expect(page.get_by_role('link',name='返回刚才的教程')).to_have_attribute('href',site+route+second)
            page.get_by_role('link',name='注册',exact=True).click()
            expect(page.get_by_role('link',name='返回刚才的教程')).to_have_attribute('href',site+route+second)
            page.get_by_role('link',name='返回刚才的教程').click()
            expect(page).to_have_url(site+route+second)
            expect(page.locator(f'.reader-outline a[href="{second}"]')).to_have_attribute('aria-current','location')
            page.locator('.reader-reference-nav a[href="#glossary"]').click()
            expect(page).to_have_url(site+route+'#glossary')
            l=page.get_by_role('link',name='登录后跨设备同步')
            expect(l).to_be_visible()
            expect(l).to_have_attribute('href',login_url(route+'#glossary'))
        for target in ('/practice.html?set=chapter-network&from=network',
                       '/track-practice.html?course=dva&set=development&from=dva-lesson-1'):
            page.goto(site+target)
            expect(page.locator('#round-start')).to_be_enabled()
            page.locator('#filter').select_option('unanswered')
            changed=target+'&range=unanswered'
            expect(page).to_have_url(site+changed)
            entry=page.get_by_role('link',name='登录 / 注册',exact=True)
            expect(entry).to_have_attribute('href',site+'/account.html?'+urlencode({'return':changed}))
            entry.click()
            page.get_by_role('link',name='返回刚才的练习').click()
            expect(page).to_have_url(site+changed)
            expect(page.locator('#filter')).to_have_value('unanswered')
        assert not errors,errors
        assert not [request for request in blocked if request[0]!='GET'],blocked
    print(f'{width}px {mode}: account round trips preserve four readers’ chapter/glossary and both practice modes’ current filters',flush=True)

if __name__=='__main__':
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as b:
            for width,mode in ((390,'dark'),(1280,'light')):
                run(b,width,mode)
