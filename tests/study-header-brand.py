"""The full header wordmark must not inherit the legacy mini-logo box."""
import importlib.util
import os
import re
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location("loop",Path(__file__).with_name("study-chapter-loop.py"))
loop=importlib.util.module_from_spec(spec)
spec.loader.exec_module(loop)
site=loop.site
routes=('/saa.html','/index.html','/track.html?course=dva','/track.html?course=sap',
        '/track.html?course=dop','/practice.html','/track-practice.html?course=dva',
        '/mock.html','/account.html','/saa-coverage.html','/tailwind.html',
        '/track-practice.html?course=sap','/track-practice.html?course=dop',
        '/track-coverage.html?course=dva','/track-coverage.html?course=sap',
        '/track-coverage.html?course=dop')

def expected_title(path):
    if '?course=' not in path:
        return re.compile('灰鲸')
    route, slug = path.split('?course=')
    code = {'dva':'DVA-C03', 'sap':'SAP-C03', 'dop':'DOP-C02'}[slug]
    return {
        '/track.html': f'灰鲸 · {code} · 中文教程',
        '/track-practice.html': f'灰鲸 · {code} · 刷题',
        '/track-coverage.html': f'{code} 考纲与练习覆盖 · 灰鲸',
    }[route]

def verify(browser,width,mode):
    with browser.new_context(viewport={'width':width,'height':850},color_scheme=mode) as ctx:
        loop.hook(ctx,[])
        page=ctx.new_page()
        for path in routes:
            page.goto(site+path)
            expect(page).to_have_title(expected_title(path))
            brand=page.locator('.study-top .study-brand')
            expect(brand).to_be_visible()
            expect(brand.locator('.study-mark svg')).to_have_count(1)
            layout=brand.evaluate("""link=>{
              const name=link.querySelector(':scope > .study-brand-name, :scope > span:not(.study-mark)');
              if (!name) return {text:'',background:'missing',fits:false,sameInk:false};
              const css=getComputedStyle(name),r=name.getBoundingClientRect(),range=document.createRange();
              range.selectNodeContents(name);
              const chars=range.getBoundingClientRect();
              return {text:name.textContent.trim(), background:css.backgroundColor,
                sameInk:css.color===getComputedStyle(link).color,
                fits:chars.left>=r.left-1 && chars.right<=r.right+1 && chars.bottom<=r.bottom+1,
                width:r.width};
            }""")
            assert layout['text']=='灰鲸' and layout['background']=='rgba(0, 0, 0, 0)' and layout['fits'] and layout['sameInk'],(path,mode,layout)
            if path == '/index.html':
                expect(page.locator('.site-footer strong')).to_have_text('灰鲸')
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),path
        print(f'{width}px {mode}: all {len(routes)} headers display the complete wordmark and only one book mark',flush=True)

if __name__=='__main__':
    with sync_playwright() as p:
        with p.chromium.launch(executable_path=os.environ.get('BROWSER_EXECUTABLE')) as b:
            for width,mode in ((1440,'light'),(390,'dark'),(320,'light')):
                verify(b,width,mode)
