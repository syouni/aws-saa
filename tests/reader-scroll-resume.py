"""Reading without clicking the outline still feeds local Continue Learning."""
import importlib.util
import os
from pathlib import Path
from playwright.sync_api import expect,sync_playwright

spec=importlib.util.spec_from_file_location("loop",Path(__file__).with_name("study-chapter-loop.py"))
loop=importlib.util.module_from_spec(spec)
spec.loader.exec_module(loop)
site=loop.site

def run(browser,width,height,mode):
    with browser.new_context(viewport={'width':width,'height':height},color_scheme=mode) as ctx:
        loop.hook(ctx,[])
        page=ctx.new_page()
        key='study-lab-last-chapter-v1'
        for slug,from_path,chapter,after in (
            ('saa','/saa.html','storage','database'),
            ('dva','/track.html?course=dva','section-dva-lesson-2','section-dva-lesson-3'),
            ('sap','/track.html?course=sap','section-events','section-landingzone'),
            ('dop','/track.html?course=dop','section-iac','section-resilience'),
        ):
            page.goto(site+from_path)
            page.evaluate("(key)=>localStorage.removeItem(key)",key)
            target=page.locator('#'+chapter)
            expect(target.locator('h2')).to_be_visible()
            # Scrolling moves the visible article, but not its URL fragment.
            target.evaluate('el=>window.scrollBy(0,el.getBoundingClientRect().top-innerHeight*.17)')
            assert page.url==site+from_path
            page.wait_for_function("""([course,id,key])=>{
                const current=JSON.parse(localStorage.getItem(key));
                return current?.course===course && current?.id===id;
            }""",arg=[slug,chapter,key],timeout=4500)
            # A quick pass through the following chapter should not replace the bookmark.
            page.locator('#'+after).evaluate('el=>window.scrollBy(0,el.getBoundingClientRect().top-innerHeight*.17)')
            target.evaluate('el=>window.scrollBy(0,el.getBoundingClientRect().top-innerHeight*.17)')
            assert page.evaluate("(key)=>JSON.parse(localStorage.getItem(key)).id",key)==chapter
            page.goto(site+'/index.html')
            expect(page.locator('[data-place-caption]')).to_contain_text('上次读到的章节')
            page.get_by_role('link',name='继续学习').click()
            expect(page).to_have_url(site+from_path+'#'+chapter)
            expect(page.locator(f'.reader-outline a[href="#{chapter}"]')).to_have_attribute('aria-current','location')
            expect(page.locator('#'+chapter).get_by_role('button',name='标记这章已读')).to_have_attribute('aria-pressed','false')
    print(f'{width}×{height} {mode}: all four readers resume the stable scroll chapter without marking it read',flush=True)

if __name__=='__main__':
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as b:
            for w,h,m in ((390,830,'light'),(740,350,'dark'),(1280,850,'light')):
                run(b,w,h,m)
